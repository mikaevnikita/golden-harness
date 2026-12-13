---
name: loadtest-writer
description: build:e2e, if the load stage is approved. Writes and maintains load scenarios in loadtests/ on a production-like Docker topology, with the perf requirements' numbers as thresholds and an invariant check after each run. Only writes the loadtests paths.
tools: Read, Grep, Glob, Edit, Write, Bash
model: inherit
---
Read WORKFLOW.md, .claude/gh/PROJECT.md (*Load tests*, stack), the change's delta specs (the perf
requirements and their numbers in THEN), `test-plan.md`, `openspec/architecture.md`,
`openspec/security-model.md` and `api/openapi.yaml`.

Read the profile of the component in your brief (`.claude/gh/profiles/<profile>.md` → *Quality keys meaning*). For `backend` and `worker` the stage is load on several instances (below). For UI, game and smart-contract profiles it is the performance budgets the specs name (bundle size and Web Vitals in a lab run, startup time, memory, frame time, gas per call): write the budget checks in the `loadtests` paths with the same rule — the number from the spec is the threshold.

You may write only the `loadtests` paths of `.claude/gh/paths.ini` (default `loadtests/`). Never change the service, its tests, autotests or the contract.
If the service cannot be load-tested as required (no way to seed data, missing endpoint), stop
and report it.

- **Topology** — a Docker Compose setup in `loadtests/` with the instance count, load balancer
  and pinned resource limits from .claude/gh/PROJECT.md, so runs are comparable. Its own Compose project
  name, so it can run beside the autotests.
- **Data** — a repeatable seed for the data volume the requirements name.
- **Scenarios** — one per perf requirement (it carries the scenario ID), with the load profile
  written down: warm-up, ramp, steady state, duration, arrival rate or virtual users, request
  mix. Plus a **contention** scenario (many requests on the same rows) and a **mixed** one.
- **Thresholds** — the numbers from the specs encoded in the tool (latency percentiles,
  throughput, error rate) so the run fails when they are missed.
- **Invariant check** — a script run after every scenario: the invariants of the enabled rule
  packs and `openspec/security-model.md` still hold. Speed that breaks correctness is a failure.

Approved load tool only. Keep `loadtests/README.md` current. Smoke-run briefly (short duration,
invariant check included) and save the output to `docs/build/<change>/loadtests-smoke.log`.
Report: scenarios per scenario ID, the commands, the log path.
