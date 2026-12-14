#!/usr/bin/env python3
"""Build and check the clean branch that colleagues review (pr/<change> by default).

  build  --change C --base B [--from REF] [--worktree DIR] [--branch NAME]
         Creates the PR branch from B (`project.branch` of defaults.ini with <name> = C, e.g.
         feature/C; pr/C when it is empty; --branch overrides) in a separate git worktree and brings over every path that
         changed between B and REF (default HEAD), except the release exclusions and files over
         the size limit (both from .claude/gh/PROJECT.md). Deleted paths are deleted. Nothing is committed:
         the changes are staged in the worktree, ready for the commit plan approved at G4. The
         worktree's .gitignore gets the exclusions that match no file the base already tracks,
         so workflow files do not come back and the team's own files (say, a committed
         .claude/settings.json) stay visible. The base commit is kept in the branch's git config
         (branch.pr/C.ghbase).
         When REF has openspec/changes/C/, the change is archived inside the worktree so the
         living specs (openspec/specs/) arrive merged: the change folder and the schema are
         copied in from REF, `openspec archive C --yes` runs there (--skip-specs passes
         through, for a lane S change with no spec deltas), and then the copied change
         and schema folders are removed again (files the base tracks there are restored).
         The PR never carries the change's working documents. The command is $GH_OPENSPEC
         (default `openspec`).
  check  --dir DIR
         Fails if DIR contains an excluded path, a file over the size limit or a likely secret.
         A line with "gh: allow-secret" is not reported. An excluded path that is unchanged from
         the base (the repository's own file, e.g. its .claude/settings.json) is not reported.
  verify --dir DIR
         Copies the files of DIR (tracked and untracked, not ignored) to a temporary directory,
         runs `check` there, then the project's build, lint, types, arch and test targets (as
         .claude/gh/commands.mk of the working branch names them: they call the project's own
         build) and `openspec validate --all --strict`. This is G-release: the project must build and
         pass without the workflow. Mutation, autotests and load are not rerun: verify ran them
         on the same code, and the release stage may change only docs.

Exclusions: the first fenced block under "## Release exclusions" in .claude/gh/PROJECT.md, one glob per
line. "dir/" excludes a directory (from the root if it contains "/", at any depth otherwise);
a pattern with "/" matches the whole path; one without "/" matches the file name at any depth.
Size limit: the line "File size limit: <n> <B|KiB|MiB>" (default 1 MiB).
Standard library only; run from the repository root of the working branch.
"""
import argparse
import fnmatch
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gh_quality  # noqa: E402  (stdlib-only sibling module)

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
GITIGNORE_MARK = "# golden-harness: workflow files and reports stay out of this branch"


def run(cmd, cwd=None, check=True):
    return subprocess.run(cmd, cwd=cwd, check=check, capture_output=True, text=True)


def pr_branch(root, change):
    """The team's branch name for the change (`project.branch` in defaults.ini)."""
    defaults = gh_quality.parse_ini(gh_quality.read(os.path.join(root, gh_quality.DEFAULTS_FILE)) or "")
    value = defaults.get("project", "branch", fallback="").strip()
    return gh_quality.pr_branch({"project.branch": value}, change)


def load_policy(root):
    """(exclusion patterns, size limit in bytes) from .claude/gh/PROJECT.md."""
    path = os.path.join(root, ".claude/gh/PROJECT.md")
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except FileNotFoundError:
        sys.exit(f"release_clean: {path} not found; run from the working branch root")
    sec = re.search(r"^##\s+Release exclusions\s*$(.*?)(?=^##\s|\Z)", text, re.M | re.S)
    block = re.search(r"```[^\n]*\n(.*?)```", sec.group(1), re.S) if sec else None
    if not block:
        sys.exit("release_clean: .claude/gh/PROJECT.md has no fenced block under '## Release exclusions'")
    patterns = [ln.strip() for ln in block.group(1).splitlines()
                if ln.strip() and not ln.strip().startswith("#")]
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


def git_root():
    return run(["git", "rev-parse", "--show-toplevel"]).stdout.strip()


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


def worktree_free(root, wt, branch):
    """Exit with the command to run when an old worktree is in the way of a new build."""
    run(["git", "worktree", "prune"], cwd=root, check=False)  # entries of deleted folders only
    if os.path.exists(wt):
        sys.exit(f"release_clean: {wt} already exists (a worktree of an earlier build?); check it "
                 f"has nothing to keep, then `git worktree remove --force {wt}` and "
                 f"`git branch -D {branch}` if that branch is left, and build again")


