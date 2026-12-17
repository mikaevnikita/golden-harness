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
  python3 -I .claude/gh/scripts/gate_canary.py --check [--change C] [--root DIR] [--logs DIR]

A canary is a file `.claude/gh/canaries/<gate>[-<what>].patch` or `.file`. `<gate>` names the
commands.mk target it must break (GATES: coverage breaks `test`, the others their own name);
a `target: <name>` header line overrides it. It starts with `key: value` header lines and a
blank line:

    target: test           (optional; default from the file name)
    why: an uncovered branch in the domain must fail the coverage threshold
    expect: Required test coverage of \\d+% not reached     (coverage, mutate, arch: required)
    path: src/app/domain/canary.py     (.file only: where the content goes)
    planned: tests/test_limit.py::test_rejects_over_the_limit     (junit only: required)

then the body: for `.patch` a unified diff (`git diff` output) applied with `git apply`; for
`.file` the text written to `path` (a new file or one replacing it).

A `junit` canary proves that a test the plan names and the run leaves out makes the gate
fail (`trace_check.py results`). `planned:` names a test that passes on the clean tree; the
canary keeps it out of the run (a skip marker, a deselecting option, the test renamed or
deleted). Each run of the target gets its own GH_JUNIT_DIR; the clean run's JUnit report must
show the planned test passed (else `clean fails`: the target writes no report, or the report
does not tie the test to its file), the run with the canary in must not. Its exit code does
not count, since a skipped test leaves the run green.

`expect:` is a Python regular expression searched (multi-line) in the target's output with the
canary in. A coverage, mutate or arch canary must have one (EXPECT_REQUIRED): their target is
`test`, a mutation tool or an import checker, which also fails when the canary merely breaks
the build or the test collection, so a non-zero exit alone does not prove that the threshold,
the mutation score or the layer contract reached the tool. Name the tool's own message for
that rule (the fail-under line, the surviving-mutant or score line, the broken contract's
name). Any other canary may have one too.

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

