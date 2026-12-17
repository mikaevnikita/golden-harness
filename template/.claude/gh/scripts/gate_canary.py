#!/usr/bin/env python3
"""Gate canaries: each configured gate of `.claude/gh/commands.mk` fails on a known violation.

A gate that is misconfigured (a linter pointed at the wrong folder, a coverage threshold that
never reaches the tool, an architecture contract with no layers) is always green. When the
skeleton is built or a repository adopted, `skeleton-builder` writes one small canary per
gate into `.claude/gh/canaries/` (workflow-local: under `.claude/`, never committed, never in
the product); this script proves that each one makes exactly its target fail.

  python3 -I .claude/gh/scripts/gate_canary.py [--change C] [--root DIR] [--logs DIR]
                                               [--only GATE ...] [--link PATH ...]
                                               [--timeout SECONDS]

A canary is a file `.claude/gh/canaries/<gate>[-<what>].patch` or `.file`. `<gate>` names the
commands.mk target it must break (GATES: coverage breaks `test`, the others their own name);
a `target: <name>` header line overrides it. It starts with `key: value` header lines and a
blank line:

    target: test           (optional; default from the file name)
    why: an uncovered branch in the domain must fail the coverage threshold
    path: src/app/domain/canary.py     (.file only: where the content goes)

then the body: for `.patch` a unified diff (`git diff` output) applied with `git apply`; for
`.file` the text written to `path` (a new file or one replacing it).

The run never touches the owner's working tree or index. It snapshots the working tree as
`git add -A` would stage it (a temporary index, without the workflow's folders: .claude,
openspec changes, docs/build, ...) into a commit object on top of HEAD that no branch points
to, and checks it out in a temporary `git worktree`:
- once clean: every target a canary names runs and must pass;
- once per canary, in a fresh worktree: the canary applied (and staged, so commands that
  measure changed files since GH_BASE see it), its target run, expected to fail.
Each target runs as `make -f <root>/.claude/gh/commands.mk <target>` (as gate-release runs
them) with the GH_* values of the quality decisions in force exported (gh_quality.py env;
GH_BASE for an adopted project). Ignored folders the commands need and git does not check out
(`node_modules`, `.venv`, `venv` by default; --link adds more) are linked into the worktree
from the root. Worktrees are removed afterwards, also on a failure or an interrupt (Ctrl-C,
SIGTERM, SIGHUP).

Per canary: `catches` (the target failed with the canary and passed clean), `does NOT catch`
(it passed with the canary in), `clean fails` (the target fails on the clean tree: nothing can
be judged), `broken` (bad header, unknown gate, the patch does not apply), `timed out`, or
`skipped` with the reason: the target is still a stub in commands.mk, `mutation = 0`
(mutate, mutate-incr), the stage is off (autotests, loadtests, securitytests), no
`api/openapi.yaml` (contract). A gate that is configured and not skipped but has no canary is
reported `missing` (REQUIRED: lint, types, arch, test, coverage, mutate, contract with an
api/openapi.yaml, autotests and securitytests when on). Exit 0 only when every canary that
ran catches and none is missing, broken or clean-failing.

Logs (--logs, default docs/build/skeleton, docs/build/adopt for an adopted project):
canary-clean-<target>.log, canary-<name>.log and canary-summary.log. Standard library only.
"""
import argparse
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gh_quality  # noqa: E402  (stdlib-only sibling modules)
import tamper_check  # noqa: E402

CANARY_DIR = ".claude/gh/canaries"
COMMANDS = ".claude/gh/commands.mk"
CONTRACT_FILE = "api/openapi.yaml"
# The gate a canary's name starts with, and the commands.mk target it must break.
GATES = {"lint": "lint", "types": "types", "arch": "arch", "test": "test", "coverage": "test",
         "mutate": "mutate", "contract": "contract", "autotests": "autotests",
         "loadtests": "loadtests", "securitytests": "securitytests"}
REQUIRED = ("lint", "types", "arch", "test", "coverage", "mutate", "contract", "autotests",
            "securitytests")
