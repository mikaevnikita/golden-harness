#!/usr/bin/env python3
"""Check that the change's branch carries only the product before acceptance (gate-release).

There is one branch per change, named the team's way (`gh_quality.py branch <change>`), cut
from the base branch at /gh-shape. Everything of the workflow is listed in .git/info/exclude,
so the branch's commits hold only code, tests, build files and the lasting documents; release
squashes them into one commit (`git reset --soft <merge-base>`, then one commit) and this
script checks what that commit carries.

  check  [--base B] [--root DIR]
         Looks at every path that differs from the merge-base of B and HEAD: the index, the
         working tree and the untracked files that are not ignored (what `git add -A` would
         take). Fails on:
         - a workflow file: a path of *Release exclusions* in .claude/gh/PROJECT.md or of the
           installer's WORK_FILES (a path the base already has, unchanged, is the team's own and
           is not reported);
         - a file over the size limit;
         - a likely secret (a line with "gh: allow-secret" is not reported);
         - a workflow word in a product file (product_traces.py: `.claude`, `GH_*`, `RT:`, gate
           names, "owner", ...; the allow-list .claude/gh/traces-allow.txt applies).
         Deleted paths are not checked.
  verify [--base B] [--root DIR]
         `check`, then copies the tracked files (the index: what the commit holds) to a
         temporary directory and runs the project's build, lint, types, arch and test targets
         there (through .claude/gh/commands.mk, which calls the project's own build) and
         `openspec validate --all --strict` (skipped when the copy has no openspec/specs or
         openspec/changes yet, as on a new project's first change): the project must build
         and pass without the workflow. Mutation, autotests and load are not rerun: verify ran them on the same
         code, and the release stage changes only docs.
  approve  --change C [--root DIR]
         Acceptance is bound to the commit the owner saw: with a clean working tree, writes
         `Status: accepted by owner, <date>, acceptance, commit <HEAD>` into docs/release/C/pr.md and
         keeps that commit from gc (refs/gh/approved/C).
  approved --change C [--root DIR]
         Before the push: HEAD still carries what was approved. The last acceptance status line of
         pr.md names the approved commit; HEAD's tree must equal its tree outside
         openspec/specs/ (where `openspec archive` writes after approval, amending the commit)
         and HEAD's message must equal its message; the working tree must be clean. Any other
         difference fails: the owner sees a new acceptance. (A line of an older version that
         says `G4` instead of `acceptance` is read the same way.)

B: the base branch; default `project.base` of .claude/gh/defaults.ini, else main or master.
Exclusions: the first fenced block under "## Release exclusions" in .claude/gh/PROJECT.md, one
glob per line. "dir/" excludes a directory (from the root if it contains "/", at any depth
otherwise); a pattern with "/" matches the whole path; one without "/" matches the file name at
any depth. Size limit: the line "File size limit: <n> <B|KiB|MiB>" (default 1 MiB).
Standard library only; run from the repository root.
"""
import argparse
import datetime
import fnmatch
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gh_install  # noqa: E402  (stdlib-only sibling modules)
import gh_quality  # noqa: E402
import product_traces  # noqa: E402

DEFAULT_LIMIT = 1024 * 1024
UNITS = {"b": 1, "kb": 1000, "kib": 1024, "mb": 1000 ** 2, "mib": 1024 ** 2}
SECRETS = [
    ("private key", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----")),
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b")),
    ("Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("API key (sk-)", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("hardcoded credential", re.compile(
        r"(?i)\b(?:password|passwd|secret|token|api[_-]?key)\b\s*[:=]\s*[\"'][^\"'\s]{12,}[\"']")),
]


def run(cmd, cwd=None, check=True):
    return subprocess.run(cmd, cwd=cwd, check=check, capture_output=True, text=True)


