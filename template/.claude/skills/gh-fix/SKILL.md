---
name: gh-fix
description: All fixes - a bug, a slow query or endpoint, a refactor (the bug lane - diagnose, short plan review, a failing test first, fix, acceptance), an investigation only, or in verify an automatic fix round for finding IDs.
argument-hint: "[optional: the bug, the slow thing or the refactor in any words | finding IDs]"
disable-model-invocation: true
---

**First**, read `.claude/gh/workflow/stages.md` (stages, lanes, transitions, owner stops) and `.claude/gh/workflow/state.md` (state, guard, rulings, done gate) and `.claude/gh/workflow/build.md` (the pipeline it reuses); they are not in your context. `.claude/gh/workflow/gates.md` when a gate needs explaining.

## A. Bug lane — `/gh-fix "<description>"` in stage `idle`

The only description of the bug lane: `.claude/gh/workflow/stages.md`, the README and `/gh-build` point here.
The owner stops twice: the short **plan review** and **acceptance**.

1. With no description in `$ARGUMENTS`, ask with `AskUserQuestion`: "What is broken?"
   (options: the likely areas from the specs and recent changes; the owner describes the bug
   under Other — what they did, what they expected, what happened) Then name the change `fix-<short-slug>` yourself
   (`refactor-<short-slug>` for a refactor; say the name in one line; the owner may correct it);
   `openspec new change <name> --schema tdd-clean`;
   `printf '<name>\n' > .claude/change`; `printf '0\n' > .claude/fix-round`;
   `printf 'shape\n' > .claude/phase`,
   `python3 -I .claude/gh/scripts/suppressions_diff.py snapshot --change <name>`. Add `skip_specs: true` to its `.openspec.yaml`.
   Switch to the change's branch as `/gh-shape` (*Start*, step 4) does.
   **Kind**: `bug` (wrong behaviour), `perf` (right answer, too slow or too heavy: a slow
   query or endpoint, N+1, memory, a timeout) or `refactor` (the code changes shape, the
   behaviour does not). Say which in one line; the owner may correct it.
   When the owner only asks *why* something is slow or broken and not for a fix, it is an
   **investigation**: create no change and touch no state file; do step 2 read-only, write
   the report to `docs/explain/<slug>.md`, show a card (cause, numbers, the fix you would
   propose) and stop. The owner starts the fix with `/gh-fix` later.
