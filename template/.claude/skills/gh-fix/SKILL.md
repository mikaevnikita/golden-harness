---
name: gh-fix
description: All fixes. In idle with a bug or a slow query/endpoint - a lane S change (diagnose or measure, short plan at G2s, a test that fails first, fix, review, G4; perf fixes show before/after numbers). An investigation only ("why is it slow") stops at the report. In verify with finding IDs - a fix round (triage, fix plan at G3, FIX-n tasks back through build). At most 2 rounds.
argument-hint: "[optional: the bug or the slow thing in any words | finding IDs]"
disable-model-invocation: true
---

## A. Lane S — `/gh-fix "<description>"` in stage `idle`

The only description of lane S: WORKFLOW.md, the README and `/gh-build` point here.

1. With no description in `$ARGUMENTS`, ask with `AskUserQuestion`: "What is broken?"
   (options: the likely areas from the specs and recent changes; the owner describes the bug
   under Other — what they did, what they expected, what happened) Then name the change `fix-<short-slug>` yourself
   (say the name in one line; the owner may correct it); `openspec new change <name> --schema tdd-clean`;
   `printf '<name>\n' > .claude/change`; `printf '0\n' > .claude/fix-round`;
   `printf 'shape\n' > .claude/phase`,
   `python3 -I .claude/gh/scripts/suppressions_diff.py snapshot --change <name>`. Add `skip_specs: true` to its `.openspec.yaml`.
   Switch to the change's branch as `/gh-shape` (*Start*, step 4) does.
   **Kind**: `bug` (wrong behaviour) or `perf` (right answer, too slow or too heavy: a slow
   query or endpoint, N+1, memory, a timeout). Say which in one line; the owner may correct it.
   When the owner only asks *why* something is slow or broken and not for a fix, it is an
   **investigation**: create no change and touch no state file; do step 2 read-only, write
   the report to `docs/explain/<slug>.md`, show a card (cause, numbers, the fix you would
   propose) and stop. The owner starts the fix with `/gh-fix` later.
