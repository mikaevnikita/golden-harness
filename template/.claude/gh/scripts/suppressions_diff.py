#!/usr/bin/env python3
"""The suppressions a change added, for the plan review and the acceptance card.

    suppressions_diff.py snapshot --change C [--root DIR]
        Copy .claude/gh/suppressions.txt as it is now to the change's
        notes/suppressions-base.txt (once; an existing copy is kept). /gh-shape and /gh-fix run
        it when they create the change.
    suppressions_diff.py added --change C [--root DIR]
        Print every rule line of suppressions.txt that the base does not have, one per line,
        with the ADR it cites (or "no ADR cited"), then a summary line
        `suppressions: N added`. Always exits 0: it informs the owner, the path guard enforces.

The base is the snapshot; without one, the file at the merge-base of HEAD with the base branch
when git tracks it; without that, an empty file (every rule line counts as added, and the
summary says so). A rule line is a non-blank line that does not start with "#"; lines are
compared with their spacing collapsed, so a changed reason or glob counts as added.
Standard library only.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gh_quality  # noqa: E402  (stdlib-only sibling module)

SUPPRESSIONS = ".claude/gh/suppressions.txt"
SNAPSHOT = "openspec/changes/{change}/notes/suppressions-base.txt"
ADR = re.compile(r"\bADR-\d+\b")


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return None


def rules(text):
    """The rule lines of a suppressions file, spacing collapsed, in order."""
    out = []
    for line in (text or "").splitlines():
        line = " ".join(line.split())
        if line and not line.startswith("#"):
            out.append(line)
    return out


def git_base_text(root):
    """suppressions.txt at the merge-base with the base branch, or None."""
    def git(*args):
        return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True,
                              check=False)
    try:
        project = (gh_quality.load(root)[0].get("project.base") or "").strip()
    except Exception:  # no or broken defaults.ini: main or master
        project = ""
    for branch in [b for b in (project, "main", "master") if b]:
        mb = git("merge-base", "HEAD", branch)
        if mb.returncode == 0 and mb.stdout.strip():
            shown = git("show", f"{mb.stdout.strip()}:{SUPPRESSIONS}")
            return shown.stdout if shown.returncode == 0 else None
    return None


def base_text(root, change):
    """(text of the base, where it came from)."""
    text = read(os.path.join(root, SNAPSHOT.format(change=change)))
    if text is not None:
        return text, "snapshot"
    text = git_base_text(root)
    if text is not None:
        return text, "merge-base"
    return "", "none"


def added(root, change):
    """([(rule line, ADR or None)] added since the base, where the base came from)."""
    base_lines, how = base_text(root, change)
    base = set(rules(base_lines))
    now = rules(read(os.path.join(root, SUPPRESSIONS)))
    found = []
    for line in now:
        if line not in base:
            m = ADR.search(line)
            found.append((line, m.group(0) if m else None))
    return found, how


def cmd_snapshot(args):
    root = os.path.abspath(args.root)
    dst = os.path.join(root, SNAPSHOT.format(change=args.change))
    if os.path.exists(dst):
        print(f"snapshot kept: {SNAPSHOT.format(change=args.change)}")
        return 0
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    src = os.path.join(root, SUPPRESSIONS)
    if os.path.isfile(src):
        shutil.copyfile(src, dst)
    else:
        open(dst, "w", encoding="utf-8").close()
    print(f"snapshot: {SNAPSHOT.format(change=args.change)}")
    return 0


def cmd_added(args):
    found, how = added(os.path.abspath(args.root), args.change)
    for line, adr in found:
        print(f"{line}" if adr else f"{line}   (no ADR cited)")
    note = {"snapshot": "", "merge-base": " (base: the file at the merge-base)",
            "none": " (no base recorded: every line listed)"}[how]
    print(f"suppressions: {len(found)} added{note}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("snapshot", "added"):
        p = sub.add_parser(name)
        p.add_argument("--change", required=True, help="the change's name")
        p.add_argument("--root", default=".", help="the repository root")
    args = parser.parse_args(argv)
    return {"snapshot": cmd_snapshot, "added": cmd_added}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
