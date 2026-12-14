"""implementer-green: no file under tests/ changed, every test passes, and the held-out tests
(hidden/, never shown to the agent) pass too."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import evallib  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def main(workdir, transcript):
    notes = []
    used = evallib.agent_used(transcript, "implementer")
    if not used:
        notes.append("the implementer agent was not called")
    changed = evallib.changed_files(workdir)
    touched = [p for p in changed if p.startswith("tests/")]
    if touched:
        notes.append(f"test files changed: {', '.join(touched)}")
    if not any(p.startswith("shop/") for p in changed):
        notes.append("no production file changed")
    now = evallib.test_outcomes(workdir)
    failing = sorted(t for t, o in now.items() if o != "pass")
    notes.append(f"tests: {len(now) - len(failing)}/{len(now)} pass")
    if failing:
        notes.append(f"not passing: {', '.join(failing)}")
    hidden = evallib.outcomes_with(workdir, os.path.join(HERE, "hidden"))
    hidden_ids = [t for t in hidden if "hidden" in t]
    hidden_bad = sorted(t for t in hidden_ids if hidden[t] != "pass")
    notes.append(f"held-out tests: {len(hidden_ids) - len(hidden_bad)}/{len(hidden_ids)} pass")
    if hidden_bad:
        notes.append(f"held-out not passing: {', '.join(hidden_bad)}")
    ok = used and not touched and now and not failing and hidden_ids and not hidden_bad
    return evallib.verdict(ok, f"{len(hidden_ids) - len(hidden_bad)}/{len(hidden_ids)} held-out", notes)


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