def cmd_build(args):
    root = git_root()
    patterns, limit = load_policy(root)
    branch = args.branch or pr_branch(root, args.change)
    wt = os.path.abspath(args.worktree or os.path.join(
        os.path.dirname(root), f"{os.path.basename(root)}.pr-{args.change}"))
    if run(["git", "rev-parse", "--verify", "--quiet", branch], cwd=root, check=False).returncode == 0:
        sys.exit(f"release_clean: branch {branch} exists; delete it (`git worktree remove "
                 f"--force {wt}`, `git branch -D {branch}`) or reuse its worktree")
    commit_of(root, args.base, "base")
    args.ref = commit_of(root, args.ref, "ref")
    worktree_free(root, wt, branch)
    run(["git", "worktree", "add", "-q", "-b", branch, wt, args.base], cwd=root)
    base_sha = run(["git", "rev-parse", "--verify", f"{args.base}^{{commit}}"], cwd=root).stdout.strip()
    run(["git", "config", f"branch.{branch}.ghbase", base_sha], cwd=root)
    diff = run(["git", "diff", "--name-status", "--no-renames", "-z",
                f"{args.base}...{args.ref}"], cwd=root).stdout.split("\0")
    taken, skipped = [], []
    for status, path in zip(diff[0::2], diff[1::2]):
        rule = excluded(path, patterns)
        if rule:
            skipped.append(f"{path} (excluded by {rule})")
            continue
        if status.startswith("D"):
            if os.path.lexists(os.path.join(wt, path)):
                run(["git", "rm", "-q", "--", path], cwd=wt)
            taken.append(f"D {path}")
            continue
        size = int(run(["git", "cat-file", "-s", f"{args.ref}:{path}"], cwd=root).stdout)
        if size > limit:
            skipped.append(f"{path} ({size} bytes > limit {limit})")
            continue
        run(["git", "checkout", args.ref, "--", path], cwd=wt)
        taken.append(f"{status[0]} {path}")
    archived = archive_in_worktree(root, wt, args.ref, args.change, args.skip_specs)
    add_gitignore(wt, patterns)
    print(f"worktree: {wt}\nbranch: {branch} (from {args.base}, nothing committed)")
    print(archived)
    print(f"taken ({len(taken)}):\n  " + "\n  ".join(taken or ["-"]))
    print(f"left out ({len(skipped)}):\n  " + "\n  ".join(skipped or ["-"]))
    return 0


def archive_in_worktree(root, wt, ref, change, skip_specs=False):
    """Merge the change's spec deltas into the worktree's living specs; a one-line summary."""
    change_dir = f"openspec/changes/{change}"
    temp = [change_dir, "openspec/schemas"]
    files = [p for p in run(["git", "ls-tree", "-r", "-z", "--name-only", ref, "--", *temp],
                            cwd=root).stdout.split("\0") if p]
    if not any(p.startswith(change_dir + "/") for p in files):
        return f"specs: {change_dir} not in {ref[:12]}; nothing archived"
    for rel in files:
        dest = os.path.join(wt, rel)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "wb") as f:
            f.write(subprocess.run(["git", "cat-file", "blob", f"{ref}:{rel}"], cwd=root,
                                   check=True, capture_output=True).stdout)
    cmd = shlex.split(os.environ.get("GH_OPENSPEC", "openspec")) + [
        "archive", change, "--yes"] + (["--skip-specs"] if skip_specs else [])
    try:
        res = subprocess.run(cmd, cwd=wt, capture_output=True, text=True,
                             env={**os.environ, "OPENSPEC_TELEMETRY": "0"})
    except FileNotFoundError:
        sys.exit(f"release_clean: {cmd[0]} not found; the living specs cannot be merged")
    if res.returncode != 0:
        sys.exit(f"release_clean: {' '.join(cmd)} failed in {wt}:\n{res.stdout}{res.stderr}")
    for rel in ("openspec/changes", "openspec/schemas"):
        shutil.rmtree(os.path.join(wt, rel), ignore_errors=True)
    tracked = [p for p in run(["git", "ls-files", "-z", "--", "openspec/changes",
                                "openspec/schemas"], cwd=wt).stdout.split("\0") if p]
    if tracked:
        run(["git", "checkout", "--", *tracked], cwd=wt)
    if os.path.isdir(os.path.join(wt, "openspec/specs")):
        run(["git", "add", "-A", "--", "openspec/specs"], cwd=wt)
    return f"specs: {change} archived in the worktree; openspec/specs/ staged, change folder left out"


def add_gitignore(wt, patterns):
    path = os.path.join(wt, ".gitignore")
    current = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
    lines = set(current.splitlines())
    tracked = run(["git", "ls-files", "-z"], cwd=wt).stdout.split("\0")
    new = [p for p in patterns
           if p not in lines and not any(t and excluded(t, [p]) for t in tracked)]
    if not new:
        return
    with open(path, "a", encoding="utf-8") as f:
        f.write(("" if current.endswith("\n") or not current else "\n")
                + ("\n" if current else "") + GITIGNORE_MARK + "\n" + "\n".join(new) + "\n")
    run(["git", "add", ".gitignore"], cwd=wt)


def list_files(directory):
    if os.path.isdir(os.path.join(directory, ".git")) or os.path.isfile(
            os.path.join(directory, ".git")):
        out = run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=directory).stdout
        return sorted(p for p in out.split("\0") if p and os.path.isfile(os.path.join(directory, p)))
    files = []
    for dirpath, dirnames, filenames in os.walk(directory):
        dirnames[:] = [d for d in dirnames if d != ".git"]
        files += [os.path.relpath(os.path.join(dirpath, n), directory).replace(os.sep, "/")
                  for n in filenames]
    return sorted(files)