LINKS = ("node_modules", ".venv", "venv")
HEADER = re.compile(r"^(target|why|path)\s*:\s*(.*?)\s*$")
NAME = re.compile(r"^([a-z]+)(?:-[A-Za-z0-9_.-]+)?\.(patch|file)$")
SNAPSHOT_ID = {"GIT_AUTHOR_NAME": "gate-canary", "GIT_AUTHOR_EMAIL": "gate-canary@localhost",
               "GIT_COMMITTER_NAME": "gate-canary",
               "GIT_COMMITTER_EMAIL": "gate-canary@localhost"}


class Interrupted(Exception):
    """SIGTERM or SIGHUP: unwind so the worktrees are removed."""


def git(cwd, *args, env=None):
    p = subprocess.run(["git", "-c", "core.quotePath=false", *args], cwd=cwd, env=env,
                       capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {p.stderr.strip()}")
    return p.stdout


# ------------------------------------------------------------------------------ canaries

def parse(path):
    """{name, gate, target, why, path, kind, body} of one canary file, or {..., problem}."""
    base = os.path.basename(path)
    m = NAME.match(base)
    c = {"name": base.rsplit(".", 1)[0], "file": path, "kind": base.rsplit(".", 1)[-1]}
    if not m:
        return dict(c, gate="?", target="?",
                    problem="name must be <gate>[-<what>].patch or .file")
    c["gate"] = m.group(1)
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines(keepends=True)
    head = {}
    i = 0
    while i < len(lines) and HEADER.match(lines[i]):
        k, v = HEADER.match(lines[i]).groups()
        head[k] = v
        i += 1
    if i < len(lines) and not lines[i].strip():
        i += 1
    c["body"] = "".join(lines[i:])
    c["target"] = head.get("target") or GATES.get(c["gate"], "")
    c["why"], c["path"] = head.get("why", ""), head.get("path", "")
    if not c["target"]:
        c["problem"] = f"unknown gate {c['gate']!r} and no `target:` line"
    elif c["kind"] == "file" and not c["path"]:
        c["problem"] = "a .file canary needs a `path:` line"
    elif c["kind"] == "file" and (os.path.isabs(c["path"]) or ".." in c["path"].split("/")):
        c["problem"] = f"path {c['path']!r} must stay inside the repository"
    elif not c["body"].strip():
        c["problem"] = "empty body"
    return c


def load_canaries(root, only=()):
    folder = os.path.join(root, CANARY_DIR)
    names = sorted(os.listdir(folder)) if os.path.isdir(folder) else []
    out = [parse(os.path.join(folder, n)) for n in names
           if not n.startswith(".") and n.lower() != "readme.md"]
    return [c for c in out if not only or c["name"] in only or c["gate"] in only]


def skip_reason(root, c, values, change, configured):
    t = c["target"]
    if t in ("mutate", "mutate-incr") and values["tests.mutation"] == "0":
        return "mutation = 0"
    stage = {"autotests": "stages.autotests", "loadtests": "stages.load"}.get(t)
    if stage and values[stage] != "yes":
        return f"{stage} = no"
    if t == "securitytests" and not gh_quality.security_tests_on(root, change):
        return "security tests are not turned on"
    if t == "contract" and not os.path.isfile(os.path.join(root, CONTRACT_FILE)):
        return f"no {CONTRACT_FILE}"
    if t not in configured:
        return f"`{t}` is not configured in commands.mk (a stub)"
    return None


def configured_targets(root):
    with open(os.path.join(root, COMMANDS), encoding="utf-8") as f:
        have = gh_quality.recipes(f.read())
    return {t for t, lines in have.items() if not gh_quality.is_stub(lines)}


def missing(root, canaries, values, change, configured):
    """Required gates that are configured, not skipped and have no canary."""
    have = {c["gate"] for c in canaries}
    out = []
    for gate in REQUIRED:
        probe = {"target": GATES[gate]}
        if gate not in have and not skip_reason(root, probe, values, change, configured):
            out.append(gate)
    return out


# ------------------------------------------------------------------------------ worktrees

def snapshot(root):
    """A commit object of the working tree as `git add -A` would stage it, on top of HEAD;
    HEAD itself when nothing differs. The owner's index, branch and stash are untouched."""
    head = git(root, "rev-parse", "--verify", "HEAD^{commit}").strip()
    tree, _ = tamper_check.worktree_tree(root)
    if tree == git(root, "rev-parse", "HEAD^{tree}").strip():
        return head
    env = dict(os.environ, **SNAPSHOT_ID)
    return git(root, "commit-tree", tree, "-p", head, "-m", "gate canary snapshot",
               env=env).strip()


class Worktree:
    """A temporary detached worktree of `commit`, removed on exit whatever happened."""

    def __init__(self, root, commit, links):
        self.root, self.commit, self.links = root, commit, links
        self.parent = self.path = None
        self.made = []

    def __enter__(self):
        self.parent = tempfile.mkdtemp(prefix="gh-canary-")
        self.path = os.path.join(self.parent, "wt")
        git(self.root, "worktree", "add", "--detach", "--quiet", self.path, self.commit)
        return self

    def link(self):
        for rel in self.links:
            src, dst = os.path.join(self.root, rel), os.path.join(self.path, rel)
            if os.path.exists(src) and not os.path.lexists(dst):
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                os.symlink(src, dst)
                self.made.append(dst)

    def __exit__(self, *exc):
        for dst in self.made:  # never follow a link into the owner's folders
            if os.path.islink(dst):
                os.unlink(dst)
        subprocess.run(["git", "worktree", "remove", "--force", self.path], cwd=self.root,
                       capture_output=True)
        shutil.rmtree(self.parent, ignore_errors=True)
        subprocess.run(["git", "worktree", "prune"], cwd=self.root, capture_output=True)
        return False


def apply(c, wt):
    """Put canary `c` into worktree `wt`; returns None or the problem."""
    if c["kind"] == "patch":
        p = subprocess.run(["git", "apply", "--whitespace=nowarn", "-"], cwd=wt, text=True,
                           input=c["body"], capture_output=True)
        if p.returncode != 0:
            return f"the patch does not apply: {p.stderr.strip()[:300]}"
    else:
        dst = os.path.join(wt, c["path"])
        os.makedirs(os.path.dirname(dst) or wt, exist_ok=True)
        with open(dst, "w", encoding="utf-8") as f:
            f.write(c["body"])
    git(wt, "add", "-A")
    return None


def run_target(root, wt, target, env, log, timeout):
    """(exit code or None on timeout) of `make -f commands.mk <target>` in `wt`, output to `log`."""
    cmd = ["make", "--no-print-directory", "-f", os.path.join(root, COMMANDS), target]
    os.makedirs(os.path.dirname(log), exist_ok=True)
    with open(log, "w", encoding="utf-8") as out:
        out.write(f"$ {' '.join(cmd)}\n# in a temporary worktree; "
                  + " ".join(f"{k}={v}" for k, v in sorted(env.items()) if k.startswith("GH_"))
                  + "\n")
        out.flush()
        proc = subprocess.Popen(cmd, cwd=wt, env=env, stdout=out, stderr=subprocess.STDOUT,
                                start_new_session=True)
        try:
            code = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            code = None
        finally:
            if proc.poll() is None:  # timeout or interrupt: the whole group goes
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except OSError:
                    pass
                proc.wait()
        out.write(f"\n# exit {code if code is not None else 'timeout'}\n")
    return code


# ---------------------------------------------------------------------------------- main

def make_env(root, values):
    env = dict(os.environ, **gh_quality.env_vars(values))
    for k in ("MAKEFLAGS", "MAKELEVEL", "MFLAGS"):  # the target runs as a make of its own
        env.pop(k, None)
    if values.get("project.kind") == "adopted" and values.get("project.base"):
        try:
            env["GH_BASE"] = git(root, "merge-base", "HEAD", values["project.base"]).strip()
        except RuntimeError:
            pass
    return env


def run(root, change, logs, only, links, timeout, say=print):
    """Run every canary; returns (ok, lines of the summary)."""
    values, problems, _ = gh_quality.effective(root, change)
    lines = []

    def out(text):
        lines.append(text)
        say(f"gate-canary: {text}")

    if problems:
        for p in problems:
            out(f"quality decisions: {p}")
        return False, lines
    if not os.path.isfile(os.path.join(root, COMMANDS)):
        out(f"no {COMMANDS}")
        return False, lines
    configured = configured_targets(root)
    canaries = load_canaries(root, only)
    lost = [] if only else missing(root, canaries, values, change, configured)
    if not canaries and not lost:
        out(f"no canary in {CANARY_DIR}/ (skeleton.md / adopt.md: one per configured gate)")
        return False, lines
    env = make_env(root, values)
    rel = lambda p: os.path.relpath(p, root)  # noqa: E731
    bad = 0
    todo = []
    for c in canaries:
        label = f"{c['name']} ({os.path.basename(c['file'])} -> make {c['target']})"
        if c.get("problem"):
            out(f"{label}: broken: {c['problem']}")
            bad += 1
            continue
        reason = skip_reason(root, c, values, change, configured)
        if reason:
            out(f"{label}: skipped: {reason}")
            continue
        todo.append((c, label))
    for gate in lost:
        out(f"{gate}: missing: the gate is configured but has no canary "
            f"(write {CANARY_DIR}/{gate}.patch)")
        bad += 1
    if todo:
        commit = snapshot(root)
        clean = {}
        with Worktree(root, commit, links) as wt:
            wt.link()
            for t in sorted({c["target"] for c, _ in todo}):
                log = os.path.join(logs, f"canary-clean-{t}.log")
                clean[t] = (run_target(root, wt.path, t, env, log, timeout), log)
        for c, label in todo:
            code, clean_log = clean[c["target"]]
            if code != 0:
                why = "timed out" if code is None else f"exit {code}"
                out(f"{label}: clean fails: `make {c['target']}` fails on the clean tree "
                    f"({why}; log {rel(clean_log)})")
                bad += 1
                continue
            log = os.path.join(logs, f"canary-{c['name']}.log")
            with Worktree(root, commit, links) as wt:
                problem = apply(c, wt.path)
                if problem:
                    out(f"{label}: broken: {problem}")
                    bad += 1
                    continue
                wt.link()
                code = run_target(root, wt.path, c["target"], env, log, timeout)
            if code is None:
                out(f"{label}: timed out after {timeout} s (log {rel(log)})")
                bad += 1
            elif code == 0:
                out(f"{label}: does NOT catch: `make {c['target']}` passed with the canary in "
                    f"(log {rel(log)})")
                bad += 1
            else:
                out(f"{label}: catches (exit {code}; log {rel(log)})")
    out(f"{'PASS' if not bad else 'FAIL'} ({len(todo)} run, {bad} problem(s))")
    return not bad, lines


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--change", help="the active change (its quality decisions)")
    parser.add_argument("--root", default=".")
    parser.add_argument("--logs", help="log folder (default docs/build/skeleton or docs/build/adopt)")
    parser.add_argument("--only", nargs="+", default=[], help="canary names or gates to run")
    parser.add_argument("--link", action="append", default=[],
                        help="an ignored folder to link into the worktree (repeatable)")
    parser.add_argument("--timeout", type=int, default=1800, help="seconds per target run")
    a = parser.parse_args(argv)
    root = os.path.abspath(a.root)
    if a.change and not gh_quality.CHANGE_NAME.match(a.change):
        parser.error(f"invalid change name {a.change!r}")
    kind = gh_quality.effective(root, a.change)[0].get("project.kind")
    logs = os.path.join(root, a.logs or ("docs/build/adopt" if kind == "adopted"
                                         else "docs/build/skeleton"))

    def stop(signum, _frame):
        raise Interrupted(f"signal {signum}")

    for sig in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, stop)
    try:
        ok, lines = run(root, a.change, logs, a.only, [*LINKS, *a.link], a.timeout)
    except (KeyboardInterrupt, Interrupted) as e:
        print(f"gate-canary: interrupted ({e or 'Ctrl-C'}); the temporary worktrees are removed")
        return 130
    except RuntimeError as e:
        print(f"gate-canary: {e}")
        return 1
    os.makedirs(logs, exist_ok=True)
    with open(os.path.join(logs, "canary-summary.log"), "w", encoding="utf-8") as f:
        f.write("".join(f"{line}\n" for line in lines))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
