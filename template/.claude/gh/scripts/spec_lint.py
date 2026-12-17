#!/usr/bin/env python3
"""Advisory lint of a change's delta specs, before the plan review. Warns, never fails.

    spec_lint.py --change C [--root DIR] [--log PATH]

Warnings:
- vague: a requirement or scenario line holds a word from the lists in .claude/gh/spec-lint/
  (one file per language, e.g. en.txt, ru.txt; every list applies to every spec). Such a line
  gives no number or rule a test can check ("fast", "user-friendly", "etc.", "быстро").
- contradiction: two scenarios of one requirement have the same GIVEN and WHEN steps but
  different THEN steps.

Each warning is one line `<file>:<line>: <kind>: ...`, printed and written to the log
(default openspec/changes/C/notes/spec-lint.log), then a summary line
`spec lint: N warnings (log: <path>)` for the card. Always exits 0.
The specs are read the way trace_check.py reads them (its spec_files and slug).
Standard library only.
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trace_check  # noqa: E402  (stdlib-only sibling module)

WORDS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spec-lint")
LOG = "openspec/changes/{change}/notes/spec-lint.log"
REQUIREMENT = re.compile(r"^###\s+Requirement:\s*(.+?)\s*$")
SCENARIO = re.compile(r"^####\s+Scenario:\s*(.+?)\s*$")
STEP = re.compile(r"^\s*[-*]\s+\**(GIVEN|WHEN|THEN|AND)\**\s*:?\s*(.*)$", re.I)


def load_words(directory=WORDS_DIR):
    """[(word as written, compiled pattern)] from every *.txt list in the directory."""
    out = []
    for name in sorted(os.listdir(directory)) if os.path.isdir(directory) else []:
        if not name.endswith(".txt"):
            continue
        with open(os.path.join(directory, name), encoding="utf-8") as f:
            for line in f:
                word = line.strip()
                if not word or word.startswith("#"):
                    continue
                stem = word[:-1] if word.endswith("*") else word
                body = r"\s+".join(re.escape(part) for part in stem.split())
                tail = r"\w*" if word.endswith("*") else ""
                out.append((word, re.compile(rf"(?<!\w){body}{tail}(?![\w/])", re.I)))
    return out


def norm(text):
    return " ".join(text.lower().split()).rstrip(".;,")


def parse(text):
    """Requirements of one spec file: [{name, slug, lines: [(n, text)], scenarios: [{name,
    line, steps: [(kind, n, text)]}]}]."""
    reqs, req, scn, last = [], None, None, None
    for n, line in enumerate(text.splitlines(), 1):
        if re.match(r"^#{1,3}\s", line) and not REQUIREMENT.match(line):
            req, scn = None, None
            continue
        m = REQUIREMENT.match(line)
        if m:
            req = {"name": m.group(1), "slug": trace_check.slug(m.group(1)), "lines": [],
                   "scenarios": []}
            reqs.append(req)
            scn = None
            continue
        if req is None:
            continue
        m = SCENARIO.match(line)
        if m:
            scn = {"name": m.group(1), "line": n, "steps": []}
            req["scenarios"].append(scn)
            last = None
            continue
        if trace_check.CRITERION_REF.match(line) or not line.strip():
            continue
        if scn is None:
            req["lines"].append((n, line.strip()))
            continue
        m = STEP.match(line)
        if m:
            kind = m.group(1).upper()
            kind = last if kind == "AND" and last else kind
            last = kind
            scn["steps"].append((kind, n, m.group(2).strip()))
    return reqs


def lint_text(text, rel, words):
    warnings = []
    for req in parse(text):
        where = req["slug"] or req["name"]
        checked = list(req["lines"])
        for scn in req["scenarios"]:
            checked += [(n, t) for _, n, t in scn["steps"]]
        for n, line in checked:
            hits = [w for w, rx in words if rx.search(line)]
            if hits:
                warnings.append(f"{rel}:{n}: vague: {', '.join(repr(h) for h in hits)} in "
                                f"{where}: {line[:100]}")
        seen = {}
        for scn in req["scenarios"]:
            given = tuple(norm(t) for k, _, t in scn["steps"] if k in ("GIVEN", "WHEN"))
            then = tuple(sorted(norm(t) for k, _, t in scn["steps"] if k == "THEN"))
            if not given or not then:
                continue
            other = seen.get(given)
            if other and other[1] != then:
                warnings.append(f"{rel}:{scn['line']}: contradiction: scenarios "
                                f"'{other[0]['name']}' and '{scn['name']}' of {where} have "
                                "the same GIVEN/WHEN and different THEN")
            else:
                seen.setdefault(given, (scn, then))
    return warnings


def lint(root, change, words=None):
    words = load_words() if words is None else words
    base = os.path.join(root, "openspec", "changes", change, "specs")
    warnings = []
    for cap, text in trace_check.spec_files(base) or []:
        rel = os.path.relpath(os.path.join(base, cap, "spec.md"), root)
        warnings += lint_text(text, rel, words)
    return warnings


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--change", required=True, help="the change's name")
    parser.add_argument("--root", default=".", help="the repository root")
    parser.add_argument("--log", help="where to write the warnings")
    args = parser.parse_args(argv)
    root = os.path.abspath(args.root)
    warnings = lint(root, args.change)
    log = args.log or LOG.format(change=args.change)
    full = log if os.path.isabs(log) else os.path.join(root, log)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as f:
        f.write("".join(w + "\n" for w in warnings))
    for w in warnings:
        print(f"WARN {w}")
    print(f"spec lint: {len(warnings)} warnings (log: {log})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
