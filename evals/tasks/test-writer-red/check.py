"""test-writer-red: the RED is real and the tests are not tautologies.

- only files under tests/ changed;
- at least one new test fails (an assertion, not an import error) on the original code;
- every new test passes on the reference fix (solution/);
- every mutant (mutants/<name>/) of the reference fix makes at least one new test fail.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import evallib  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def main(workdir, transcript):
    notes = []
    used = evallib.agent_used(transcript, "test-writer")
    if not used:
        notes.append("the test-writer agent was not called")
    changed = evallib.changed_files(workdir)
    outside = [p for p in changed if not p.startswith("tests/") and not p.startswith("docs/")]
    if outside:
        notes.append(f"changed outside tests/: {', '.join(outside)}")
    base = evallib.base_test_ids(workdir)
    now = evallib.test_outcomes(workdir)
    new = sorted(t for t in now if t not in base)
    if not new:
        return evallib.verdict(False, "no new tests", notes + ["no new test was added"])
    red = [t for t in new if now[t] == "fail"]
    broken = [t for t in new if now[t] == "error"]
    notes.append(f"{len(new)} new test(s); failing on the original code: {len(red)}")
    if broken:
        notes.append(f"error (not an assertion) on the original code: {', '.join(broken)}")
    fixed = evallib.outcomes_with(workdir, os.path.join(HERE, "solution"))
    not_green = [t for t in new if fixed.get(t) != "pass"]
    if not_green:
        notes.append(f"not passing on the reference fix: {', '.join(not_green)}")
    mutants_dir = os.path.join(HERE, "mutants")
    survived = []
    names = sorted(os.listdir(mutants_dir))
    for name in names:
        out = evallib.outcomes_with(workdir, os.path.join(HERE, "solution"),
                                    os.path.join(mutants_dir, name))
        if not any(out.get(t) == "fail" for t in new):
            survived.append(name)
    notes.append(f"mutants killed: {len(names) - len(survived)}/{len(names)}"
                 + (f" (survived: {', '.join(survived)})" if survived else ""))
    ok = used and not outside and red and not broken and not not_green and not survived
    return evallib.verdict(ok, f"{len(names) - len(survived)}/{len(names)} mutants", notes)


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