def load_policy(root):
    """(exclusion patterns, size limit in bytes) from .claude/gh/PROJECT.md, plus WORK_FILES."""
    path = os.path.join(root, ".claude/gh/PROJECT.md")
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except FileNotFoundError:
        sys.exit(f"release_clean: {path} not found; run from the repository root")
    sec = re.search(r"^##\s+Release exclusions\s*$(.*?)(?=^##\s|\Z)", text, re.M | re.S)
    block = re.search(r"```[^\n]*\n(.*?)```", sec.group(1), re.S) if sec else None
    if not block:
        sys.exit("release_clean: .claude/gh/PROJECT.md has no fenced block under '## Release exclusions'")
    patterns = [ln.strip() for ln in block.group(1).splitlines()
                if ln.strip() and not ln.strip().startswith("#")]
    patterns += [p for p in gh_install.WORK_FILES if p not in patterns]
    m = re.search(r"File size limit:\s*([\d.]+)\s*([KkMm]i?[Bb]|[Bb])\b", text)
    limit = int(float(m.group(1)) * UNITS[m.group(2).lower()]) if m else DEFAULT_LIMIT
    return patterns, limit


def excluded(path, patterns):
    parts = path.split("/")
    for p in patterns:
        if p.endswith("/"):
            d = p.rstrip("/")
            if "/" in d:
                if path == d or path.startswith(d + "/"):
                    return p
            elif any(fnmatch.fnmatch(part, d) for part in parts[:-1]):
                return p
        elif "/" in p:
            if fnmatch.fnmatch(path, p):
                return p
        elif fnmatch.fnmatch(parts[-1], p):
            return p
    return None


def base_branch(root, given=None):
    """The base branch: --base, else `project.base` of defaults.ini, else main or master."""
    if given:
        return given
    defaults = gh_quality.parse_ini(gh_quality.read(os.path.join(root, gh_quality.DEFAULTS_FILE)) or "")
    value = defaults.get("project", "base", fallback="").split(";")[0].strip()
    if value:
        return value
    for name in ("main", "master"):
        if run(["git", "rev-parse", "--verify", "--quiet", name], cwd=root, check=False).returncode == 0:
            return name
    sys.exit("release_clean: no base branch; pass --base or set it with "
             "`gh_quality.py set project.base <branch>`")


def commit_of(root, ref, what):
    """The commit ref names, or exit with what to do when it names none."""
    res = run(["git", "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"], cwd=root, check=False)
    if res.returncode == 0:
        return res.stdout.strip()
    remote = run(["git", "rev-parse", "--verify", "--quiet", f"origin/{ref}^{{commit}}"],
                 cwd=root, check=False).returncode == 0
    hint = (f"only origin/{ref} exists: pass --base origin/{ref}, or create it with "
            f"`git branch {ref} origin/{ref}`" if remote else
            f"fetch it (`git fetch origin {ref}`) or set the right one with "
            "`gh_quality.py set project.base <branch>`")
    sys.exit(f"release_clean: {what} {ref!r} is not a commit in this repository; {hint}")


def merge_base(root, base):
    commit_of(root, base, "base")
    if run(["git", "rev-parse", "--verify", "--quiet", "HEAD"], cwd=root, check=False).returncode:
        sys.exit("release_clean: the repository has no commit yet")
    return run(["git", "merge-base", base, "HEAD"], cwd=root).stdout.strip()


def z(out):
    return [p for p in out.split("\0") if p]


def changed_paths(root, mb):
    """Paths that differ from the merge-base (index, working tree, untracked not ignored)."""
    paths = set(z(run(["git", "diff", "--name-only", "--no-renames", "-z", mb], cwd=root).stdout))
    paths |= set(z(run(["git", "diff", "--cached", "--name-only", "--no-renames", "-z", mb],
                       cwd=root).stdout))
    paths |= set(z(run(["git", "ls-files", "--others", "--exclude-standard", "-z"],
                       cwd=root).stdout))
    return sorted(paths)