Per canary: `catches` (the target failed with the canary and passed clean, and its output
matches `expect:` when the canary has one), `does NOT catch` (it passed with the canary in),
`broke for another reason` (it failed, but its output does not match `expect:`), `clean fails`
(the target fails on the clean tree: nothing can be judged), `broken` (bad header, unknown
gate, the patch does not apply, a coverage, mutate or arch canary without `expect:`),
`timed out`, or
`skipped` with the reason: the target is still a stub in commands.mk, an ADR declares it
unused (`echo "arch: not used, ADR-0003"`, the ADR named), `mutation = 0`
(mutate, mutate-incr), the stage is off (autotests, loadtests, securitytests), no contract
file in `api/` (contract). A gate that is configured and not skipped but has no canary is
reported `missing` (REQUIRED: lint, types, arch, test, coverage, mutate, contract when `api/`
holds a contract file, autotests and securitytests when on, junit unless the change's
test-plan.md records the owner's `- none: <reason>` under `## Test results`). Exit 0 only when every canary that
ran catches and none is missing, broken or clean-failing.

Logs (--logs, default docs/build/skeleton, docs/build/adopt for an adopted project):
canary-clean-<target>.log, canary-<name>.log and canary-summary.log. The summary's first line
records the sha256 of commands.mk (`commands.mk sha256: <hex>`), a run limited by --only adds
`only: <names>`, and its last line is `PASS (...)` or `FAIL (...)`.

A merge canary, `merge-<what>.patch` (build mode `waves`), holds two diffs of the same files
separated by a line `=== second change ===`: two changes made side by side in a wave's
worktrees. Each is committed on its own on top of the snapshot and the second is merged into
the first the way `gh_wave.py merge` does it (the `merge=` attributes and drivers of
`.git/info/attributes`, files marked `gh-regen=<target>` regenerated with that commands.mk
target). It `merges` when no conflict is left, else `does NOT merge` with the files left (the
merge configuration of skeleton.md / adopt.md misses them). Merge canaries are optional: no gate
requires one, and the clean run of targets does not apply to them.

--check (run by gate-plan) runs nothing: it passes when the last full run's summary ends in
PASS and records the hash of the current commands.mk, and fails otherwise, naming the command
to run. It passes with a note when canaries do not apply: no canary in .claude/gh/canaries/
and no required gate configured (every target a stub, or skipped as above).
Standard library only.
"""
import argparse
import hashlib
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gh_quality  # noqa: E402  (stdlib-only sibling modules)
import junit_report  # noqa: E402
import tamper_check  # noqa: E402
import gh_wave  # noqa: E402

CANARY_DIR = ".claude/gh/canaries"
COMMANDS = ".claude/gh/commands.mk"
# The gate a canary's name starts with, and the commands.mk target it must break.
GATES = {"lint": "lint", "types": "types", "arch": "arch", "test": "test", "coverage": "test",
         "mutate": "mutate", "contract": "contract", "autotests": "autotests",
         "loadtests": "loadtests", "securitytests": "securitytests", "junit": "test",
         "merge": "merge"}
# A merge canary: two changes, merged by gh_wave.merge_branch (no make target of its own).
MERGE_GATE = "merge"
SECOND_CHANGE = re.compile(r"^=== second change ===\s*$", re.M)
REQUIRED = ("lint", "types", "arch", "test", "coverage", "mutate", "contract", "autotests",
            "securitytests", "junit")
LINKS = ("node_modules", ".venv", "venv")
HEADER = re.compile(r"^(target|why|path|expect|planned)\s*:\s*(.*?)\s*$")
# Gates whose target also fails for reasons other than the rule the canary breaks.
EXPECT_REQUIRED = ("coverage", "mutate", "arch")
SUMMARY = "canary-summary.log"
HASH_LINE = "commands.mk sha256: "
ONLY_LINE = "only: "
RUN_HINT = "make -f .claude/gh/gh.mk gate-canary"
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
    c["expect"] = head.get("expect", "")
    c["planned"] = head.get("planned", "").strip("`")
    expect_problem = None
    if c["expect"]:
        try:
            re.compile(c["expect"])
        except re.error as e:
            expect_problem = f"`expect:` is not a valid regular expression: {e}"
    elif c["gate"] in EXPECT_REQUIRED:
        article = "an" if c["gate"][0] in "aeiou" else "a"
        expect_problem = (f"{article} {c['gate']} canary needs an `expect: <regex>` line: "
                          "the tool's own message for the rule it breaks (a non-zero exit "
                          "alone may be a broken build)")
    if not c["target"]:
        c["problem"] = f"unknown gate {c['gate']!r} and no `target:` line"
    elif c["kind"] == "file" and not c["path"]:
        c["problem"] = "a .file canary needs a `path:` line"
    elif c["kind"] == "file" and (os.path.isabs(c["path"]) or ".." in c["path"].split("/")):
        c["problem"] = f"path {c['path']!r} must stay inside the repository"
    elif expect_problem:
        c["problem"] = expect_problem
    elif c["gate"] == "junit" and "::" not in c["planned"]:
        c["problem"] = ("a junit canary needs a `planned: <path>::<test name>` line: a test "
                        "that passes clean and that the canary keeps out of the run")
    elif c["gate"] == MERGE_GATE and (c["kind"] != "patch"
                                     or len(SECOND_CHANGE.split(c["body"])) != 2):
        c["problem"] = ("a merge canary is a .patch of two diffs separated by a line "
                        "`=== second change ===`")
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
    if t == "contract" and not gh_quality.contract_files(root):
        return f"no contract file in {gh_quality.CONTRACT_DIR}/"
    if c.get("gate") == "junit" and change:
        test_plan = os.path.join(root, "openspec", "changes", change, "test-plan.md")
        try:
            with open(test_plan, encoding="utf-8") as f:
                accepted, reason = junit_report.accepted_none(f.read())
        except OSError:
            accepted = False
        if accepted:
            return f"the owner accepted no test report at the plan review ({reason or 'no reason'})"
    if t not in configured:
        return f"`{t}` is not configured in commands.mk (a stub)"
    if configured[t]:
        return f"`{t}` is declared unused ({configured[t]})"
    return None


def configured_targets(root):
    """{target: None, or the ADR that declares it unused} of the non-stub targets."""
    with open(os.path.join(root, COMMANDS), encoding="utf-8") as f:
        have = gh_quality.recipes(f.read())
    return {t: gh_quality.declared_unused(lines) for t, lines in have.items()
            if not gh_quality.is_stub(lines)}


def missing(root, canaries, values, change, configured):
    """Required gates that are configured, not skipped and have no canary."""
    have = {c["gate"] for c in canaries}
    out = []
    for gate in REQUIRED:
        probe = {"target": GATES[gate], "gate": gate}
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


def tool_output(log):
    """The target's own output in `log`: without run_target's header and exit lines."""
    try:
        with open(log, encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
    except OSError:
        return ""
    lines = lines[2:]
    while lines and (not lines[-1].strip() or lines[-1].startswith("# exit ")):
        lines.pop()
    return "\n".join(lines)


def planned_outcome(c, folder):
    """`passed`, `failed`, `skipped` or `absent` of a junit canary's planned test in the
    JUnit reports a run wrote into `folder`."""
    path, name = c["planned"].split("::", 1)
    name = re.sub(r"\[.*\]$", "", name.split("::")[-1]).strip()
    cases = junit_report.load(folder)[0] if os.path.isdir(folder) else []
    return junit_report.outcome(cases, path, name)


def commands_hash(root):
    with open(os.path.join(root, COMMANDS), "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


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


def run_merge(root, c, commit, links, env, log):
    """(files left in conflict, or None) and a problem: the canary's two changes committed side
    by side on `commit` and the second merged into the first as gh_wave.py merges a wave."""
    first, second = SECOND_CHANGE.split(c["body"])
    lines = []
    with Worktree(root, commit, links) as wt:
        wt.link()
        made = []
        for part in (first, second):
            git(wt.path, "checkout", "-q", "--detach", commit)
            problem = apply(dict(c, kind="patch", body=part.lstrip("\n")), wt.path)
            if problem:
                return None, problem
            git(wt.path, "commit", "-q", "--no-verify", "-m", "merge canary side",
                env=dict(os.environ, **SNAPSHOT_ID))
            made.append(git(wt.path, "rev-parse", "HEAD").strip())
        git(wt.path, "checkout", "-q", "--detach", made[0])
        make = ("make", "--no-print-directory", "-f", os.path.join(root, COMMANDS))
        try:
            left = gh_wave.merge_branch(wt.path, made[1], commit, "merge canary", make=make,
                                        say=lines.append, env=env)
        except gh_wave.WaveError as e:
            return None, str(e)
    os.makedirs(os.path.dirname(log), exist_ok=True)
    with open(log, "w", encoding="utf-8") as f:
        f.write("\n".join(lines + [f"left in conflict: {', '.join(left) or 'nothing'}"]) + "\n")
    return left, None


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
    todo, merges = [], []
    for c in canaries:
        label = f"{c['name']} ({os.path.basename(c['file'])} -> make {c['target']})"
        if c.get("problem"):
            out(f"{label}: broken: {c['problem']}")
            bad += 1
            continue
        if c["gate"] == MERGE_GATE:
            merges.append((c, label.replace(" -> make merge", "")))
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
        junits = [c for c, _ in todo if c["gate"] == "junit"]
        with Worktree(root, commit, links) as wt:
            wt.link()
            for t in sorted({c["target"] for c, _ in todo}):
                log = os.path.join(logs, f"canary-clean-{t}.log")
                junit = os.path.join(wt.parent, f"junit-{t}")
                code = run_target(root, wt.path, t, dict(env, GH_JUNIT_DIR=junit), log, timeout)
                clean[t] = (code, log, {c["name"]: planned_outcome(c, junit)
                                        for c in junits if c["target"] == t})
        for c, label in todo:
            code, clean_log, planned = clean[c["target"]]
            if code != 0:
                why = "timed out" if code is None else f"exit {code}"
                out(f"{label}: clean fails: `make {c['target']}` fails on the clean tree "
                    f"({why}; log {rel(clean_log)})")
                bad += 1
                continue
            if c["gate"] == "junit" and planned[c["name"]] != "passed":
                out(f"{label}: clean fails: the planned test {c['planned']} is "
                    f"{planned[c['name']]} in the clean run's JUnit report: `make "
                    f"{c['target']}` must write one into $GH_JUNIT_DIR, tying each test to "
                    f"its file (log {rel(clean_log)})")
                bad += 1
                continue
            log = os.path.join(logs, f"canary-{c['name']}.log")
            state = None
            with Worktree(root, commit, links) as wt:
                problem = apply(c, wt.path)
                if problem:
                    out(f"{label}: broken: {problem}")
                    bad += 1
                    continue
                wt.link()
                junit = os.path.join(wt.parent, "junit")
                code = run_target(root, wt.path, c["target"], dict(env, GH_JUNIT_DIR=junit),
                                  log, timeout)
                if c["gate"] == "junit":
                    state = planned_outcome(c, junit)
            if c["gate"] == "junit" and code is not None:
                if state == "passed":
                    out(f"{label}: does NOT catch: the planned test {c['planned']} still "
                        f"passed in the report with the canary in (log {rel(log)})")
                    bad += 1
                else:
                    out(f"{label}: catches (the planned test is {state} in the report; "
                        f"log {rel(log)})")
            elif code is None:
                out(f"{label}: timed out after {timeout} s (log {rel(log)})")
                bad += 1
            elif code == 0:
                out(f"{label}: does NOT catch: `make {c['target']}` passed with the canary in "
                    f"(log {rel(log)})")
                bad += 1
            elif c["expect"] and not re.search(c["expect"], tool_output(log), re.M):
                out(f"{label}: broke for another reason: `make {c['target']}` failed "
                    f"(exit {code}) but its output does not match `expect: {c['expect']}`; "
                    f"the canary may break the build, not the rule (log {rel(log)})")
                bad += 1
            else:
                out(f"{label}: catches (exit {code}; log {rel(log)})")
    for c, label in merges:
        log = os.path.join(logs, f"canary-{c['name']}.log")
        left, problem = run_merge(root, c, snapshot(root), links, env, log)
        if problem:
            out(f"{label}: broken: {problem}")
            bad += 1
        elif left:
            out(f"{label}: does NOT merge: conflicts left in {', '.join(left)}; give these "
                f"files a merge attribute or a regeneration target (log {rel(log)})")
            bad += 1
        else:
            out(f"{label}: merges (log {rel(log)})")
    out(f"{'PASS' if not bad else 'FAIL'} ({len(todo) + len(merges)} run, {bad} problem(s))")
    return not bad, lines


def check(root, change, logs):
    """(ok, message): the last full run passed against the current commands.mk."""
    if not os.path.isfile(os.path.join(root, COMMANDS)):
        return True, f"canaries do not apply: no {COMMANDS}"
    values = gh_quality.effective(root, change)[0]
    configured = configured_targets(root)
    if not load_canaries(root) and not missing(root, [], values, change, configured):
        return True, ("canaries do not apply: no canary and no required gate configured "
                      "(stubs, or skipped)")
    path = os.path.join(logs, SUMMARY)
    rel = os.path.relpath(path, root)
    try:
        with open(path, encoding="utf-8") as f:
            lines = [line.rstrip("\n") for line in f if line.strip()]
    except FileNotFoundError:
        return False, (f"no {rel}: the gate canaries have not run. Run `{RUN_HINT}` and fix "
                       "every gate that does not catch its canary (skeleton.md step 6, "
                       "adopt.md step 3)")
    last = lines[-1] if lines else ""
    if not last.startswith("PASS"):
        return False, (f"the last canary run did not pass ({last or 'empty summary'}; "
                       f"{rel}). Fix what it lists, then run `{RUN_HINT}` again")
    only = [line for line in lines if line.startswith(ONLY_LINE)]
    if only:
        return False, (f"the last canary run was limited ({only[0]}; {rel}). Run "
                       f"`{RUN_HINT}` without GATES")
    recorded = [line[len(HASH_LINE):].strip() for line in lines if line.startswith(HASH_LINE)]
    if not recorded:
        return False, (f"{rel} records no commands.mk hash (written by an older version). "
                       f"Run `{RUN_HINT}` again")
    if recorded[0] != commands_hash(root):
        return False, (f"{COMMANDS} changed since the last canary run ({rel}). Run "
                       f"`{RUN_HINT}` again")
    return True, f"{last} against the current {COMMANDS} ({rel})"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--change", help="the active change (its quality decisions)")
    parser.add_argument("--root", default=".")
    parser.add_argument("--logs", help="log folder (default docs/build/skeleton or docs/build/adopt)")
    parser.add_argument("--only", nargs="+", default=[], help="canary names or gates to run")
    parser.add_argument("--link", action="append", default=[],
                        help="an ignored folder to link into the worktree (repeatable)")
    parser.add_argument("--timeout", type=int, default=1800, help="seconds per target run")
    parser.add_argument("--check", action="store_true",
                        help="run nothing: the last full run passed with this commands.mk")
    a = parser.parse_args(argv)
    root = os.path.abspath(a.root)
    if a.change and not gh_quality.CHANGE_NAME.match(a.change):
        parser.error(f"invalid change name {a.change!r}")
    kind = gh_quality.effective(root, a.change)[0].get("project.kind")
    logs = os.path.join(root, a.logs or ("docs/build/adopt" if kind == "adopted"
                                         else "docs/build/skeleton"))
    if a.check:
        ok, message = check(root, a.change, logs)
        print(f"gate-canary: {message}")
        return 0 if ok else 1

    def stop(signum, _frame):
        raise Interrupted(f"signal {signum}")

    for sig in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, stop)
    head = []  # the hash of the commands.mk the run starts with
    if os.path.isfile(os.path.join(root, COMMANDS)):
        head.append(HASH_LINE + commands_hash(root))
    if a.only:
        head.append(ONLY_LINE + " ".join(a.only))
    try:
        ok, lines = run(root, a.change, logs, a.only, [*LINKS, *a.link], a.timeout)
    except (KeyboardInterrupt, Interrupted) as e:
        print(f"gate-canary: interrupted ({e or 'Ctrl-C'}); the temporary worktrees are removed")
        return 130
    except RuntimeError as e:
        print(f"gate-canary: {e}")
        return 1
    os.makedirs(logs, exist_ok=True)
    with open(os.path.join(logs, SUMMARY), "w", encoding="utf-8") as f:
        f.write("".join(f"{line}\n" for line in head + lines))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
