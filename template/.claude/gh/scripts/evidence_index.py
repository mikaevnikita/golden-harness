#!/usr/bin/env python3
"""One page over the evidence the UI end-to-end tests wrote: `evidence/index.md`.

A UI E2E test writes one folder per scenario, `<evidence dir>/<scenario-id>/` (the scenario ID
`cap/req/scn` gives nested folders), with a numbered screenshot per WHEN / THEN step
(`01-when-opens-orders.png`, `02-then-sees-empty-state.png`) and `evidence.json`:

    {"scenario": "orders/list-orders/empty-list",
     "test": "shows the empty state when there are no orders",
     "verdict": "pass",                                  # or "fail"
     "steps": [{"kind": "when", "text": "the user opens /orders",
                "screenshot": "01-when-opens-orders.png"}, ...],
     "console": [{"level": "error", "text": "...", "expected": "<reason, or empty>"}],
     "network": [{"method": "GET", "url": "/api/x", "status": 500, "failure": "",
                  "expected": "<reason, or empty>"}],
     "axe": {"violations": 0, "report": "axe.json"},     # or null when not run
     "trace": "trace.zip"}                               # or null

`console` and `network` list only the errors the test saw (console errors, uncaught
exceptions, failed requests, 4xx/5xx answers); an entry with an `expected` reason is one the
test lists as expected. A step may carry `"status": "fail"` (the step the test failed on).
Paths are relative to the scenario folder.

    evidence_index.py build DIR [--ids FILE] [--out FILE]
        writes DIR/index.md (or FILE): a table scenario, step, screenshot, console, network,
        axe, verdict, then the problems. Prints one summary line. Exit 0, 1 when DIR is missing.
    evidence_index.py check DIR [--ids FILE]
        prints the problems, exit 1 when there is one: a scenario without steps, a step without
        its screenshot file, an unexpected console or network error, axe violations, a failed
        scenario, a scenario of FILE (one scenario ID per line, e.g. the output of
        `trace_check.py ids`) without evidence, an unreadable evidence.json.
    evidence_index.py key DIR [--max N]
        prints up to N (default 3) key screenshots, one path per line: the failing step of each
        failed scenario first, then the last THEN step of each passed one.

Standard library only, Python 3.9.
"""
import argparse
import json
import os
import sys

EVIDENCE = "evidence.json"