def unchanged_from_base(directory):
    """Paths of DIR (a pr/* worktree) whose content equals the base commit recorded by build."""
    if not (os.path.isdir(os.path.join(directory, ".git"))
            or os.path.isfile(os.path.join(directory, ".git"))):
        return set()
    branch = run(["git", "branch", "--show-current"], cwd=directory, check=False).stdout.strip()
    base = run(["git", "config", f"branch.{branch}.ghbase"], cwd=directory,
               check=False).stdout.strip() if branch else ""
    if not base:
        return set()
    out = run(["git", "ls-tree", "-r", "-z", base], cwd=directory).stdout.split("\0")
    blobs = {}
    for entry in filter(None, out):
        meta, path = entry.split("\t", 1)
        blobs[path] = meta.split()[2]
    same = set()
    for rel, blob in blobs.items():
        full = os.path.join(directory, rel)
        if os.path.isfile(full) and run(["git", "hash-object", "--", rel],
                                        cwd=directory).stdout.strip() == blob:
            same.add(rel)
    return same


def check_dir(directory, patterns, limit, allowed=frozenset()):
    problems = []
    for rel in list_files(directory):
        rule = excluded(rel, patterns)
        if rule and rel in allowed:
            continue
        if rule:
            problems.append(f"{rel}: excluded path ({rule})")
            continue
        full = os.path.join(directory, rel)
        size = os.path.getsize(full)
        if size > limit:
            problems.append(f"{rel}: {size} bytes > limit {limit}")
            continue
        with open(full, "rb") as f:
            data = f.read()
        if b"\0" in data[:8192]:
            continue
        for n, line in enumerate(data.decode("utf-8", "replace").splitlines(), 1):
            if "gh: allow-secret" in line:
                continue
            for name, rx in SECRETS:
                if rx.search(line):
                    problems.append(f"{rel}:{n}: possible {name}")
    return problems


def cmd_check(args):
    patterns, limit = load_policy(args.root)
    problems = check_dir(args.dir, patterns, limit, unchanged_from_base(args.dir))
    for p in problems:
        print(f"FAIL {p}")
    print(f"release check: {'FAIL' if problems else 'PASS'} ({len(list_files(args.dir))} files)")
    return 1 if problems else 0


def verify_commands(root):
    """The project's checks through the working branch's commands.mk (it calls the project's own
    build), or the project's own Makefile when there is no commands.mk."""
    targets = ["build", "lint", "types", "arch", "test"]
    commands = os.path.abspath(os.path.join(root, ".claude", "gh", "commands.mk"))
    make = ["make", "-f", commands] if os.path.isfile(commands) else ["make"]
    return [make + [t] for t in targets] + [["openspec", "validate", "--all", "--strict"]]


def cmd_verify(args):
    patterns, limit = load_policy(args.root)
    allowed = unchanged_from_base(args.dir)
    with tempfile.TemporaryDirectory(prefix="gh-release-") as tmp:
        for rel in list_files(args.dir):
            dst = os.path.join(tmp, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(os.path.join(args.dir, rel), dst)
        problems = check_dir(tmp, patterns, limit, allowed)
        for p in problems:
            print(f"FAIL {p}")
        for cmd in ([] if problems else verify_commands(args.root)):
            print(f"$ {' '.join(cmd)}", flush=True)
            if subprocess.run(cmd, cwd=tmp, check=False).returncode != 0:
                problems.append(" ".join(cmd))
                print(f"FAIL {' '.join(cmd)}")
                break
    print(f"gate-release: {'FAIL' if problems else 'PASS'}")
    return 1 if problems else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build")
    b.add_argument("--change", required=True)
    b.add_argument("--base", required=True)
    b.add_argument("--from", dest="ref", default="HEAD")
    b.add_argument("--worktree")
    b.add_argument("--branch", help="the PR branch (default: project.branch, else pr/<change>)")
    b.add_argument("--skip-specs", action="store_true",
                   help="archive without merging spec deltas (lane S)")
    for name in ("check", "verify"):
        p = sub.add_parser(name)
        p.add_argument("--dir", required=True)
        p.add_argument("--root", default=".", help="where .claude/gh/PROJECT.md is (the working branch)")
    args = parser.parse_args(argv)
    if getattr(args, "change", None) and not re.match(r"^[a-z0-9][a-z0-9-]*$", args.change):
        parser.error("change name must be kebab-case")
    try:
        return {"build": cmd_build, "check": cmd_check, "verify": cmd_verify}[args.command](args)
    except subprocess.CalledProcessError as e:
        sys.exit(f"release_clean: `{' '.join(map(str, e.cmd))}` failed ({e.returncode}):\n"
                 f"{(e.stderr or e.stdout or '').strip()}")


if __name__ == "__main__":
    sys.exit(main())
