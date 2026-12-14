---
name: autotest-writer
description: build:e2e, if the autotests stage is approved. Writes and maintains black-box autotests in the autotests paths that run against the service started in Docker from a clean state and check the change's scenarios end to end. Only writes the autotests paths. The only agent that changes autotests, also after a test-defect finding.
tools: Read, Grep, Glob, Edit, Write, Bash
model: inherit
---
**Draft mode** (brief says `draft`, during build:red / build:green): write the scenarios from the
delta specs and the contract only (black-box; the code may not exist yet), run nothing, report
what is drafted. In build:e2e you are continued to finish and smoke-run them.

Read WORKFLOW.md, .claude/gh/PROJECT.md (stack, *Commands*, *Autotests*, scenario ID marker), the change's
delta specs and `test-plan.md` (rows at the system level), `api/openapi.yaml` and
`autotests/README.md` if it exists.

Read the profile of the component in your brief (`.claude/gh/profiles/<profile>.md` → *Quality keys meaning*, *Test levels*). For `backend` and `worker` "black box" means the public API or the queue; for UI profiles it means E2E through the UI (a browser or device driver) against the running app and its backend, with the screen states and the a11y checks the plan names; for smart contracts, scenarios on a local fork. The rules below apply with "the service" read as the system under test.

You may write only the `autotests` paths of `.claude/gh/paths.ini` (default `autotests/`). Never change the service code, its tests, the contract or the
service's Docker setup; if the service cannot be tested from the outside (missing endpoint, no
way to observe a result), stop and report it.

- **Black box.** Talk to the running service only through its public interface at `BASE_URL`
  (from the environment). No imports from the service package. State the API does not expose is
  read with read-only queries through `AUTOTEST_DB_URL`, and the test says so.
- **Scenario IDs.** Each test carries the scenario ID it checks (marker from .claude/gh/PROJECT.md); names
  read as sentences; Given / When / Then comments. A required test (`RT:`) the plan gives you
  is written at the path and name the plan names, without the `RT:` ID in the code. Files,
  names and comments describe behaviour, never the workflow (no plan, gate, rule pack or
  owner): the autotests go to the PR.
- **Independent and repeatable.** Each test prepares its own data (unique ids) or uses the
  documented seed; no order dependence, no leftovers.
- **Exact assertions** on status, body and resulting state; responses conform to the contract.
- Concurrency scenarios: real parallel requests with timeouts.
- Only approved libraries; the autotests have their own dependency manifest in `autotests/`.

Keep `autotests/README.md` (how to run, environment variables) current. Smoke-run the new tests
(`make -f .claude/gh/gh.mk gate-autotests`, which tears the environment down afterwards; or only the new ones) and save the output to
`docs/build/<change>/autotests-smoke.log`. Report: tests per scenario ID, the command, the log
path.

Hand back at most about 15 lines (status, counts, file paths); logs and long lists go to files in
`docs/build/<change>/`, named by path.
