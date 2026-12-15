# Fix: lane S bugfixes and verify fix rounds (`/gh-fix`, gates G2s and G3)

Sources: `template/.claude/skills/gh-fix/SKILL.md`, `template/.claude/gh/WORKFLOW.md` §4,
`template/.claude/gh/lanes.ini` → `[S]`.

`/gh-fix` has two uses:

- **A.** From `idle`: a bug, a slow query or endpoint, or a small refactor, as a lane S change.
- **B.** From `verify`: a fix round on verify findings (`/gh-fix V-N-k …`).

```mermaid
flowchart TD
  F[/gh-fix/] --> P{stage}
  P -- idle --> A1["ask what is broken; change fix-slug; branch"]
  A1 --> K{kind}
  K -- question only --> EX[report in docs/explain/, stop]
  K -- bug --> DG[diagnosing-bugs: notes/diagnosis.md]
  K -- perf --> ME[measure: EXPLAIN, N+1, profiler: notes/diagnosis.md]
  DG & ME --> GAP{spec gap?}
  GAP -- yes --> M[lane M via T15]
  GAP -- no --> PL[proposal Lane S, short design, test-plan, tasks FIX-1]
  PL --> G2s[G2s card]
  G2s --> BR[build:red → green → gate-task → review → verify → G4 --skip-specs]
  P -- verify --> RN{round < 2?}
  RN -- no --> OWN[owner decides]
  RN -- yes --> TRI[triage with diagnosing-bugs]
  TRI --> FP[fix-plan.md] --> G3[G3 card] --> FR[fix-round + 1, FIX-n tasks, build:red]
```

## A. Lane S (from idle)

### Input

The owner's words ("what is wrong"). If none, the skill asks.

### Steps

1. **Start.** Name `fix-<slug>`; `openspec new change`; the state files; `skip_specs: true`;
   the change's branch. Kind is `bug` or `perf`. A question only ("why is this slow?") →
   a report in `docs/explain/<slug>.md`, and it stops.
2. **Diagnose** into `notes/diagnosis.md`, no code changes. Bug: `mattpocock:diagnosing-bugs`
   (reproduce, then the root cause). Perf: measure on realistic data volume
   (`EXPLAIN (ANALYZE, BUFFERS)`, the query count per request (N+1), a profiler) and write the
   cause with numbers.
3. **Spec gap?** → the change moves to lane M (T15).
4. **Plan.** `proposal.md` with `Lane: S`. Stage `design`: a short `design.md`. Stage
   `design:plan`: `test-plan.md` (perf: a guard test that fails now — the plan uses the index,
   at most N queries, or a time budget; quality from the project defaults with autotests and
   load off; build mode iteratively) and `tasks.md` with `- [ ] 1.1 FIX-1 <title>`.
5. **G2s card**: root cause, fix, the reproducing test, the tasks with `Demo:`, the stages.
   `Status` goes in `test-plan.md`. A widened scope → lane M.
6. **Build**, as in `guide/stages/build.md`, from `build:red`: no scaffold; review, and
   security only if it is yes; e2e only the affected autotests, no load; then verify; then G4
   with `openspec archive --skip-specs`. Perf adds before/after numbers in
   `docs/release/<change>/perf.md`.

Moved here from `REFERENCE.md` (*Bugs, slow queries and debugging*):

- **Bug**: reproduce and find the root cause first (no code changes), a short plan at G2s, a
  test that fails on the current code, the fix, review, G4.
- **Slow query or endpoint** (`perf`): measure first on realistic data volume —
  `EXPLAIN (ANALYZE, BUFFERS)`, the query count per request (N+1), a profiler — and write the
  cause with numbers to `notes/diagnosis.md`. Then a guard test that fails now (the plan uses
  the index, at most N queries, or a time budget), then the fix (an index, a migration, a
  rewritten query, with its trade-off in `design.md`). The G4 card shows before and after.
- **Only a question** ("why is this slow?"): the same measuring, a report in
  `docs/explain/`, and it stops. Nothing changes until you ask for the fix.

### Files produced

`openspec/changes/fix-<slug>/{proposal,design,test-plan,tasks}.md`, `notes/diagnosis.md`;
then the build, verify and release files; `docs/explain/<slug>.md` for a question only.

### What the owner sees

An example G2s card (illustrative, in the `owner-gate.md` §1 shape):

```
Fix plan for fix-refund-rounding is ready for G2s.
- Root cause: refund amount rounded before the fee (src/payments/refund.py:58)
- Fix: round once, after the fee, in minor units
- Reproducing test: refund of 10.005 returns 10.00, now 10.01 (fails today)
- Tasks: 1.1 FIX-1 round after the fee — Demo: the test above passes
- Stages: review yes, security no, autotests no, load no
Approve G2s?
```

## B. Fix round (from verify)

### Input

The finding IDs `V-N-k` from `docs/verify/<change>/round-N/summary.md`.

### Steps

1. At round 2, stop: the owner decides (`.claude/fix-round`, T13 at most 2 rounds).
2. **Triage** each finding with `diagnosing-bugs`:
   - a service defect → a `FIX-n` task;
   - a test defect → the test's writer;
   - the environment → `implementer`;
   - an ambiguity in the spec → T15.
3. Write `docs/verify/<change>/round-N/fix-plan.md`.
4. `plan-checker` (brief `rulings`) runs first; then the **G3** card. `Status` in the fix plan.
5. Increase `.claude/fix-round`, add the `FIX-n` tasks, set `build:red`.
6. No new review. With a fintech or crypto pack, one `fix-check` by `security-auditor`. The release
   drafts are updated by the next verify.

An example G3 card (illustrative):

```
Fix plan for add-payments, round 1 → 2: 2 tasks, ready for G3.
- FIX-1 refund above the rest → 422 (V-1-1, service defect)
- FIX-2 autotest pay-flow waits for the redirect (V-1-2, test defect → autotest-writer)
- Rulings: 1 (notes/rulings.md)
Approve G3?
Files: docs/verify/add-payments/round-1/fix-plan.md
```

## Going back

- A spec gap in lane S → lane M (T15).
- Two fix rounds used → the owner decides.
- An ambiguity found in triage → shape (T15).

## Lanes

Section A is lane S itself (`lanes.ini` `[S]`: steps `G2s red-green gate-task review verify
G4 branch-check`, builder check off, verify full, iteratively, autotests and load off,
1–3 hours). Section B works the same in lanes Q, M and L.