def secrets_in(full):
    """[(line number, secret name)] in a text file; binary files have none."""
    with open(full, "rb") as f:
        data = f.read()
    if b"\0" in data[:8192]:
        return []
    found = []
    for n, line in enumerate(data.decode("utf-8", "replace").splitlines(), 1):
        if "gh: allow-secret" in line:
            continue
        found += [(n, name) for name, rx in SECRETS if rx.search(line)]
    return found


def check(root, base=None):
    """(problems, number of paths looked at) for the current branch against its base."""
    root = os.path.abspath(root)
    patterns, limit = load_policy(root)
    mb = merge_base(root, base_branch(root, base))
    tracked = set(z(run(["git", "ls-files", "-z"], cwd=root).stdout))
    problems, product = [], []
    paths = changed_paths(root, mb)
    for rel in paths:
        full = os.path.join(root, rel)
        if not os.path.isfile(full):
            continue  # deleted
        rule = excluded(rel, patterns)
        if rule:
            where = "tracked by git" if rel in tracked else "not ignored (add it to .git/info/exclude)"
            problems.append(f"{rel}: workflow file {where} (excluded by {rule})")
            continue
        size = os.path.getsize(full)
        if size > limit:
            problems.append(f"{rel}: {size} bytes > limit {limit}")
            continue
        problems += [f"{rel}:{n}: possible {name}" for n, name in secrets_in(full)]
        product.append(rel)
    allow = product_traces.read_allow(os.path.join(root, product_traces.DEFAULT_ALLOW))
    for rel, n, word, line in product_traces.find_traces(root, product, allow):
        problems.append(f"{rel}:{n}: workflow word {word!r}: {line[:120]}")
    return problems, len(paths)


def cmd_check(args):
    problems, count = check(args.root, args.base)
    for p in problems:
        print(f"FAIL {p}")
    print(f"release check: {'FAIL' if problems else 'PASS'} ({count} changed paths)")
    return 1 if problems else 0


def verify_commands(root):
    """The project's checks through commands.mk (it calls the project's own build), or the
    project's own Makefile when there is no commands.mk."""
    targets = ["build", "lint", "types", "arch", "test"]
    commands = os.path.abspath(os.path.join(root, ".claude", "gh", "commands.mk"))
    make = ["make", "-f", commands] if os.path.isfile(commands) else ["make"]
    return [make + [t] for t in targets] + [["openspec", "validate", "--all", "--strict"]]


def has_openspec(tree):
    """True when the tree holds an OpenSpec root for `openspec validate --all` to find."""
    return any(os.path.isdir(os.path.join(tree, "openspec", d)) for d in ("specs", "changes"))


def cmd_verify(args):
    root = os.path.abspath(args.root)
    problems, count = check(root, args.base)
    for p in problems:
        print(f"FAIL {p}")
    if not problems:
        with tempfile.TemporaryDirectory(prefix="gh-release-") as tmp:
            for rel in z(run(["git", "ls-files", "-z"], cwd=root).stdout):
                src = os.path.join(root, rel)
                if not os.path.isfile(src):
                    continue
                dst = os.path.join(tmp, rel)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
            for cmd in verify_commands(root):
                if cmd[0] == "openspec" and not has_openspec(tmp):
                    print(f"skip {' '.join(cmd)}: no openspec/specs or openspec/changes tracked")
                    continue
                print(f"$ {' '.join(cmd)}", flush=True)
                if subprocess.run(cmd, cwd=tmp, check=False).returncode != 0:
                    problems.append(" ".join(cmd))
                    print(f"FAIL {' '.join(cmd)}")
                    break
    print(f"gate-release: {'FAIL' if problems else 'PASS'} ({count} changed paths)")
    return 1 if problems else 0


APPROVED_REF = "refs/gh/approved/{change}"
PR_FILE = "docs/release/{change}/pr.md"
# Paths the archive after acceptance may change; everything else must match the approved commit.
AFTER_APPROVAL = ("openspec/specs",)
ACCEPTED_STATUS = re.compile(r"^Status:\s*accepted by owner,.*\b(?:acceptance|G4)\b.*?"
                             r"\bcommit\s+([0-9a-f]{7,64})\b",
                       re.M | re.I)


