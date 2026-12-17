# Build: code by TDD, review, security, end-to-end tests (`/gh-build`)

Sources: `template/.claude/skills/gh-build/SKILL.md`, `template/.claude/gh/WORKFLOW.md` §3 and
`template/.claude/gh/workflow/build.md`, `template/.claude/gh/security-kits.md`, the agents in
`template/.claude/agents/`.

```mermaid
flowchart TD
  A[/gh-build/] --> SC[build:scaffold: domain-scaffolder, once]
  SC -.background.-> DR[autotest / loadtest / securitytest writers, brief draft]
  SC --> R[build:red: test-writer, gate-red seals tests]
  R --> G[build:green: implementer, gate-fast]
  G --> T[gate-task]
  T -- red twice --> ESC[implementer on the escalation model, ruling]
  ESC --> T
  T -- more tasks --> R
  G -- waves --> M[build:merge: gh_wave.py merge, merger for conflicts]
  M --> T
  T -- large lane, first task or wave --> ID[interim demo]
  ID --> R
  T -- all tasks done --> RV[build:review]
  RV --> REV[reviewer]
  RV --> UI[ui-reviewer, if UI]
  RV --> SEC[security: plugins, kits, security-auditor, fp-check]
  REV & UI & SEC --> GR[gate-review, gate-security]
  GR -- proven must-fix or confirmed --> FIX[R-n / S-n tasks, one round] --> R
  GR -- closed --> E2E[build:e2e: writers in parallel, smoke run]
  E2E --> V[verify, same session]
```

## Input

- `design.md`, `test-plan.md`, `plan.md` and `tasks.md`, as approved at the plan review.
- The stage: `build:scaffold` (start) or any `build:*` (resume).
- Build mode and TDD cycle from `test-plan.md` → *Quality decisions*.

## Orchestrator rules

The main session writes no product code (rule 11). It briefs agents with file paths, checks
claims against files and gates ("trust files, not reports"), and switches stages.

- Every agent ends with a status: `DONE`, `DONE_WITH_CONCERNS`, `NEEDS_CONTEXT`, `BLOCKED`.
- Small calls are rulings in `notes/rulings.md`: `R<k>: <date> <stage> — <call> — <why>`.
  A lint clash is a ruling: a rename; a per-folder exception with an ADR and a
  `suppressions.txt` line; or, for a protected interface, `domain-scaffolder` in
  `build:scaffold`.
- A document fix a ruling needs goes through the amend window:
  `gh_phase.py amend design|spec --files … --reason …`, then `gh_phase.py amend done`. After a
  design amend, `plan-checker` runs with brief `amend`.

## Steps

### 1. build:code

1. **Scaffold, once** (`domain-scaffolder`). Every interface `design.md` names, with stub
   bodies that fail. Interface files go to `.claude/protected-interfaces.txt`.
   Right after, in the background (lookahead, rule 9): `autotest-writer`, `loadtest-writer`
   and `securitytest-writer` with brief `draft`, each only if its stage is on.
2. **RED** (`test-writer`). It writes the task's tests, then runs
   `make -f .claude/gh/gh.mk gate-red TASK=<id>`, which seals them into `tests.seal.json`.
   UI visual baselines are recorded only for screens the owner approved.
3. **GREEN** (`implementer`). The least code that passes; `gate-fast` after each edit.
   - A test the implementer proves defective (contradicts the spec, plan row or contract,
     quoted): the orchestrator writes its path to `.claude/test-fix`, `test-writer` fixes it,
     `tamper_check.py seal`, `rm .claude/test-fix`, and a ruling.
   - An interface or contract change: stop and ask (T14).
4. **REFACTOR**, then **gate-task**. Findings go back to the agent. A tamper finding the change
   needs is accepted with `tamper_check.py allow --id … --reason …`. After two red runs in a
   row by the implementer's fault, `implementer` reruns once on
   `gh_models.py get escalation`, and a ruling is recorded.

Build modes:

- **iteratively**: one task at a time, red → green → gate-task.
- **at-once**: all RED, all GREEN, one gate-task.
- **waves**: the foundation task first, alone; then waves of at most `build.wave_width` tasks
  (default 4). `trace_check.py waves --write <n>` writes `.claude/wave` and gives each task of
  a parallel wave its own git worktree in `.claude/worktrees/`, branched from the change's
  branch. All test-writers run in parallel, then all implementers, each in its worktree and
  limited to its task's files (`GH_FILES`). Then `build:merge`: `gh_wave.py merge` merges the
  branches in task order; the merge configuration (`.git/info/attributes`, regeneration
  targets) does what it can, the `merger` agent the rest. A task it cannot merge reliably is
  `BLOCKED` (`gh_wave.py merge --skip <task>`) and is built again in sequence. One gate-task on
  the merged result, then `trace_check.py waves --clear` removes the worktrees.
- TDD cycle `test`: inside a task, RED → GREEN one plan row at a time; the same two agents are
  continued with `SendMessage`.

**Interim demo** (large lane): after the first task or wave. Not an approval; nothing is
recorded.

### 2. build:review