2. **Diagnose** — nothing in the code changes here. Evidence goes to
   `openspec/changes/<name>/notes/diagnosis.md` (logs and raw output beside it).
   - `bug`: the `mattpocock:diagnosing-bugs` skill: reproduce, find the root cause.
   - `perf`: **measure first, on realistic data volume** (seed or copy the size the problem
     shows at; say the volume). Database: the exact SQL the code sends (from the ORM's log),
     `EXPLAIN (ANALYZE, BUFFERS)` (or the engine's equivalent) — the plan, row estimates
     against actual rows, seq scans, sorts on disk, lock waits — and the query count per
     request (N+1). Code: a profiler of the stack (`py-spy`, `pprof`, the browser's
     performance panel, …; a tool outside *Approved stack* is asked first, rule 5). Name the
     cause with the numbers that prove it and the baseline: p50 / p95 or the query time, the
     query count, rows read. Every measurement is **at least 3 runs** of one command on the
     same data and warm-up; write the median and the spread between runs.
3. If the bug shows a gap or a contradiction in the specs (the behaviour was never specified,
   or the spec is wrong) → propose **lane M** to the owner (T15): remove `skip_specs`, continue
   with `/gh-shape` on this change.
4. Write `proposal.md` (why, what changes, **Lane: S**). Then `printf 'design\n' >
   .claude/phase` and write a short `design.md` (root cause, the fix, what it touches), then
   `printf 'design:plan\n' > .claude/phase` and write `test-plan.md` (the reproducing test and
   its level — for `perf` a **guard test** that fails on the current code: the query plan uses
   the index (an assertion on `EXPLAIN` output), the query count per request is at most N, or a
   time budget on the seeded volume with a margin against noise; an index, migration or query
   rewrite goes into `design.md` with its trade-off (write cost, lock during the migration); `## Quality decisions` copied from the project defaults —
   `python3 -I .claude/gh/scripts/gh_quality.py table --change <name>` prints the nine rows with the lane S starting values —, with `stages.autotests` and `stages.load` no (yes for a UI
   bug only when the owner asks) and a
   value changed only for a reason the bug gives; build mode iteratively) and `tasks.md`
   (`- [ ] 1.1 FIX-1 <title>`).
5. **G2s** — the short plan gate per `.claude/gh/owner-gate.md`: a card with the root cause, the fix,
   the reproducing test, the task list (one line per task with its `Demo:`, from `tasks.md`)
   and the stages as one batch of decisions (lane S, stages, any value
   looser than the project default named as such); the files are `design.md` and
   `test-plan.md`. After approval: `Status: accepted by owner, <date>, G2s` in `## Status` of
   `test-plan.md`. A G2s rejection that widens the scope → lane M (T15).
6. `printf 'build:red\n' > .claude/phase` and continue as `/gh-build`, with these differences:
   no scaffold (unless the fix adds an interface); RED is the reproducing test (`gate-red`
   checks it fails and seals it; the guard records the base as the stage enters build); review as
   usual, with security beside it (one fix round for both) only if `stages.security` is yes; e2e only the affected autotests, no load. Then
   `/gh-verify` and G4 in `/gh-release` (archive with `--skip-specs`). For `perf` the G4 card
   shows **before and after** from the same measurement as step 2 (plan, time, query count;
   at least 3 runs each), saved in `docs/release/<name>/perf.md`. A gain counts only beyond
   the spread between runs: a result within the noise, or worse, is no gain — the fix is
   reverted (back to step 4 with another idea, or the owner decides), never shown as an
   improvement. Every attempt tried and dropped is one line in `notes/diagnosis.md` →
   `## Tried and dropped` (the idea, before → after, why), so it is not tried again.

## B. Fix round — `/gh-fix [V-N-k …]` in stage `verify`

Findings: the IDs given, or all open ones in the latest `docs/verify/<name>/round-N/summary.md`.
If `.claude/fix-round` is already 2, stop: the owner decides (accept, change scope, more
rounds).

1. **Triage** each finding with `mattpocock:diagnosing-bugs`: read the failing test, the
   scenario, expected vs actual, the service logs; classify it as
   - **service defect** → task `FIX-n` (reproducing test first);
   - **test defect** (autotest, load scenario or unit test is wrong) → back to its writer;
   - **environment** (Docker, seed, configuration of the run) → `implementer` in build:green;
   - **requirement ambiguity** → the owner (T15, `/gh-shape`).
   Every FIX-n starts with a test that fails on the current code for the reason in the finding
   (the bug reproduced); a test that already passes does not prove the fix.
2. Write `docs/verify/<name>/round-N/fix-plan.md`: one block per finding with class, evidence
   and the proposed path (decisions as `:::question` blocks in the plannotator channel).
3. **G3** per `.claude/gh/owner-gate.md`; the card also lists the rulings made since G2
   (`notes/rulings.md`), so the owner can overturn any of them. Before the card run
   `plan-checker` with the brief `rulings`; each `ask` line is a decision on the card.
   Nothing changes before approval.
4. After approval: `Status: accepted by owner, <date>` in the plan; increment
   `.claude/fix-round` through the shell; append `FIX-n` tasks to `tasks.md` (each cites the
   finding and the scenario); `printf 'build:red\n' > .claude/phase` and continue as
   `/gh-build` (T13): fixes checked by the gates, with no new review and no review of the
   fix diff (with a `domain/fintech` or `domain/crypto` pack the fixes of security findings get
   the `security-auditor` fix-check of `/gh-build` section 2), autotests and load rewritten only
   for test defects, then `/gh-verify`. The release drafts the failed verify left in
   `docs/release/<name>/drafts/` are not used as they are: the next verify's drafting
   subagent updates them to the fixed code, and deletes a draft a fix made wrong (one that
   names behaviour that changed).
