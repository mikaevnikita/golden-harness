#!/usr/bin/env python3
"""Checks the state fields of the ADRs in openspec/adr/ (format: .claude/gh/adr-format.md).

An ADR `NNNN-slug.md` with a `Status:` line is checked; one without it is in the old format and
is only counted (no migration). Findings:

  - `Status` is not one of: proposed, accepted, deprecated, superseded by ADR-NNNN;
  - superseded, but no ADR number, or the number names no ADR in openspec/adr/;
  - accepted, but no `Covers:` line (`Covers: none` for a decision with no code);
  - accepted, and a `Covers:` path (a file, a folder or a glob, from the repository root) no
    longer exists.

`Stale when:` is free text for people and is not checked. Findings are warnings (WARN, exit 0)
unless --strict (FAIL, exit 1). Run by gate-release (gate-living). Standard library only.
"""
import argparse
import glob
import os
import re
import sys

ADR_NAME = re.compile(r"^(\d+)-[^/]*\.md$")
FIELD = re.compile(r"^\s*(?:[-*]\s+)?\**\s*(status|covers|stale when)\s*\**\s*:\s*\**\s*(.*?)\s*$",
                   re.I)
STATUSES = ("proposed", "accepted", "deprecated", "superseded")
NUMBER = re.compile(r"(\d+)")


def fields(text):
    """{field: value} of the first Status, Covers and Stale when lines."""
    out = {}
    for line in text.splitlines():
        m = FIELD.match(line)
        if m and m.group(1).lower() not in out:
            out[m.group(1).lower()] = m.group(2).strip("*").strip()
    return out


def covers(value):
    """The paths of a Covers value; [] for `none`."""
    items = [p.strip().strip("`").strip() for p in value.split(",")]
    items = [p for p in items if p]
    return [] if [p.lower() for p in items] in (["none"], ["-"]) else items


def exists(root, path):
    full = os.path.join(root, path)
    if any(c in path for c in "*?["):
        return bool(glob.glob(full, recursive=True))
    return os.path.exists(full)


def check(root):
    """(warnings, summary)."""
    base = os.path.join(root, "openspec", "adr")
    adrs = {}
    if os.path.isdir(base):
        for name in sorted(os.listdir(base)):
            m = ADR_NAME.match(name)
            if m:
                adrs[name] = int(m.group(1))
    numbers = set(adrs.values())
    warnings, new, old = [], 0, 0
    for name in adrs:
        with open(os.path.join(base, name), encoding="utf-8") as f:
            f_ = fields(f.read())
        rel = f"openspec/adr/{name}"
        if "status" not in f_:
            old += 1
            continue
        new += 1
        status = f_["status"]
        word = status.split()[0].lower() if status else ""
        if word not in STATUSES:
            warnings.append(f"{rel}: unknown Status '{status}' (proposed, accepted, deprecated, "
                            f"superseded by ADR-NNNN)")
        elif word == "superseded":
            m = NUMBER.search(status)
            if not m:
                warnings.append(f"{rel}: superseded, but names no ADR that replaces it "
                                f"(Status: superseded by ADR-NNNN)")
            elif int(m.group(1)) not in numbers:
                warnings.append(f"{rel}: superseded by ADR-{int(m.group(1)):04d}, which is not "
                                f"in openspec/adr/")
        elif word == "accepted":
            if "covers" not in f_:
                warnings.append(f"{rel}: accepted, but has no Covers line "
                                f"(Covers: none when the decision has no code)")
            for path in covers(f_.get("covers", "")):
                if not exists(root, path):
                    warnings.append(f"{rel}: Covers {path}, which no longer exists")
    summary = f"{len(adrs)} ADRs, {new} with Status, {old} in the old format (not checked)"
    return warnings, summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--strict", action="store_true", help="fail on any finding")
    parser.add_argument("--root", default=".")
    args = parser.parse_args(argv)
    warnings, summary = check(args.root)
    word = "FAIL" if args.strict else "WARN"
    for w in warnings:
        print(f"{word} {w}")
    print(f"adr: {word if warnings else 'PASS'} ({summary}, {len(warnings)} findings)")
    return 1 if warnings and args.strict else 0


if __name__ == "__main__":
    sys.exit(main())