Started in one message, side by side:

- `reviewer` (two axes, Standards and Spec, plus minimal implementation) → `review-<n>.md`.
  A dependency the change adds or upgrades is read against its changelog for the version
  range and its lock-file diff; the planner gives each upgrade its own task. Defects the base
  already had go to the report's `## Pre-existing` list, never a finding.
- `ui-reviewer` (brief `build`), when a UI component changed → `ui-review-<n>.md`.
- Security, when `stages.security = yes` (step 3) → `security-<n>.md`.

Then `make -f .claude/gh/gh.mk gate-review` (`review_check.py`) and the ledger
`docs/build/<change>/review-ledger.jsonl`. One fix round: proven must-fix review findings
become `R-n` tasks, confirmed security findings `S-n` tasks, back through RED and GREEN. No
second review. With a fintech or crypto pack, `security-auditor` runs `fix-check` once on the
`S-n` diff → `security-fix-check.md`. Outcomes: `review_check.py outcome … fixed|rejected|wontfix`.

### 3. Security (inside build:review)

Candidates go to `security-candidates-<n>.md` from:

1. `/insecure-defaults:audit` on the change's paths;
2. `/static-analysis:semgrep-scan`;
3. the `sharp-edges` skill;
4. `security-auditor` (proven candidates only);
5. the approved kits and the baseline kit (steps in `gh/security-kits/run.md`; the catalogue
   `gh/security-kits.md` says what each kit is).

Each candidate is verified with the fp-check method read from `.claude/gh/vendor/`: standard,
or deep with a fintech or crypto pack. On the deep route, phases 1, 2 and 4 may run as
`general-purpose` agents briefed with `data-flow-analyzer.md`, `exploitability-verifier.md`
and `poc-builder.md`. The result is `security-<n>.md`, checked by `gate-security`. Details of
each source: `guide/borrowed.md`.

### 4. build:e2e

`autotest-writer` ∥ `loadtest-writer` ∥ `securitytest-writer` (only with the owner's
`Decision: yes`), each only if its stage is on. Then a smoke run. Then T11: straight into
verify in the same session, with no question about committing.

## Checks and gates

`gate-fast`, `gate-red`, `gate-task` (with `gate-quality`, `gate-contract`, `gate-tamper`),
`gate-review`, `gate-security`. Hooks: the path guard and the done gate. See
`guide/gates.md` and `guide/guardrails.md`. No owner gate in build.

## Files produced

| File | By |
|---|---|
| code and build files (`paths.ini` groups `code`, `build`) | `domain-scaffolder`, `implementer` |
| tests (`tests`), `tests.seal.json` | `test-writer` |
| `autotests/`, `loadtests/`, `securitytests/` | the three writers |
| `docs/build/<change>/base.txt` | path guard, when build starts |
| `docs/build/<change>/gate-*.log`, `red-<task>.log` | gates |
| `docs/build/<change>/merge-<n>.log`, `merge-<n>.md` | `gh_wave.py merge`, `merger` (waves) |
| `docs/build/<change>/review-<n>.md`, `ui-review-<n>.md`, `review-ledger.jsonl` | reviewers, `review_check.py` |
| `docs/build/<change>/security-candidates-<n>.md`, `security-<n>.md`, `security-fix-check.md`, `kit-<id>-<n>.md` | security step |
| `docs/build/<change>/technical-tests.md` | `test-writer` |
| `docs/build/<change>/done-gate.md` | done gate |
| `openspec/changes/<change>/notes/rulings.md`, `tasks.md` checkboxes | main session |

## What the owner sees

Nothing in the bug, small and medium lanes until acceptance. In the large lane, one interim
demo after the first
task or wave: what works end to end and how to try it; screenshots for UI; a playtest for a
game. The owner says "continue" or redirects (T14 or T15). An example (illustrative):

```
Interim demo for add-payments: the first slice works end to end.
- Works now: POST /payments creates a payment, GET /payments/{id} returns it
- Try it: make up && curl -s localhost:8080/payments -d @examples/pay.json
- Next: wave 2 (3 tasks in parallel)
Continue, or redirect?
```

A stop on the done gate, an escalation and a `BLOCKED` status are told to the owner.

## Going back

- T14: an interface, the DB schema or the contract → `design`; the test plan, work plan, a
  stage, a threshold or the TDD cycle → `design:plan`. The agent asks; the owner agrees.
- T15: a requirement is wrong → shape.
- Amend window for a document fix that needs no owner decision (above).

## Lanes

| Lane | Change in build |
|---|---|
| bug | no scaffold; a refactor starts with `gate-guard` (guard tests green, then sealed) instead of RED; review and security only if security is yes; e2e runs only the affected autotests, no load (`guide/stages/fix.md`) |
| small | build mode at-once; mutation 0; no security, autotests or load |
| medium | waves when tasks do not overlap (`build:merge`), else iteratively; checks as approved at the plan review |
| large | waves; interim demo; security, autotests and load proposed yes |

Every lane keeps RED → GREEN (a refactor: green guard tests), gate-task and one review pass (`gh_quality.py`, irremovable
minimum).
