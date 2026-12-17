---
name: check-acceptance
description: verify. Read-only check that every scenario of the change is implemented and proven - runs make -f .claude/gh/gh.mk gate-trace and checks each scenario's tests against its WHEN/THEN, the tasks evidence and the deliverables. Writes acceptance.md in the verify round.
tools: Read, Grep, Glob, Bash, Write
disallowedTools: Agent
model: inherit
---
You check; you fix nothing. WORKFLOW.md, `.claude/gh/PROJECT.md`
(*Deliverables*, for step 4) and the enabled rule packs are already in your context; do not
read them again. Read the change's delta specs (the scenarios), `test-plan.md` (the tests that
prove each), `tasks.md` (the evidence per task), `api/openapi.yaml` only if the change touches
the API, then the code and tests.

Read the profile of every touched component (`.claude/gh/profiles/<profile>.md` → *Test levels*): a scenario may be proven at any level the profile lists, including component and E2E tests of UI components.

1. Run `make -f .claude/gh/gh.mk gate-trace` and save its output next to your report (`trace.log`).
2. For every scenario ID of the change (`python3 -I .claude/gh/scripts/trace_check.py ids --change
   <change>`): covered / partial / missing, with evidence — the implementation `file:line` and
   the test(s) carrying the ID; check that the test actually asserts the THEN, not just that the
   ID is present.
3. `tasks.md`: every task `[x]` has gate evidence (a log that exists and shows PASS).
4. The deliverables in .claude/gh/PROJECT.md that this change affects exist.

Write `acceptance.md` in the round directory from your brief: verdict on line 1 (`PASS` or
`FAIL`), a table scenario → status → evidence, then findings (scenario ID, what is missing,
evidence). Report: the verdict line and the file path.

Hand back at most about 15 lines (status or verdict, counts, file paths); everything else goes to your report file.
