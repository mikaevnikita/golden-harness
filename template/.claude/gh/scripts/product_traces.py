#!/usr/bin/env python3
"""Find traces of the workflow in the product's own files (gate-traces).

The product's files (code, tests, build files, configs, CI, living docs and ADRs) go to the PR
as they are, so they must read as if no workflow had been there: no `.claude` paths, no `GH_*`
variables, no `RT:` required-test IDs, no gate names, no "owner" / "rule pack" /
"suppressions.txt" wording. This script lists every such word with its file and line.

  python3 -I .claude/gh/scripts/product_traces.py [--root DIR] [--allow FILE] [PATH ...]

PATH: the files (or folders) to check, relative to --root. Without PATH: every file git lists
in --root (tracked, plus untracked files that are not ignored: `git ls-files --cached --others
--exclude-standard`), or every file under --root outside git, minus the workflow's own files
(WORK_PREFIXES). Binary files and files over 2 MB are skipped.

Allow-list (--allow, default .claude/gh/traces-allow.txt, optional): one entry per line,
`<path glob> <text>`; a hit in a file matching the glob, on a line containing the text, is not
reported (e.g. `src/accounts/* account owner`, `.github/workflows/* GH_TOKEN`). `#` starts a
comment line. The GitHub CLI variables (GH_TOKEN, GH_HOST, GH_REPO, ...) are always allowed.

Exit 1 when anything is found. Standard library only.
"""
import argparse
import fnmatch
import os
import re
import subprocess
import sys

# Each entry: (the word as reported, the pattern that finds it).
WORDS = [
    (".claude", re.compile(r"(?<![\w-])\.claude(?![\w-])")),
    ("GH_", re.compile(r"(?<![\w$])GH_([A-Z][A-Z0-9_]*)")),
    ("RT:", re.compile(r"(?<![\w-])RT:[a-z0-9]")),
    ("golden-harness", re.compile(r"golden[-_ ]harness", re.I)),
    ("openspec/changes", re.compile(r"openspec/changes")),
    ("rulings", re.compile(r"\brulings?\b", re.I)),
    ("G2a", re.compile(r"\bG2[ab]\b")),
    ("owner", re.compile(r"(?<![\w-])owner(?![\w-])")),
    ("rule pack", re.compile(r"\brule[- ]packs?\b", re.I)),
    ("suppressions.txt", re.compile(r"suppressions\.txt")),
]
# Environment variables of the GitHub CLI: they are not ours.
GH_CLI = {"TOKEN", "HOST", "REPO", "ENTERPRISE_TOKEN", "DEBUG", "PAGER", "EDITOR", "BROWSER",
          "PROMPT_DISABLED", "NO_UPDATE_NOTIFIER", "CONFIG_DIR", "FORCE_TTY", "SPINNER_DISABLED",
          "MDWIDTH", "PATH"}
# The workflow's own files: never part of the product, never checked.
WORK_PREFIXES = (".claude/", "openspec/changes/", "openspec/schemas/", "openspec/config.yaml",
                 "docs/build/", "docs/verify/", "docs/release/", "docs/explain/", ".scratch/",
                 ".github/workflows/gh.yml", ".git/")
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", ".mypy_cache",
             ".ruff_cache", ".pytest_cache", ".tox", "dist", "build", "target"}
MAX_BYTES = 2 * 1024 * 1024
DEFAULT_ALLOW = ".claude/gh/traces-allow.txt"


def is_work_file(rel):
    rel = rel.replace(os.sep, "/")
    return any(rel == p.rstrip("/") or rel.startswith(p) for p in WORK_PREFIXES)


def read_allow(path):
    """[(glob, text)] from an allow-list file; a missing file is an empty list."""
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except FileNotFoundError:
        return []
    out = []
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        glob, _, text = line.partition(" ")
        out.append((glob, text.strip()))
    return out


def allowed(rel, line, allow):
    return any(fnmatch.fnmatch(rel, glob) and text in line for glob, text in allow)


def line_hits(line):
    """Words of WORDS found in one line."""
    out = []
    for word, pattern in WORDS:
        for m in pattern.finditer(line):
            if word == "GH_" and m.group(1) in GH_CLI:
                continue
            out.append(word)
            break
    return out


def file_text(path):
    try:
        if os.path.getsize(path) > MAX_BYTES:
            return None
        with open(path, "rb") as f:
            data = f.read()
    except OSError:
        return None
    if b"\0" in data:
        return None
    return data.decode("utf-8", errors="replace")


def find_traces(root, paths, allow=()):
    """[(rel path, line number, word, line)] for every workflow word in the given files."""
    hits = []
    for rel in paths:
        text = file_text(os.path.join(root, rel))
        if text is None:
            continue
        for n, line in enumerate(text.splitlines(), 1):
            for word in line_hits(line):
                if not allowed(rel, line, allow):
                    hits.append((rel, n, word, line.strip()))
    return hits


def walk(root, top=""):
    base = os.path.join(root, top)
    if os.path.isfile(base):
        yield top.replace(os.sep, "/")
        return
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            yield os.path.relpath(os.path.join(dirpath, name), root).replace(os.sep, "/")


def product_files(root, paths=()):
    """The files to check: the given paths (folders expanded), else git's list or the tree."""
    if paths:
        files = [f for p in paths for f in walk(root, os.path.normpath(p))]
    else:
        try:
            out = subprocess.run(
                ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                cwd=root, capture_output=True, check=True).stdout
            files = sorted(f for f in out.decode("utf-8").split("\0") if f)
        except (OSError, subprocess.CalledProcessError):
            files = list(walk(root))
    return [f for f in files if not is_work_file(f) and os.path.isfile(os.path.join(root, f))]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("paths", nargs="*")
    parser.add_argument("--root", default=".")
    parser.add_argument("--allow", default=None)
    args = parser.parse_args(argv)
    allow = read_allow(args.allow or os.path.join(args.root, DEFAULT_ALLOW))
    files = product_files(args.root, args.paths)
    hits = find_traces(args.root, files, allow)
    for rel, n, word, line in hits:
        print(f"FAIL {rel}:{n}: {word}: {line[:120]}")
    where = len({h[0] for h in hits})
    print(f"traces: {'FAIL' if hits else 'PASS'} ({len(hits)} hits in {where} of "
          f"{len(files)} product files)")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
