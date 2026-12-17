# Verify: is it what was accepted? (`/gh-verify`, gate G3 on findings)

Sources: `template/.claude/skills/gh-verify/SKILL.md`, `template/.claude/gh/WORKFLOW.md` §3
and §4, `template/.claude/agents/check-*.md`, `template/.claude/agents/ui-reviewer.md`.

```mermaid
flowchart TD
  A[verify: round N, record the commit] --> M{full or fast?}
  M -- fast --> TR[gate-trace into trace.log]
  M -- full --> CA[check-acceptance]
  M -- full --> CT[check-autotests]
  M -- full --> CP[check-perf]
  M -- full --> CS[check-autotests brief securitytests]
  CT --> UI[ui-reviewer brief verify, if UI]
  M -.background.-> RD[release drafts, general-purpose]
  A --> GV[gate-verify, orchestrator]
  CA & CT & CP & CS & UI & GV & TR --> SUM[summary.md]
  SUM --> PC[plan-checker brief rulings]
  PC --> R{PASS?}
  R -- yes --> REL[T12: release]
  R -- no --> CARD[FAIL card] --> FIX["/gh-fix V-N-k: G3"]
```

## Input

- The stage `verify`, reached from build (T11) or from `/gh-release` when verify never ran.
- The change's specs, `acceptance.md`, `test-plan.md` with the stages approved at G2.
- The round number N: the next free `docs/verify/<change>/round-N/` (the fix-round counter
  `.claude/fix-round` is separate: at most 2 fix rounds).

## Steps

1. Round N: the folder `docs/verify/<change>/round-N/`. Record the commit.
2. In one message, side by side:
   - `check-acceptance` → `acceptance.md` (gate-trace plus each WHEN/THEN read against its
     test, and each mandatory `AC-n.k` check against the tests the plan names).
   - `check-autotests` → `autotests.md` (Docker, clean state).
   - `check-perf` → `perf.md` (load, or the profile's budgets).
   - `check-autotests` with brief `securitytests` → `securitytests.md`, only when security
     tests are on.
   - `ui-reviewer` with brief `verify` → `ui-review.md`, on the E2E evidence, after
     check-autotests when autotests are on.
   - A stage turned off gets a file that says "skipped by owner, G2".
3. Meanwhile, in the background, a `general-purpose` agent writes the release drafts:
   `docs/release/<change>/drafts/{README.md or README.diff.md, CHANGELOG.md, pr.md,
   living-docs.md}`. Not in lane S and not in fast verify.
4. The orchestrator runs `make -f .claude/gh/gh.mk gate-verify` → `quality.log`.
5. `summary.md`: findings `V-N-k` with evidence; `evidence_index.py` builds
   `evidence/index.md` for UI evidence.
6. `plan-checker` with brief `rulings` runs before the card. Its "ask" lines become decisions.
7. PASS → T12: the stage becomes `release`, a one-line card, next command `/gh-release`.
   FAIL → the card, then `/gh-fix V-N-…`.

**Fast verify** (lane Q, or the owner's choice in `/gh-release`): only `gate-trace` into
`trace.log`.

## Checks and gates

- `gate-verify` (gate-tamper, gate-task with the full domain mutation, every task `[x]`, then
  every planned test ran and passed in the JUnit report; "not checked" when the owner
  accepted no report at G2).
- `gate-trace` (inside check-acceptance, or alone in fast verify).
- `gate-autotests`, `gate-loadtests`, `gate-securitytests` (run by the check agents, each in
  its own compose project).
- Gate **G3** only on findings (`guide/stages/fix.md`, section B).

See `guide/gates.md`.

## Files produced

| File | By |
|---|---|
| `docs/verify/<change>/round-N/acceptance.md` | `check-acceptance` |
| `docs/verify/<change>/round-N/autotests.md`, `securitytests.md` | `check-autotests` |
| `docs/verify/<change>/round-N/perf.md` | `check-perf` |
| `docs/verify/<change>/round-N/ui-review.md` | `ui-reviewer` |
| `docs/verify/<change>/round-N/quality.log`, `trace.log` | gates |
| `docs/verify/<change>/round-N/summary.md`, `evidence/index.md` | main session, `evidence_index.py` |
| `docs/release/<change>/drafts/*` | `general-purpose` agent |

## What the owner sees

On PASS, nothing to approve: a one-line card says the release drafts are ready, and the
next command is `/gh-release`. On FAIL, a card with the
findings, the rulings, at most 3 key screenshots, and the next command. An example
(illustrative, in the `owner-gate.md` §1 shape):

```
Verify round 1 for add-payments: FAIL, 2 findings.
- V-1-1 AC-3.2: a refund above the rest returns 500, not 422 (acceptance.md)
- V-1-2 autotest pay-flow: timeout on step 3 (autotests.md, evidence/index.md)
- Passed: trace, perf, gate-verify (quality.log)
- Rulings: 1 to confirm
Next: /gh-fix V-1-1 V-1-2 (fix plan, then G3)
Files: docs/verify/add-payments/round-1/summary.md
```

## Going back

- Findings → `/gh-fix` → G3 → build (T13), at most 2 rounds; then the owner decides.
- A wrong or ambiguous requirement → shape (T15).

## Lanes

| Lane | Change in verify |
|---|---|
| S | `verify = full`, but lane S starts with autotests and load off, so check-acceptance and gate-verify run and the other files say "skipped by owner, G2"; no release drafts |
| Q | `verify = trace`: fast verify only (`gate-trace`); no release drafts |
| M | full, with the stages approved at G2 |
| L | full; security, autotests and load proposed yes |