def dirty(root):
    """What `git add -A` would still take: uncommitted product changes and untracked files."""
    return run(["git", "status", "--porcelain", "--untracked-files=all"], cwd=root).stdout.strip()


def approved_commit(root, change):
    """The commit of the last acceptance status line of pr.md, or None."""
    try:
        with open(os.path.join(root, PR_FILE.format(change=change)), encoding="utf-8") as f:
            found = ACCEPTED_STATUS.findall(f.read())
    except FileNotFoundError:
        return None
    return found[-1] if found else None


def differences(root, approved, head="HEAD"):
    """Paths that differ between the approved commit and head, outside AFTER_APPROVAL, and
    whether the commit message changed."""
    spec = ["--", "."] + [f":(exclude){p}" for p in AFTER_APPROVAL]
    paths = z(run(["git", "diff", "--name-only", "--no-renames", "-z", approved, head, *spec],
                  cwd=root).stdout)
    message = [run(["git", "log", "-1", "--format=%B", c], cwd=root).stdout.strip()
               for c in (approved, head)]
    return paths, message[0] != message[1]


def cmd_approve(args):
    root = os.path.abspath(args.root)
    if dirty(root):
        print("FAIL uncommitted product changes: squash first (the owner approves one commit)")
        return 1
    head = commit_of(root, "HEAD", "HEAD")
    pr = os.path.join(root, PR_FILE.format(change=args.change))
    if not os.path.isfile(pr):
        sys.exit(f"release_clean: {PR_FILE.format(change=args.change)} not found")
    run(["git", "update-ref", APPROVED_REF.format(change=args.change), head], cwd=root)
    line = (f"Status: accepted by owner, {datetime.date.today().isoformat()}, acceptance, "
            f"commit {head}")
    with open(pr, encoding="utf-8") as f:
        text = f.read()
    with open(pr, "w", encoding="utf-8") as f:
        f.write(text.rstrip("\n") + "\n\n" + line + "\n")
    print(line)
    return 0


def cmd_approved(args):
    root = os.path.abspath(args.root)
    approved = approved_commit(root, args.change)
    if not approved:
        print(f"FAIL {PR_FILE.format(change=args.change)} has no `Status: accepted by owner, "
              "<date>, acceptance, commit <sha>` line: record the approval with `release_clean.py approve`")
        return 1
    if run(["git", "cat-file", "-e", approved + "^{commit}"], cwd=root, check=False).returncode:
        print(f"FAIL approved commit {approved} is not in this repository")
        return 1
    problems = []
    if dirty(root):
        problems.append("uncommitted product changes after the approval")
    paths, message = differences(root, approved)
    problems += [f"{p}: changed since the owner approved commit {approved[:12]}" for p in paths]
    if message:
        problems.append("the commit message changed since the approval")
    for p in problems:
        print(f"FAIL {p}")
    print(f"approval: {'FAIL (show the owner a new acceptance)' if problems else 'PASS'} "
          f"(approved {approved[:12]}, HEAD {commit_of(root, 'HEAD', 'HEAD')[:12]})")
    return 1 if problems else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("check", "verify"):
        p = sub.add_parser(name)
        p.add_argument("--base", help="the base branch (default: project.base, else main/master)")
        p.add_argument("--root", default=".", help="the repository root")
    for name in ("approve", "approved"):
        p = sub.add_parser(name)
        p.add_argument("--change", required=True, help="the change's name")
        p.add_argument("--root", default=".", help="the repository root")
    args = parser.parse_args(argv)
    try:
        return {"check": cmd_check, "verify": cmd_verify, "approve": cmd_approve,
                "approved": cmd_approved}[args.command](args)
    except subprocess.CalledProcessError as e:
        sys.exit(f"release_clean: `{' '.join(map(str, e.cmd))}` failed ({e.returncode}):\n"
                 f"{(e.stderr or e.stdout or '').strip()}")


if __name__ == "__main__":
    sys.exit(main())