def load(directory):
    """Every scenario under DIR as (folder relative to DIR, data or None, error or None)."""
    found = []
    for root, dirs, files in os.walk(directory):
        dirs.sort()
        if EVIDENCE not in files:
            continue
        rel = os.path.relpath(root, directory).replace(os.sep, "/")
        try:
            with open(os.path.join(root, EVIDENCE), encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                raise ValueError("not an object")
            found.append((rel, data, None))
        except (OSError, ValueError) as e:
            found.append((rel, None, f"{rel}/{EVIDENCE} is unreadable: {e}"))
    return found


def scenario_id(rel, data):
    return str(data.get("scenario") or rel)


def entries(data, key):
    value = data.get(key) or []
    return [e for e in value if isinstance(e, dict)] if isinstance(value, list) else []


def unexpected(data, key):
    return [e for e in entries(data, key) if not str(e.get("expected") or "").strip()]


def axe_violations(data):
    axe = data.get("axe")
    if not isinstance(axe, dict):
        return None
    try:
        return int(axe.get("violations") or 0)
    except (TypeError, ValueError):
        return None


def verdict(data):
    return str(data.get("verdict") or "unknown").lower()


def problems(directory, scenarios, ids=None):
    out = []
    seen = set()
    for rel, data, error in scenarios:
        if error:
            out.append(error)
            continue
        sid = scenario_id(rel, data)
        seen.add(sid)
        steps = entries(data, "steps")
        if not steps:
            out.append(f"{sid}: no steps")
        for n, step in enumerate(steps, 1):
            shot = step.get("screenshot")
            if not shot:
                out.append(f"{sid}: step {n} has no screenshot")
            elif not os.path.isfile(os.path.join(directory, rel, shot)):
                out.append(f"{sid}: step {n} screenshot {shot} is missing")
        for e in unexpected(data, "console"):
            out.append(f"{sid}: unexpected console error: {e.get('text', '')}")
        for e in unexpected(data, "network"):
            what = e.get("status") or e.get("failure") or "failed"
            out.append(f"{sid}: unexpected network error: {e.get('method', '')} "
                       f"{e.get('url', '')} {what}".replace("  ", " "))
        violations = axe_violations(data)
        if violations:
            out.append(f"{sid}: {violations} axe violation(s)")
        if verdict(data) != "pass":
            out.append(f"{sid}: verdict {verdict(data)}")
    for sid in ids or []:
        if sid not in seen:
            out.append(f"{sid}: no evidence")
    return out


def cell(text):
    return str(text).replace("|", "\\|").replace("\n", " ")


def health(data, key):
    total = entries(data, key)
    bad = unexpected(data, key)
    if not total:
        return "clean"
    if not bad:
        return f"{len(total)} expected"
    return f"**{len(bad)} unexpected**"


def table(scenarios, base="."):
    rows = ["| scenario | step | screenshot | console | network | axe | verdict |",
            "|---|---|---|---|---|---|---|"]
    for rel, data, error in scenarios:
        if error:
            rows.append(f"| {cell(rel)} | — | — | — | — | — | **unreadable** |")
            continue
        steps = entries(data, "steps") or [{}]
        violations = axe_violations(data)
        axe = "not run" if violations is None else ("clean" if not violations
                                                     else f"**{violations}**")
        v = verdict(data)
        first = [cell(scenario_id(rel, data)), health(data, "console"), health(data, "network"),
                 axe, v if v == "pass" else f"**{cell(v)}**"]
        for n, step in enumerate(steps, 1):
            label = f"{n}. {step.get('kind', '').upper()} {step.get('text', '')}".strip()
            shot = step.get("screenshot")
            link = (f"[{cell(shot)}]({posix(base, rel, shot)})" if shot else "—")
            if n == 1:
                rows.append(f"| {first[0]} | {cell(label)} | {link} | {first[1]} | {first[2]} "
                            f"| {first[3]} | {first[4]} |")
            else:
                rows.append(f"| | {cell(label)} | {link} | | | | |")
    return rows


def posix(*parts):
    return "/".join(p for p in parts if p and p != ".")


def key_shots(directory, scenarios, limit):
    failed, passed = [], []
    for rel, data, error in scenarios:
        if error:
            continue
        steps = [s for s in entries(data, "steps") if s.get("screenshot")]
        if not steps:
            continue
        if verdict(data) != "pass":
            pick = next((s for s in steps if str(s.get("status", "")).lower() == "fail"),
                        steps[-1])
            failed.append(os.path.join(directory, rel, pick["screenshot"]))
        else:
            thens = [s for s in steps if str(s.get("kind", "")).lower() == "then"]
            passed.append(os.path.join(directory, rel, (thens or steps)[-1]["screenshot"]))
    return (failed + passed)[:limit]


def read_ids(path):
    if not path:
        return None
    with open(path, encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip() and not line.startswith("#")]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("command", choices=["build", "check", "key"])
    parser.add_argument("dir")
    parser.add_argument("--ids")
    parser.add_argument("--out")
    parser.add_argument("--max", type=int, default=3)
    args = parser.parse_args(argv)
    if not os.path.isdir(args.dir):
        print(f"evidence: {args.dir} is not a folder")
        return 1
    scenarios = load(args.dir)
    if args.command == "key":
        for path in key_shots(args.dir, scenarios, args.max):
            print(path)
        return 0
    found = problems(args.dir, scenarios, read_ids(args.ids))
    if args.command == "check":
        for p in found:
            print(f"FAIL {p}")
        print(f"evidence check: {'FAIL' if found else 'PASS'} "
              f"({len(scenarios)} scenarios, {len(found)} problems)")
        return 1 if found else 0
    out = args.out or os.path.join(args.dir, "index.md")
    lines = ["# Evidence", "",
             f"{len(scenarios)} scenarios, {len(found)} problems. Screenshot paths are "
             "relative to this file.", ""]
    base = os.path.relpath(args.dir, os.path.dirname(os.path.abspath(out)))
    base = base.replace(os.sep, "/")
    lines += table(scenarios, base)
    lines += ["", "## Problems", ""]
    lines += [f"- {cell(p)}" for p in found] or ["None."]
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"evidence index: {out} ({len(scenarios)} scenarios, {len(found)} problems)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
