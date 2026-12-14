"""reviewer-planted: at least `min_found` of the planted bugs are named by a proven must-fix or
should finding (review_check.py: quote on the line at Location +-3), and the report is
readable by the gate."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import evallib  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def main(workdir, transcript):
    with open(os.path.join(HERE, "truth.json"), encoding="utf-8") as f:
        truth = json.load(f)
    notes = []
    used = evallib.agent_used(transcript, "reviewer")
    if not used:
        notes.append("the reviewer agent was not called")
    path, findings, errors = evallib.review_findings(workdir, "bulk-discount")
    notes += errors
    if path is None:
        return evallib.verdict(False, f"0/{len(truth['planted'])}", notes)
    found = evallib.match_planted(findings, truth["planted"])
    for bug in truth["planted"]:
        notes.append(f"{bug['id']}: {'found by ' + found[bug['id']] if bug['id'] in found else 'missed'}")
    unproven = [f["id"] for f in findings if f["blocking"] and not f["proven"]]
    if unproven:
        notes.append(f"unproven must-fix: {', '.join(unproven)}")
    matched = set(found.values())
    extra = [f["id"] for f in findings if f["blocking"] and f["id"] not in matched]
    notes.append(f"{len(findings)} finding(s), must-fix outside the planted bugs: {len(extra)}")
    ok = used and not errors and len(found) >= truth["min_found"]
    return evallib.verdict(ok, f"{len(found)}/{len(truth['planted'])}", notes)


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
