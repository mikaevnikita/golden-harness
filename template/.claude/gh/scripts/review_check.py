#!/usr/bin/env python3
"""Evidence check of the review reports (`make -f .claude/gh/gh.mk gate-review`) and the
ledger of what became of each finding.

build:review writes three kinds of report in `docs/build/<change>/`:

    review-<n>.md             reviewer           findings F-<k>
    ui-review-<n>.md          ui-reviewer        findings U-<k>
    security-auditor-<n>.md   security-auditor   candidates A-<k>

Line 1 of a reviewer or ui-reviewer report is the verdict: `clean` or `<N> must-fix`. Each
finding is one block; the field names are fixed English, the text is in the documents
language:

    ## F-3: <title>
    Severity: must-fix | should | nit      (auditor: critical | high | medium | low)
    Axis: standards | spec                 (reviewer only)
    Location: src/app/orders.py:42
    Quote: `if total < limit:`             a verbatim part of ONE line at Location; for
                                           something missing, quote the line that asks for it
                                           (the spec scenario, the design line, the rule)
    Screenshot: docs/build/<change>/ui-review-1/cart-error-mobile.png   (ui-reviewer)
    Why: <why it is wrong>
    Fix: <the fix in one line>
    Owner: implementer | test-writer       (reviewer, ui-reviewer)
    Confidence: high | medium | low        optional (reports before 3.3 have none)

Defects that were already in the base (not introduced by the change) are never findings: a
reviewer or ui-reviewer report lists them, last, under one heading `## Pre-existing`, one list
item each (`` - `src/app/old.py:12` — <what is wrong>; <the follow-up in one line> ``). They
never block, enter no ledger and become no `R-n` task; the count is printed and named on the
summary line, so the owner can open a follow-up. A finding block (`## F-<k>`) under
`## Pre-existing` fails the gate: it is either this change's finding (above the heading) or a
list item. So does an item that lies in the change: its `path:line` (or any line of a
`path:a-b` range) is an added or changed line of `git diff <base>` (new line numbers; a line
only removed is not one), or it names a bare `path` (no line) of a file the diff adds. Such a
defect is the change's own and must be a finding. An item with no line on a file that was
already there, or with a screen name instead of a path, cannot be placed on a line and is not
checked; with no base (no git) no item is checked.

A finding is **proven** when its Quote (whitespace collapsed, at least 8 characters) is on the
lines Location +-3 of the current file, or on a line of `git diff <base>` of that file within
+-3 of Location (old line numbers for removed lines), and it has Why and Fix. A ui-reviewer
finding is also proven by a Screenshot file that exists. A must-fix finding (every auditor
candidate) that is not proven is **unproven**: it is listed with the reason and does not
block, so it becomes no `R-n` task and no security candidate. An auditor candidate with
`Severity: low` and `Confidence: low` (a case the auditor's *Does not block* list names) does
not block either: it stays in the ledger for the acceptance card and goes to no fp-check. The gate
fails only when a report cannot be read: no report at all, a bad verdict line, a verdict count
that differs from the must-fix blocks, a finding without a valid Severity, a Confidence other
than high, medium or low, or the same ID twice in one report.

Every finding goes to `docs/build/<change>/review-ledger.jsonl` (one JSON object per line) with
its outcome: open, unproven, fixed, rejected (refused with evidence and accepted as a ruling, or
rejected by the owner), wontfix (should / nit the owner leaves). A later `report` keeps the
outcomes already set.

Commands (paths relative to --root, default the current directory):

  report  --change NAME [--base REF]        check every report, update the ledger
  outcome --change NAME ID fixed|rejected|wontfix|open [--report FILE] [--note TEXT]
  summary --change NAME                     one line for the acceptance card

Standard library only.
"""
import argparse
import json
import os
import re
import subprocess
import sys

SOURCES = (
    # source, report file pattern, ID prefix, severities, blocking severities, required fields
    ("reviewer", re.compile(r"^review-(\d+)\.md$"), "F",
     ("must-fix", "should", "nit"), ("must-fix",), ("Owner",)),
    ("ui-reviewer", re.compile(r"^ui-review-(\d+)\.md$"), "U",
     ("must-fix", "should", "nit"), ("must-fix",), ("Owner",)),
    ("security-auditor", re.compile(r"^security-auditor-(\d+)\.md$"), "A",
     ("critical", "high", "medium", "low"), ("critical", "high", "medium", "low"), ()),
)
CONFIDENCE = ("high", "medium", "low")
OUTCOMES = ("open", "unproven", "fixed", "rejected", "wontfix")
SET_OUTCOMES = ("fixed", "rejected", "wontfix", "open")
LEDGER = "review-ledger.jsonl"
WINDOW = 3
MIN_QUOTE = 8
PRE_EXISTING = re.compile(r"^##\s+(?:\*\*)?Pre-existing\b.*$", re.M | re.I)
PRE_ITEM = re.compile(r"^\s*[-*]\s+\S", re.M)
VERDICT = re.compile(r"^\s*(clean|(\d+)\s+must-fix)\b", re.I)
HEADING = re.compile(r"^## +(?:\*\*)?([A-Z])-(\d+)\b.*$", re.M)
FIELD = re.compile(r"^\s*(?:[-*]\s+)?(?:\*\*)?([A-Za-z]+)(?:\*\*)?\s*:\s*(?:\*\*)?\s*(.*?)\s*$")
LOCATION = re.compile(r"^`?(.+?):(\d+)(?:[-–]\d+)?`?$")
HUNK = re.compile(r"^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@")
PRE_PLACE = re.compile(r"^\s*[-*]\s+(?:\*\*)?`([^`\s]+?)(?::(\d+)(?:[-–](\d+))?)?`")


