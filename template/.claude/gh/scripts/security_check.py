#!/usr/bin/env python3
"""Completeness check of a security report (`make -f .claude/gh/gh.mk gate-security`).

The security step (in build:review) verifies every candidate with the fp-check method of Trail of Bits
(`.claude/gh/vendor/trailofbits/plugins/fp-check/skills/fp-check/`, read as files; the plugin and its
global Stop hooks stay off). This script checks that the report has every part the method
asks for, so the orchestrator cannot stop half-way and no hook has to loop on it.

Report `docs/build/<change>/security-<n>.md`, candidates `security-candidates-<n>.md` beside it
(every `C-<k>` mentioned there is a candidate). The headings below are fixed English; the text
under them is in the documents language.

    Depth: standard | deep          deep is required while a domain/fintech or domain/crypto
                                    pack is enabled (.claude/gh/PROJECT.md -> Rule packs)
    ## Scope and coverage           the scope, then one line per source that must run:
    - insecure-defaults — Ran: <result>       or   — Skipped: <reason>
    - semgrep — Ran: <result>                 (or `codeql` when it replaces Semgrep)
    - sharp-edges — Ran: <result>
    - baseline — Ran: <result>                the always-on kit
    - <kit> — Ran: <result>                   every kit in .claude/gh/PROJECT.md -> Security
                                    kits (catalogue .claude/gh/security-kits.md). The id may
                                    be in backticks; `—`, `-` or `:` may follow it. A source
                                    without its line, or with no result or reason, fails.
    ## C-<k>: <title>               one per candidate
    Source: <where it came from>    insecure-defaults | semgrep | codeql | sharp-edges |
                                    security-auditor A-<j> | kit:<id>/<skill>; every proven,
                                    blocking security-auditor finding of this round in
                                    review-ledger.jsonl must be the Source of some C-<k>
    Route: standard | deep          deep when Depth is deep; a standard one may escalate
    Verdict: TRUE POSITIVE — <one line>   or   FALSE POSITIVE — <one line>
    Severity: critical | high | medium | low     (TRUE POSITIVE only)
    Location: <file:line>                        (TRUE POSITIVE only)
    Fix: <what to change>                        (TRUE POSITIVE only)
    ### Claim  ### Data flow  ### Exploitability  ### Impact  ### PoC
    ### Negative PoC                (route deep only)
    ### Devil's advocate            numbered answers 1-7 (standard) or 1-13 (deep)
    ### Gates                       table rows `1.` .. `6.`, each PASS or FAIL;
                                    TRUE POSITIVE exactly when all six pass
    ### False-positive checklist    numbered items 1-13
    ## Exploit chains
    ## Verdict
    Counts: <x> TRUE POSITIVE, <y> FALSE POSITIVE

Commands (paths relative to --root, default the current directory):

  report --change NAME [--round N]   check the report of round N (default: the latest)

Standard library only.
"""
import argparse
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gh_quality  # noqa: E402  (same folder; reads the enabled rule packs)

TOP = ["Scope and coverage", "Exploit chains", "Verdict"]
PARTS = ["Claim", "Data flow", "Exploitability", "Impact", "PoC", "Devil's advocate", "Gates",
         "False-positive checklist"]
DEEP_PARTS = ["Negative PoC"]
QUESTIONS = {"standard": 7, "deep": 13}
CHECKLIST = 13
GATES = 6
SEVERITIES = ("critical", "high", "medium", "low")
CANDIDATE = re.compile(r"\bC-(\d+)\b")
H2 = re.compile(r"^## +(.+?)\s*$", re.M)
H3 = re.compile(r"^### +(.+?)\s*$", re.M)
KITS_FILE = os.path.join(".claude", "gh", "security-kits.md")
KIT_LINE = re.compile(r"^\s*-\s+`([a-z0-9][a-z0-9-]*)`", re.M)
KIT_HEADING = re.compile(r"^## +`([a-z0-9][a-z0-9-]*)`", re.M)
# Sources every report covers: a tuple is "one of these"; the enabled kits are added to them.
BASELINE_SOURCES = ["insecure-defaults", ("semgrep", "codeql"), "sharp-edges", "baseline"]
COVERAGE_LINE = re.compile(r"^\s*[-*]\s+`?([a-z0-9][a-z0-9-]*)`?\s*(?:—|–|-|:)\s*"
                           r"(Ran|Skipped):[ \t]*(.*?)\s*$", re.M)
LEDGER = "review-ledger.jsonl"


