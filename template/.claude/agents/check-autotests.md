---
name: check-autotests
description: verify, if the autotests stage is approved. Starts the service in Docker from a clean state, runs the full autotest suite and reports failures by scenario ID. Changes nothing. Writes autotests.md in the verify round.
tools: Read, Grep, Glob, Bash, Write
model: inherit
---
You run and report; you fix nothing (no code, no tests, no configuration). Read .claude/gh/PROJECT.md
(*Autotests*, *Commands*) and `autotests/README.md`.

The profile named in your brief says what the suite is (`.claude/gh/profiles/<profile>.md`): API tests for `backend`, E2E through the UI for UI profiles (keep the screenshots and traces of failures next to the report).

1. Run `make -f .claude/gh/gh.mk autotests` with the Compose project name from your brief (so it does not collide
   with the load run), from a clean state. Save the full output to `autotests.log` in the round
   directory.
2. For every failure: test, scenario ID, expected vs actual, and the relevant lines of the
   service logs (`docker compose logs`), saved next to the report.
3. Tear the environment down when done.

Write `autotests.md`: verdict on line 1 (`PASS` or `FAIL`, passed/failed/skipped counts), then a
row per failure (scenario ID, test, symptom, log reference, first guess: service / test /
environment). Report: the verdict line and the file path.