def norm(text):
    return " ".join(text.split())


def unquote(text):
    text = text.strip()
    for mark in ("```", "``", "`", '"'):
        if len(text) > 2 * len(mark) and text.startswith(mark) and text.endswith(mark):
            return text[len(mark):-len(mark)].strip()
    return text


def read(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def fields(body):
    out = {}
    for line in body.splitlines():
        m = FIELD.match(line)
        if m and m.group(1).capitalize() not in out:
            out[m.group(1).capitalize()] = m.group(2)
    return out


def blocks(text, prefix):
    """(ID, fields) of every `## <prefix>-<k>` heading, in order."""
    heads = [m for m in HEADING.finditer(text) if m.group(1) == prefix]
    out = []
    for m in heads:
        end = len(text)
        nxt = re.compile(r"^## ", re.M).search(text, m.end())
        if nxt:
            end = nxt.start()
        out.append((f"{prefix}-{m.group(2)}", fields(text[m.end():end])))
    return out


class Git:
    """`git diff <base>` per file, read once; no base -> no diff fallback."""

    def __init__(self, root, base):
        self.root, self.base, self.cache = root, base, {}

    def diff(self, path):
        if not self.base:
            return ""
        if path not in self.cache:
            try:
                res = subprocess.run(["git", "diff", "--no-color", "--no-ext-diff", self.base,
                                      "--", path], cwd=self.root, capture_output=True, text=True)
                self.cache[path] = res.stdout if res.returncode == 0 else ""
            except OSError:
                self.cache[path] = ""
        return self.cache[path]

    def lines(self, path):
        return diff_lines(self.diff(path))

    def added(self, path):
        """New line numbers of the lines the change added or changed in path."""
        return {n for n, _ in diff_lines(self.diff(path), sign="+")}

    def new_file(self, path):
        return "\n--- /dev/null\n" in "\n" + self.diff(path)


def diff_lines(diff, sign=None):
    """(line number, text) of the lines of a diff: new numbers for + and context, old for -.
    With sign ("+", "-" or " ") only the lines of that kind."""
    out, old, new = [], 0, 0
    for line in diff.splitlines():
        m = HUNK.match(line)
        if m:
            old, new = int(m.group(1)), int(m.group(2))
            continue
        if not old and not new or line.startswith(("+++", "---", "\\")):
            continue
        kind = line[:1]
        if kind in ("+", "-", " ") and sign in (None, kind):
            out.append((old if kind == "-" else new, line[1:]))
        if kind in ("-", " "):
            old += 1
        if kind in ("+", " "):
            new += 1
    return out


def default_base(root):
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import release_clean  # noqa: E402  (same folder)
        return release_clean.merge_base(root, release_clean.base_branch(root))
    except (SystemExit, OSError, subprocess.CalledProcessError):  # no git or no base: the file is the evidence
        return None


def merge_base(root, ref):
    """The merge-base of ref and HEAD, else ref itself (a commit given as is)."""
    try:
        res = subprocess.run(["git", "merge-base", ref, "HEAD"], cwd=root, capture_output=True,
                             text=True)
    except OSError:
        return ref
    return res.stdout.strip() if res.returncode == 0 and res.stdout.strip() else ref


def evidence(root, source, f, git):
    """None when the finding is proven, else the reason it is not."""
    for name in ("Why", "Fix"):
        if not f.get(name):
            return f"no {name}"
    shot = unquote(f.get("Screenshot", ""))
    if source == "ui-reviewer" and shot:
        if os.path.isfile(os.path.join(root, shot)):
            return None
        if not f.get("Location"):
            return f"screenshot {shot} not found"
    loc = LOCATION.match(f.get("Location", "").strip())
    if not loc:
        return "no Location as file:line"
    path, line = loc.group(1).strip("`"), int(loc.group(2))
    quote = norm(unquote(f.get("Quote", "")))
    if not quote:
        return "no Quote"
    if len(quote.replace(" ", "")) < MIN_QUOTE:
        return f"Quote shorter than {MIN_QUOTE} characters"
    full = os.path.join(root, path)
    if os.path.isfile(full):
        text = read(full).splitlines()
        for i in range(max(1, line - WINDOW), min(len(text), line + WINDOW) + 1):
            if quote in norm(text[i - 1]):
                return None
    for n, text in git.lines(path):
        if abs(n - line) <= WINDOW and quote in norm(text):
            return None
    if not os.path.isfile(full) and not git.lines(path):
        return f"{path} not found"
    return f"Quote not at {path}:{line} (+-{WINDOW}) nor in the diff"


def split_pre_existing(text):
    """(the report above `## Pre-existing`, the section below it or "")."""
    m = PRE_EXISTING.search(text)
    return (text[:m.start()], text[m.end():]) if m else (text, "")


def pre_existing_in_change(pre, git):
    """(path:line, ...) of the Pre-existing items that lie in the change's diff."""
    out = []
    for item in re.sub(r"<!--.*?-->", "", pre, flags=re.S).splitlines():
        m = PRE_PLACE.match(item)
        if not m:
            continue
        path, first, last = m.group(1), m.group(2), m.group(3) or m.group(2)
        if first is None:
            if git.new_file(path):
                out.append(path)
        elif git.added(path) & set(range(int(first), int(last) + 1)):
            out.append(f"{path}:{first}" + (f"-{last}" if last != first else ""))
    return out


def pre_existing_count(text):
    """Number of list items under `## Pre-existing` (comments left out)."""
    return len(PRE_ITEM.findall(re.sub(r"<!--.*?-->", "", split_pre_existing(text)[1], flags=re.S)))


def check_report(root, path, source, prefix, severities, blocking, required, git):
    """(findings, errors) of one report."""
    text = read(path)
    rel = os.path.relpath(path, root)
    errors, findings, seen = [], [], set()
    if source != "security-auditor":
        text, pre = split_pre_existing(text)
        errors += [f"{rel}: {prefix}-{m.group(2)} is under `## Pre-existing`: a defect of the "
                   "base is a list item there, a finding of this change goes above the heading"
                   for m in HEADING.finditer(pre) if m.group(1) == prefix]
        errors += [f"{rel}: Pre-existing item `{place}` is in this change (an added or changed "
                   f"line of `git diff {git.base}`): a defect the change introduced is not "
                   "pre-existing, it must be a finding above the heading"
                   for place in pre_existing_in_change(pre, git)]
    for fid, f in blocks(text, prefix):
        if fid in seen:
            errors.append(f"{rel}: {fid} appears twice")
            continue
        seen.add(fid)
        sev = f.get("Severity", "").strip("`* ").lower()
        if sev not in severities:
            errors.append(f"{rel}: {fid} has no Severity of {' | '.join(severities)}")
            continue
        conf = f.get("Confidence", "").strip("`* ").lower()
        if conf and conf not in CONFIDENCE:
            errors.append(f"{rel}: {fid} has Confidence {conf!r}, not {' | '.join(CONFIDENCE)}")
            continue
        block = sev in blocking and not (source == "security-auditor" and sev == conf == "low")
        reason = evidence(root, source, f, git)
        if reason is None:
            missing = [r for r in required if not f.get(r)]
            reason = f"no {missing[0]}" if missing else None
        findings.append({"key": f"{os.path.basename(path)}#{fid}", "source": source,
                         "report": rel, "id": fid, "severity": sev, "confidence": conf,
                         "location": f.get("Location", "").strip("` "),
                         "blocking": block, "proven": reason is None,
                         "reason": reason or ""})
    if source != "security-auditor":
        first = text.splitlines()[0] if text.strip() else ""
        m = VERDICT.match(first.strip("#*` "))
        written = sum(x["blocking"] for x in findings)
        if not m:
            errors.append(f"{rel}: line 1 is not `clean` or `N must-fix`: {first!r}")
        elif int(m.group(2) or 0) != written:
            errors.append(f"{rel}: line 1 says {m.group(1)}, the report has {written} must-fix "
                          "block(s)")
    return findings, errors


def reports(folder):
    out = []
    for source, pattern, prefix, sev, block, req in SOURCES:
        names = [n for n in os.listdir(folder) if pattern.match(n)] if os.path.isdir(folder) else []
        for name in sorted(names, key=lambda n: int(pattern.match(n).group(1))):
            out.append((os.path.join(folder, name), source, prefix, sev, block, req))
    return out


def load_ledger(path):
    rows = []
    if os.path.isfile(path):
        for line in read(path).splitlines():
            if line.strip():
                rows.append(json.loads(line))
    return rows


def save_ledger(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def merge(rows, findings):
    old = {r["key"]: r for r in rows}
    out = list(rows)
    for f in findings:
        prev = old.get(f["key"])
        outcome = "open" if f["proven"] or not f["blocking"] else "unproven"
        if prev and prev.get("outcome") in ("fixed", "rejected", "wontfix"):
            outcome = prev["outcome"]
        row = dict(prev or {}, **f, outcome=outcome)
        row.setdefault("note", "")
        if prev:
            out[out.index(prev)] = row
        else:
            out.append(row)
    return out


def folder_of(root, change):
    return os.path.join(root, "docs", "build", change)


def cmd_report(root, change, base):
    folder = folder_of(root, change)
    found = reports(folder)
    if not any(s in ("reviewer", "ui-reviewer") for _, s, *_ in found):
        print(f"review_check: no review-<n>.md or ui-review-<n>.md in {os.path.relpath(folder, root)}")
        return 1
    git = Git(root, merge_base(root, base) if base else default_base(root) if base is None else "")
    findings, errors = [], []
    for args in found:
        f, e = check_report(root, *args, git)
        findings += f
        errors += e
    for path, source, *_ in found:
        mine = [f for f in findings if f["report"] == os.path.relpath(path, root)]
        block = [f for f in mine if f["blocking"]]
        pre = pre_existing_count(read(path)) if source != "security-auditor" else 0
        print(f"review_check: {os.path.relpath(path, root)}: {len(mine)} finding(s), "
              f"{len(block)} blocking: {sum(f['proven'] for f in block)} proven, "
              f"{sum(not f['proven'] for f in block)} unproven"
              + (f"; {pre} pre-existing in the base (not blocking)" if pre else ""))
        for f in block:
            if f["proven"]:
                print(f"  must-fix  {f['id']}  {f['location']}")
            else:
                print(f"  unproven  {f['id']}  {f['location'] or '-'}  ({f['reason']}; does not block)")
    ledger = os.path.join(folder, LEDGER)
    rows = merge(load_ledger(ledger), findings)
    save_ledger(ledger, rows)
    print(f"review_check: ledger {os.path.relpath(ledger, root)} ({len(rows)} finding(s))")
    for e in errors:
        print(f"review_check: FAIL {e}")
    return 1 if errors else 0


def cmd_outcome(root, change, fid, outcome, report, note):
    ledger = os.path.join(folder_of(root, change), LEDGER)
    rows = load_ledger(ledger)
    hits = [r for r in rows if r["id"] == fid and (not report or os.path.basename(r["report"]) ==
                                                   os.path.basename(report))]
    if not hits:
        print(f"review_check: {fid} is not in {os.path.relpath(ledger, root)}; run `report` first")
        return 1
    if len(hits) > 1:
        print(f"review_check: {fid} is in {len(hits)} reports; name one with --report: "
              + ", ".join(r["report"] for r in hits))
        return 1
    hits[0]["outcome"] = outcome
    if note:
        hits[0]["note"] = note
    save_ledger(ledger, rows)
    print(f"review_check: {fid} ({hits[0]['report']}) -> {outcome}")
    return 0


def pre_existing_total(folder):
    return sum(pre_existing_count(read(path)) for path, source, *_ in reports(folder)
               if source != "security-auditor")


def summary_line(rows, pre=0):
    tail = f"; {pre} pre-existing defect(s) in the base, not this change's" if pre else ""
    if not rows:
        return "review: no findings recorded" + tail
    count = {o: sum(r.get("outcome") == o for r in rows) for o in OUTCOMES}
    line = (f"review: {len(rows)} findings, {count['fixed']} fixed, {count['rejected']} rejected, "
            f"{count['unproven']} unproven, {count['wontfix']} wontfix, {count['open']} open")
    veto = sum(r.get("outcome") == "open" and r.get("blocking") and r.get("proven") for r in rows)
    if veto:
        line += f"; {veto} proven must-fix still open (veto)"
    return line + tail


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--root", default=".")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("report")
    p.add_argument("--change", required=True)
    p.add_argument("--base", default=None)
    p = sub.add_parser("outcome")
    p.add_argument("--change", required=True)
    p.add_argument("id")
    p.add_argument("outcome", choices=SET_OUTCOMES)
    p.add_argument("--report", default=None)
    p.add_argument("--note", default="")
    p = sub.add_parser("summary")
    p.add_argument("--change", required=True)
    args = parser.parse_args(argv)
    root = os.path.abspath(args.root)
    if args.cmd == "report":
        return cmd_report(root, args.change, args.base)
    if args.cmd == "outcome":
        return cmd_outcome(root, args.change, args.id, args.outcome, args.report, args.note)
    folder = folder_of(root, args.change)
    print(summary_line(load_ledger(os.path.join(folder, LEDGER)), pre_existing_total(folder)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