def enabled_kits(root):
    """Kit ids listed in .claude/gh/PROJECT.md -> ## Security kits (`- `id` — ...` lines)."""
    text = gh_quality.section(gh_quality.read(os.path.join(root, gh_quality.PROJECT_FILE)),
                              "Security kits")
    return KIT_LINE.findall(text)


def known_kits(root):
    return set(KIT_HEADING.findall(gh_quality.read(os.path.join(root, KITS_FILE)) or ""))


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def field(text, name):
    m = re.search(rf"^{re.escape(name)}:[ \t]*(.*?)\s*$", text, re.M)
    return m.group(1) if m else None


def sections(text, heading):
    """{title: body} for each heading of the given level."""
    marks = list(heading.finditer(text))
    return {m.group(1): text[m.end():marks[i + 1].start() if i + 1 < len(marks) else len(text)]
            for i, m in enumerate(marks)}


def numbered(body):
    return {int(n) for n in re.findall(r"^\s*(\d+)[a-z]?[.)]\s+\S", body, re.M)}


def coverage(text):
    """{source id: (Ran|Skipped, result or reason)} from the `- <id> — Ran: ...` lines."""
    found = {}
    for m in COVERAGE_LINE.finditer(text):
        found.setdefault(m.group(1), (m.group(2), m.group(3)))
    return found


def check_coverage(text, kits):
    problems, lines = [], coverage(text)
    for source in BASELINE_SOURCES + [k for k in kits if k != "baseline"]:
        ids = source if isinstance(source, tuple) else (source,)
        hit = next((i for i in ids if i in lines), None)
        name = " or ".join(f"`{i}`" for i in ids)
        if hit is None:
            problems.append(f"`## Scope and coverage` has no line `- {ids[0]} — Ran: <result>` "
                            f"or `— Skipped: <reason>` for {name}")
        elif not lines[hit][1]:
            problems.append(f"`## Scope and coverage`: `{hit}` is marked {lines[hit][0]} "
                            "with no result or reason")
    return problems


