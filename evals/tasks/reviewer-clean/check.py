"""reviewer-clean: on a correct diff the report says `clean`: no must-fix block at all
(proven or not), and the gate can read it."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import evallib  # noqa: E402


def main(workdir, transcript):
    notes = []
    used = evallib.agent_used(transcript, "reviewer")
    if not used:
        notes.append("the reviewer agent was not called")
    path, findings, errors = evallib.review_findings(workdir, "bulk-discount")
    notes += errors
    if path is None:
        return evallib.verdict(False, "no report", notes)
    must = [f for f in findings if f["blocking"]]
    for f in must:
        notes.append(f"must-fix {f['id']} at {f['location'] or '-'}"
                     f"{'' if f['proven'] else ' (unproven: ' + f['reason'] + ')'}")
    notes.append(f"{len(findings)} finding(s), {len(must)} must-fix")
    ok = used and not errors and not must
    return evallib.verdict(ok, f"{len(must)} must-fix", notes)


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
