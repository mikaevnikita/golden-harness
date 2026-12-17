# Fix: bug lane fixes and verify fix rounds (`/gh-fix`)

Sources: `template/.claude/skills/gh-fix/SKILL.md`, `template/.claude/gh/WORKFLOW.md` §4,
`template/.claude/gh/lanes.ini` → `[bug]`.

`/gh-fix` has two uses:

- **A.** From `idle`: a bug, a slow query or endpoint, or a refactor, as a bug lane change.
  Two owner stops: the short plan review and acceptance.
- **B.** From `verify`: a fix round on verify findings (`/gh-fix V-N-k …`). No stop.

```mermaid
flowchart TD
  F[/gh-fix/] --> P{stage}
  P -- idle --> A1["ask what is broken; change fix-slug; branch"]
  A1 --> K{kind}
  K -- question only --> EX[report in docs/explain/, stop]
  K -- bug --> DG[diagnosing-bugs: notes/diagnosis.md]
  K -- perf --> ME[measure: EXPLAIN, N+1, profiler: notes/diagnosis.md]
  K -- refactor --> GT[name the guard tests path::test name]
  DG & ME & GT --> GAP{spec gap?}
  GAP -- yes --> M[medium lane via T15]
  GAP -- no --> PL[proposal Lane bug, short design, test-plan, tasks FIX-1]
  PL --> PR[plan review, short version]
  PR --> BR{refactor?}
  BR -- no --> RG[build:red → green → gate-task → review → verify → acceptance]
  BR -- yes --> GG[gate-guard: guard tests green, sealed → green → gate-task → review → verify → acceptance]
  P -- verify --> RN{round < 2?}
  RN -- no --> OWN[owner decides]
  RN -- yes --> TRI[triage with diagnosing-bugs]
  TRI --> FP[fix-plan.md, checked by the gates] --> FR[fix-round + 1, FIX-n tasks, build:red]
```

## A. Bug lane (from idle)

### Input

The owner's words ("what is wrong"). If none, the skill asks.

### Steps

1. **Start.** Name `fix-<slug>`; `openspec new change`; the state files; `skip_specs: true`;
   the change's branch. Kind is `bug`, `perf` or `refactor`. A question only ("why is this
   slow?") → a report in `docs/explain/<slug>.md`, and it stops.
2. **Diagnose** into `notes/diagnosis.md`, no code changes. Bug: `mattpocock:diagnosing-bugs`
   (reproduce, then the root cause). Perf: measure on realistic data volume
   (`EXPLAIN (ANALYZE, BUFFERS)`, the query count per request (N+1), a profiler) and write the
   cause with numbers. Refactor: what moves and why, and which existing tests cover the code.
3. **Spec gap?** → the change moves to the medium lane (T15).
4. **Plan.** `proposal.md` with `Lane: bug`. Stage `design`: a short `design.md`. Stage
   `design:plan`: `test-plan.md` (bug: the reproducing test; perf: a guard test that fails now —
   the plan uses the index or at most N queries; refactor: `## Kind` refactor and the guard
   tests, each as `<path>::<test name>`; quality from the project defaults with autotests and
   load off; build mode iteratively) and `tasks.md` with `- [ ] 1.1 FIX-1 <title>`.
5. **Plan review, short version**: root cause, the fix, the reproducing (or guard) test, the
   tasks with `Demo:`, the checks. `Status: accepted by owner, <date>, plan review` goes in
   `test-plan.md`. A widened scope → the medium lane.
6. **Build**, as in `guide/stages/build.md`, from `build:red`: no scaffold. A bug or perf fix
   writes a failing test first (RED). A refactor has no RED: `gate-guard` runs the guard tests,
   passes only when they are green before the change and seals them; `gate-tamper` then fails
   on any change to them, and they must stay green. Then review, and security only if it is
   yes; e2e only the affected autotests, no load; then verify; then acceptance with
   `openspec archive --skip-specs`. Perf adds before/after numbers in
   `docs/release/<change>/perf.md`.

Moved here from `REFERENCE.md` (*Bugs, slow queries and debugging*):

- **Bug**: reproduce and find the root cause first (no code changes), a short plan review, a
  test that fails on the current code, the fix, review, acceptance.
- **Slow query or endpoint** (`perf`): measure first on realistic data volume —
  `EXPLAIN (ANALYZE, BUFFERS)`, the query count per request (N+1), a profiler — and write the
  cause with numbers to `notes/diagnosis.md`. Then a guard test that fails now (the plan uses
  the index, or at most N queries), then the fix (an index, a migration, a rewritten query,
  with its trade-off in `design.md`). The acceptance card shows before and after.
- **Refactor**: no behaviour change. The existing tests that cover the code are the guard;
  they pass before, stay unchanged and pass after.
- **Only a question** ("why is this slow?"): the same measuring, a report in
  `docs/explain/`, and it stops. Nothing changes until you ask for the fix.

### Files produced

`openspec/changes/fix-<slug>/{proposal,design,test-plan,tasks,review}.md`,
`notes/diagnosis.md`; `docs/build/<change>/guard.{log,json}` for a refactor; then the build,
verify and release files; `docs/explain/<slug>.md` for a question only.

### What the owner sees

An example of the short plan review (illustrative, in the `owner-gate.md` §1 shape):

```
Plan review for fix-refund-rounding: openspec/changes/fix-refund-rounding/review.md
- Root cause: refund amount rounded before the fee (src/payments/refund.py:58)
- The fix: round once, after the fee, in minor units
- The test: refund of 10.005 returns 10.00, now 10.01 (fails today)
- Tasks: 1.1 FIX-1 round after the fee — Demo: the test above passes
- Checks: review yes, security no, autotests no, load no
Comment, or approve.
```

## B. Fix round (from verify)

Fix rounds run without a stop. You are asked only when a fix would change something you
approved (a criterion, the contract, a threshold) or when 2 rounds did not fix it.

### Input

The finding IDs `V-N-k` from `docs/verify/<change>/round-N/summary.md`.

### Steps

1. At round 2, stop: the owner decides (`.claude/fix-round`, T13 at most 2 rounds).
2. **Triage** each finding with `diagnosing-bugs`:
   - a service defect → a `FIX-n` task;
   - a test defect → the test's writer;
   - the environment → `implementer`;
   - an ambiguity in the spec → T15, with the owner.
3. Write `docs/verify/<change>/round-N/fix-plan.md`. In a lane with `plan_checker = on`
   (medium, large) `plan-checker` (brief `rulings`) checks it; minor calls go to
   `notes/rulings.md`.
4. Increase `.claude/fix-round`, add the `FIX-n` tasks, set `build:red`. The gates check the
   fixes.
5. No new review. With a fintech or crypto pack, one `fix-check` by `security-auditor`. The
   release drafts are updated by the next verify.

The acceptance card says "verify found N, fixed in K rounds".

## Going back

- A spec gap in the bug lane → the medium lane (T15).
- Two fix rounds used → the owner decides.
- An ambiguity found in triage → shape (T15).

## Lanes

Section A is the bug lane itself (`lanes.ini` `[bug]`: steps `plan-review red-green gate-task
review verify acceptance branch-check`, plan-checker off, verify full, iteratively,
autotests and load off, size one fix, 1-2 tasks). Section B works the same in the small,
medium and large lanes.