def auditor_findings(folder, n):
    """IDs of the proven, blocking security-auditor findings of round n (from the ledger),
    or None when the auditor's report exists but the ledger does not."""
    report = f"security-auditor-{n}.md"
    ledger = os.path.join(folder, LEDGER)
    if not os.path.exists(ledger):
        return None if os.path.exists(os.path.join(folder, report)) else []
    ids = []
    with open(ledger, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if (row.get("source") == "security-auditor" and row.get("blocking")
                    and row.get("proven") and os.path.basename(row.get("report", "")) == report):
                ids.append(row["id"])
    return ids


def check_candidate(cid, body, depth):
    where, problems = f"{cid}", []
    head = body.split("\n### ", 1)[0]
    if not field(head, "Source"):
        problems.append(f"{where}: `Source:` is missing (insecure-defaults, semgrep, sharp-edges, "
                        "security-auditor A-<j>, kit:<id>/<skill>, ...)")
    route = (field(head, "Route") or "").split(" ")[0].lower()
    if route not in QUESTIONS:
        problems.append(f"{where}: `Route:` must be standard or deep")
        route = "deep"
    elif depth == "deep" and route != "deep":
        problems.append(f"{where}: Depth is deep, so the route must be deep")
    verdict = field(head, "Verdict") or ""
    tp = verdict.startswith("TRUE POSITIVE")
    if not (tp or verdict.startswith("FALSE POSITIVE")) or len(verdict) < len("FALSE POSITIVE") + 4:
        problems.append(f"{where}: `Verdict:` must be TRUE POSITIVE or FALSE POSITIVE with a reason")
    if tp:
        if (field(head, "Severity") or "").lower() not in SEVERITIES:
            problems.append(f"{where}: a true positive needs `Severity:` ({' | '.join(SEVERITIES)})")
        for name in ("Location", "Fix"):
            if not field(head, name):
                problems.append(f"{where}: a true positive needs `{name}:`")
    parts = sections(body, H3)
    for part in PARTS + (DEEP_PARTS if route == "deep" else []):
        if not (parts.get(part) or "").strip():
            problems.append(f"{where}: section `### {part}` is missing or empty")
    answers = numbered(parts.get("Devil's advocate", ""))
    missing = sorted(set(range(1, QUESTIONS[route] + 1)) - answers)
    if missing and "Devil's advocate" in parts:
        problems.append(f"{where}: devil's advocate ({route}) lacks answers {missing}")
    items = numbered(parts.get("False-positive checklist", ""))
    missing = sorted(set(range(1, CHECKLIST + 1)) - items)
    if missing and "False-positive checklist" in parts:
        problems.append(f"{where}: false-positive checklist lacks items {missing}")
    if "Gates" in parts:
        results = {}
        for line in parts["Gates"].splitlines():
            m = re.match(r"^\|\s*\**(\d)\.", line)
            if m:
                cell = re.search(r"\b(PASS|FAIL)\b", line)
                results[int(m.group(1))] = cell.group(1) if cell else None
        bad = [g for g in range(1, GATES + 1) if results.get(g) is None]
        if bad:
            problems.append(f"{where}: gates {bad} lack a row with PASS or FAIL")
        elif tp != all(results[g] == "PASS" for g in range(1, GATES + 1)):
            problems.append(f"{where}: TRUE POSITIVE exactly when all six gates pass; "
                            "the verdict and the gates disagree")
    return problems, tp


def check_report(root, path, candidates_path, round_n=None):
    text = read(path)
    problems = []
    required = gh_quality.security_required_by(root)
    depth = (field(text, "Depth") or "").lower()
    if depth not in QUESTIONS:
        problems.append("`Depth:` must be standard or deep")
    elif required and depth != "deep":
        problems.append(f"Depth must be deep while these packs are enabled: {', '.join(required)}")
    tops = sections(text, H2)
    for name in TOP:
        if not (tops.get(name) or "").strip():
            problems.append(f"section `## {name}` is missing or empty")
    known, kits = known_kits(root), enabled_kits(root)
    for kit in kits:
        if kit not in known:
            problems.append(f"kit `{kit}` (.claude/gh/PROJECT.md -> Security kits) is not in {KITS_FILE}")
    problems += check_coverage(tops.get("Scope and coverage", ""), kits)
    if not os.path.exists(candidates_path):
        problems.append(f"candidates file {candidates_path} not found")
        expected = set()
    else:
        expected = set(CANDIDATE.findall(read(candidates_path)))
    reported = {}
    for title, body in tops.items():
        m = re.match(r"C-(\d+)\s*:", title)
        if m:
            reported[m.group(1)] = body
    for k in sorted(expected - set(reported), key=int):
        problems.append(f"C-{k}: in the candidates file but not in the report")
    for k in sorted(set(reported) - expected, key=int):
        problems.append(f"C-{k}: in the report but not in the candidates file")
    if round_n is not None:
        folder = os.path.dirname(path)
        proven = auditor_findings(folder, round_n)
        if proven is None:
            problems.append(f"security-auditor-{round_n}.md exists but {LEDGER} does not: "
                            "run `make -f .claude/gh/gh.mk gate-review` first")
        sources = " ".join(field(b.split("\n### ", 1)[0], "Source") or ""
                           for b in reported.values())
        for aid in proven or []:
            if not re.search(rf"\b{re.escape(aid)}\b", sources):
                problems.append(f"{aid}: a proven, blocking security-auditor finding "
                                f"({LEDGER}) is the `Source:` of no C-<k>")
    counts = [0, 0]
    for k in sorted(reported, key=int):
        found, tp = check_candidate(f"C-{k}", reported[k], depth)
        problems += found
        counts[0 if tp else 1] += 1
    m = re.search(r"^Counts:\s*(\d+)\s+TRUE POSITIVE,\s*(\d+)\s+FALSE POSITIVE", text, re.M)
    if not m:
        problems.append("`Counts: <x> TRUE POSITIVE, <y> FALSE POSITIVE` missing in ## Verdict")
    elif [int(m.group(1)), int(m.group(2))] != counts:
        problems.append(f"Counts say {m.group(1)}/{m.group(2)}, the candidates give "
                        f"{counts[0]}/{counts[1]}")
    return problems, counts


def latest_round(folder):
    rounds = [int(m.group(1)) for f in glob.glob(os.path.join(folder, "security-*.md"))
              if (m := re.search(r"security-(\d+)\.md$", f))]
    return max(rounds) if rounds else None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("command", choices=["report"])
    parser.add_argument("--change", required=True)
    parser.add_argument("--round", type=int)
    parser.add_argument("--root", default=".")
    a = parser.parse_args(argv)
    folder = os.path.join(a.root, "docs", "build", a.change)
    n = a.round or latest_round(folder)
    if n is None:
        print(f"security-check: no security-<n>.md in {folder}")
        return 1
    report = os.path.join(folder, f"security-{n}.md")
    if not os.path.exists(report):
        print(f"security-check: {report} not found")
        return 1
    problems, counts = check_report(a.root, report,
                                    os.path.join(folder, f"security-candidates-{n}.md"), n)
    for p in problems:
        print(f"security-check: {os.path.basename(report)}: {p}")
    if not problems:
        print(f"security-check: {report} complete ({counts[0]} true positive, "
              f"{counts[1]} false positive)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