2. **Diagnose** — nothing in the code changes here. Evidence goes to
   `openspec/changes/<name>/notes/diagnosis.md` (logs and raw output beside it).
   - `bug`: the method in `.claude/gh/vendor/mattpocock/plugins/mattpocock/skills/diagnosing-bugs/SKILL.md`
     (read it; the plugin is off): reproduce, find the root cause.
   - `perf`: **measure first, on realistic data volume** (seed or copy the size the problem
     shows at; say the volume). Database: the exact SQL the code sends (from the ORM's log),
     `EXPLAIN (ANALYZE, BUFFERS)` (or the engine's equivalent) — the plan, row estimates
     against actual rows, seq scans, sorts on disk, lock waits — and the query count per
     request (N+1). Code: a profiler of the stack (`py-spy`, `pprof`, the browser's
     performance panel, …; a tool outside *Approved stack* is asked first, rule 5). Name the
     cause with the numbers that prove it and the baseline: p50 / p95 or the query time, the
     query count, rows read. Every measurement is **at least 3 runs** of one command on the
     same data and warm-up; write the median and the spread between runs.
   - `refactor`: why the code must change shape, and the **guard tests**: the existing tests
     that cover the touched code, each as `<path>::<test name>`. Run them: they must pass now.
     Code the refactor touches that no test covers gets a guard test written first (a task of
     its own, RED → GREEN as a bug), or the refactor shrinks to the covered part.
3. If the bug shows a gap or a contradiction in the specs (the behaviour was never specified,
   or the spec is wrong), or a refactor would change behaviour → propose the **medium** lane to
   the owner (T15): remove `skip_specs`, continue with `/gh-shape` on this change.
4. Write `proposal.md` (why, what changes, `## Lane` = `bug`). Then `printf 'design\n' >
   .claude/phase` and write a short `design.md` (root cause or, for a refactor, why; the fix;
   what it touches), then `printf 'design:plan\n' > .claude/phase` and write `test-plan.md`:
   `## Kind` with `bug`, `perf` or `refactor`; the tests — for `bug` the reproducing test and its
   level; for `perf` a **guard test** that fails on the current code: the query plan uses
   the index (an assertion on `EXPLAIN` output), the query count per request is at most N, or a
   time budget on the seeded volume with a margin against noise; for `refactor` one row per
   guard test, named `<path>::<test name>` in the `Test` column, which must stay green and
   unchanged. An index, migration or query rewrite goes into `design.md` with its trade-off
   (write cost, lock during the migration). `## Quality decisions` copied from the project defaults —
   `python3 -I .claude/gh/scripts/gh_quality.py table --change <name>` prints the nine rows with the bug lane's starting values —, with `stages.autotests` and `stages.load` no (yes for a UI
   bug only when the owner asks) and a
   value changed only for a reason the bug gives; build mode iteratively. Then `tasks.md`
   (`- [ ] 1.1 FIX-1 <title>`). plan-checker does not run in the bug lane.
5. **Plan review** (the short version) per `.claude/gh/owner-gate.md`. Assemble
   `openspec/changes/<name>/review.md` from the sources, with these sections in this order:
   `## Decisions waiting for you` (each with a recommendation), `## Root cause` (refactor: why),
   `## The fix`, `## The test` (the reproducing test, or the guard tests), `## Checks and
   thresholds` (the stages, any value looser than the project default named as such),
   `## Tasks` (one line per task with its `Demo:`), `## Decided for you`. The sources stay the
   truth: an edit goes to them and review.md is assembled again.
   `python3 -I .claude/gh/scripts/trace_check.py review --change <name>` checks the order and
   that review.md is not older than its sources. After approval: `Status: accepted by owner,
   <date>, plan review` in `## Status` of `test-plan.md`. Comments: one agent updates the
   sources and review.md, the chat gets a short "what I changed", and build starts; no second
   approval unless the fix brings something new (a new library, a contract change). A comment
   that widens the scope → the medium lane (T15).
6. `printf 'build:red\n' > .claude/phase`, `python3 -I .claude/gh/scripts/gh_quality.py plugins
   --change <name>` (no stop when it says the settings changed: the security step asks for
   `/reload-plugins`, as in `/gh-build` §3), and continue as `/gh-build`, with these differences:
   no scaffold (unless the fix adds an interface); RED is the reproducing test (`gate-red`
   checks it fails and seals it; the guard records the base as the stage enters build).
   **Refactor: no RED.** In `build:red` run
   `make -f .claude/gh/gh.mk gate-guard GH_FILES="<the guard tests' paths>"`: it runs the guard
   tests, passes only when they are green before the change, and seals them
   (`docs/build/<name>/guard.json`); then `build:green`. From then on `gate-tamper` fails on any
   change to a guard test, so they stay green and unchanged. Review as
   usual, with security beside it (one fix round for both) only if `stages.security` is yes; e2e only the affected autotests, no load. Then
   `/gh-verify` and acceptance in `/gh-release` (archive with `--skip-specs`). For `perf` the
   acceptance card shows **before and after** from the same measurement as step 2 (plan, time, query count;
   at least 3 runs each), saved in `docs/release/<name>/perf.md`. A gain counts only beyond
   the spread between runs: a result within the noise, or worse, is no gain — the fix is
   reverted (back to step 4 with another idea, or the owner decides), never shown as an
   improvement. Every attempt tried and dropped is one line in `notes/diagnosis.md` →
   `## Tried and dropped` (the idea, before → after, why), so it is not tried again.

## B. Fix round — `/gh-fix [V-N-k …]` in stage `verify`

Runs without an owner stop. `/gh-verify` starts it on findings; the owner may also name IDs.
Findings: the IDs given, or all open ones in the latest `docs/verify/<name>/round-N/summary.md`.
If `.claude/fix-round` is already 2, stop: 2 rounds did not fix it, so the owner decides
(accept, change scope, more rounds).

1. **Triage** each finding with the `diagnosing-bugs` method (above): read the failing test, the
   scenario, expected vs actual, the service logs; classify it as
   - **service defect** → task `FIX-n` (reproducing test first);
   - **test defect** (autotest, load scenario or unit test is wrong) → back to its writer;
   - **environment** (Docker, seed, configuration of the run) → `implementer` in build:green;
   - **requirement ambiguity** → the owner (T15, `/gh-shape`).
   Every FIX-n starts with a test that fails on the current code for the reason in the finding
   (the bug reproduced); a test that already passes does not prove the fix.
2. Write `docs/verify/<name>/round-N/fix-plan.md`: one block per finding with class, evidence
   and the fix. It is a record, not an approval.
3. **Ask the owner only** when a fix would change something approved (an acceptance
   criterion, the contract, a design decision, a threshold, the scope) or a finding is a
   requirement ambiguity: one card per `.claude/gh/owner-gate.md` with those decisions only.
   Every other fix goes ahead; the acceptance card lists them with the rulings
   (`notes/rulings.md`), so the owner can overturn any of them, and says "verify found N,
   fixed in K rounds".
4. Increment `.claude/fix-round` through the shell; append `FIX-n` tasks to `tasks.md` (each
   cites the finding and the scenario); `printf 'build:red\n' > .claude/phase` and continue as
   `/gh-build` (T13): fixes checked by the gates, with no new review and no review of the
   fix diff (with a `domain/fintech` or `domain/crypto` pack the fixes of security findings get
   the `security-auditor` fix-check of `/gh-build` section 2), autotests and load rewritten only
   for test defects, then `/gh-verify`. The release drafts the failed verify left in
   `docs/release/<name>/drafts/` are not used as they are: the next verify's drafting
   subagent updates them to the fixed code, and deletes a draft a fix made wrong (one that
   names behaviour that changed).
