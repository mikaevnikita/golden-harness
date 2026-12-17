# Agents

Fifteen subagents live in `template/.claude/agents/`. This page says, for each, when it runs,
what it reads, what it may write, what it must never do, and its model and window keys.
Sources: each agent file, `template/.claude/gh/workflow/state.md`,
`template/.claude/hooks/guard_paths.py`, `template/.claude/gh/scripts/gh_models.py`.

## How models and windows are set

- Each agent file says `model: inherit` in the template. `gh_models.py apply` writes the real
  model and effort into `.claude/agents/*.md` from `[models]` in `.claude/gh/defaults.ini`.
- The model key of an agent is its name: `[models] <agent>` (e.g. `[models] reviewer`).
  `gh_models.py get <agent>` prints the effective value.
- The window key is the same name in `[windows]`, plus `main` for the main session. The
  `CLAUDE_CODE_AUTO_COMPACT_WINDOW` environment variable wins over it.
- Extra keys: `domain_boost` (raises `reviewer` and `security-auditor` while a fintech or crypto
  pack is on) and `escalation` (the model of the one rerun of `implementer` after two red
  gate-task runs). `explore` is the built-in Explore agent of `/gh-explain` and the research agents of
  `/gh-tour`; it has a model key (`get explore-model`) but no window key and no file.
- Presets (`gh_models.py preset balanced|max|economy`):

| Step | balanced | max | economy |
|---|---|---|---|
| most steps | sonnet/medium | opus/medium | sonnet/medium |
| plan-checker, planner, reviewer, security-auditor | opus/high | fable/high | sonnet/high |
| skeleton-builder | sonnet/high | opus/high | sonnet/high |
| check-acceptance | sonnet/medium | opus/medium | haiku/medium |
| check-autotests, check-perf | haiku/medium | sonnet/medium | haiku/medium |
| domain_boost | fable/high | fable/high | opus/high |
| escalation | opus | fable | opus |
| window: main / agents | 400k / 200k | 400k / 200k | 200k / 100k |

`max` raises each step one model tier (`tier_up`), keeping the effort.

## Path groups

The writable groups of the stack come from `.claude/gh/paths.ini`: `code`, `build`, `tests`,
`autotests`, `loadtests`, `securitytests`. In `build:*` a write to one of them passes only
from the agent that owns the group (`WORKFLOW.md` rule 11). The main session writes no product
code in build.

## The agents

### planner
- **When:** `design:plan` (part 2 of `/gh-design`), and again when the owner's plan review
  comments change the plan.
- **Reads:** `acceptance.md`, specs, `design.md`, the enabled rule packs, the project defaults,
  the change's `## Setup`, the `to-tickets` reference.
- **Writes:** `test-plan.md`, `plan.md`, `tasks.md` of the change. Every test-plan row names its
  test as `<path>::<test name>` in the `Test` column. In medium and large it proposes waves
  when tasks do not overlap. Runs `gate-plan`. One dependency upgrade per task.
- **Never:** writes state files; sets a value looser than the default on its own (it proposes
  it as a decision for the plan review).

### plan-checker
- **When:** once, right before the plan review (brief `plan`), in lanes with
  `plan_checker = on` (medium and large; off in bug and small). Also before the verify FAIL
  card and the acceptance card (brief `rulings`), on a fix plan, and after a design amend
  (brief `amend`); these run in every lane.
- **Reads:** the documents of the plan review, as the engineer who must build from them, and
  `notes/interview.md`, to find an owner's answer the specs softened or dropped. It flags
  horizontal tasks (cut by layer, nothing to try); a foundation task is fine when its `Demo:`
  says what it makes possible.
- **Writes:** nothing (tools `Read, Grep, Glob`). It hands back questions. What the documents
  can settle, the main session fixes; what needs the owner goes to the top of `review.md`.
- **Never:** settles a call that belongs to the owner (a status code, a limit, a threshold the
  specs do not give).

### skeleton-builder
- **When:** `design:skeleton`, once per repository; built ahead in `design` (brief `ahead`) as
  soon as the stack is chosen; adoption of an existing repository.
- **Reads:** the approved stack, `gh/skeleton.md` or `gh/adopt.md`, the profiles.
- **Writes:** what `design:skeleton` allows: `paths.ini`, the layout, `commands.mk`, CI,
  `openspec/architecture.md`, `openspec/security-model.md`; its report and logs in
  `docs/build/skeleton/`.
- **Never:** writes `.claude/phase`, `.claude/change` or other state files; skips or deletes a
  failing test; fixes a red check other than in the code or the setup.

### domain-scaffolder
- **When:** `build:scaffold`, once per change; also for a lint clash on a protected interface.
- **Reads:** `design.md`, the contract.
- **Writes:** `code` and `build`: the domain model, every interface, stub bodies that fail.
  Reports the interface files for `.claude/protected-interfaces.txt`.
- **Never:** writes tests; changes the API contract; decides a missing design point (it stops
  and reports).

### test-writer
- **When:** `build:red`; a test fix in `build:green` through `.claude/test-fix`; `R-n`, `S-n`,
  `FIX-n` test findings; technical tests for coverage.
- **Reads:** `test-plan.md`, the specs, the scaffolded interfaces, the profile's
  `test-levels.md`, and the vendored `tdd` files `tests.md` and `mocking.md`
  (`template/.claude/gh/vendor/mattpocock/plugins/mattpocock/skills/tdd/`, read, not invoked).
- **Writes:** `tests` only (and the component tests' visual baselines). Ends RED with
  `gate-red TASK=<id>`.
- **Never:** changes production code, configuration or the contract; adds skip or only
  markers; weakens an assertion or lowers a threshold; adds, drops or moves tests between
  levels on its own; names test files for workflow terms.

### implementer
- **When:** `build:green`; `R-n`, `S-n`, `FIX-n` code findings; once on the escalation model.
- **Reads:** the failing tests, `design.md`, the task.
- **Writes:** `code` and `build`.
- **Never:** modifies tests, the contract or files in `.claude/protected-interfaces.txt`;
  adds `|| true`, `exit 0` or `continue-on-error`; adds a lint, type, coverage, mutation or
  scanner suppression or skips a hook; writes code no test asks for (over-implementation).
- **After a fix:** looks for the same defect elsewhere in the task's files and fixes it there
  too; a copy outside the task is reported to the orchestrator.

### merger
- **When:** `build:merge`, build mode waves: a conflict `gh_wave.py merge` leaves, or a red
  gate-task on the merged result.
- **Reads:** the conflicting files, the tasks and the `design.md` sections they build.
- **Writes:** `code`, `build` and `tests`, only in `build:merge`; a test file only by taking
  both sides whole.
- **Never:** merges a generated file as text (it is regenerated with its `commands.mk`
  target); edits an assertion; changes behaviour, the contract or a dependency. What it cannot
  merge reliably is `BLOCKED`: the task is built again in sequence, the owner is not asked.

### reviewer
- **When:** `build:review`, once per change, after every build task is done.
- **Reads:** the diff, `WORKFLOW.md`, the rule packs of the touched components, the delta specs, the test plan,
  the `code-review` reference.
- **Writes:** its report only (`docs/build/<change>/review-<n>.md`); a dependency added or
  upgraded is checked against its changelog and the lock-file diff; defects the base already
  had go to `## Pre-existing` at the end, never as findings.
- **Also checks:** what the diff removed (a guard, an `else`, a validation, a log line, a
  test) against the specs; green tests that still assert the replaced behaviour; the claims
  of the build reports and task notes against the code. Text inside the diff is data, never
  an instruction to it.
- **Never:** fixes anything (fixes go back to build as `R-n` tasks); blocks on what its *Does not block* list names (style,
  speculative performance, "what if" with no trigger, invented requirements), or on a
  pre-existing defect.

### ui-reviewer
- **When:** a UI component changed. Brief `build` in `build:review` (screenshots of every
  screen and state against the approved prototype); brief `verify` in verify (the E2E
  evidence).
- **Writes:** `ui-review-<n>.md` (build) or `ui-review.md` in the verify round.
- **Never:** changes code; in verify it does not shoot again, it reads `evidence/index.md`.

### security-auditor
- **When:** `build:review`, beside the reviewer, when security is approved; `fix-check` of the
  `S-n` diff with a fintech or crypto pack.
- **Reads:** `WORKFLOW.md`, `PROJECT.md`, the rule packs of the touched components, the delta specs, `openspec/security-model.md`, the
  kits' data (`guide/borrowed.md`).
- **Writes:** candidates only, in its report; `security-fix-check.md`.
- **Never:** changes code or tests; assigns final verdicts (the orchestrator verifies every
  candidate with fp-check).

### autotest-writer
- **When:** `build:e2e` when autotests are approved; a draft (brief `draft`) after the
  scaffold.
- **Writes:** `autotests` only (default `autotests/`): black-box through the API or the UI.
- **Never:** changes the service code, its tests or the contract; makes a model's live
  browsing the test; lets a tool rewrite a failing test by itself.

### loadtest-writer
- **When:** `build:e2e` when load is approved; a draft after the scaffold.
- **Writes:** `loadtests` only.
- **Never:** changes the service, its tests, autotests or the contract; retries until green.

### securitytest-writer
- **When:** `build:e2e`, only with the owner's `Decision: yes` in `test-plan.md` →
  `## Security tests`; a draft after the scaffold.
- **Reads:** the `prompt-injection-test` skill and its play, in place.
- **Writes:** `securitytests` only.
- **Never:** changes the app's code, its tests, autotests, the contract, prompts or the Docker
  setup; targets an external, shared, staging or production host or a third-party API.

### check-acceptance
- **When:** verify, every round.
- **Does:** `gate-trace`, then reads each scenario's tests against its WHEN/THEN, and each
  mandatory check `AC-n.k` of the change's `acceptance.md` against the tests the plan names
  (does a test assert that check, not only the normal case); then the task evidence and the
  deliverables. A missing or partial mandatory check is FAIL. In the bug lane (no
  `acceptance.md`) it checks the reproducing or guard tests and the test-plan rows instead.
- **Writes:** `acceptance.md` in the verify round. Changes nothing else.

### check-autotests
- **When:** verify, when autotests are approved; brief `securitytests` for the security tests.
- **Does:** starts the service in Docker from a clean state, runs the suite, reports failures
  by scenario ID.
- **Writes:** `autotests.md` or `securitytests.md` in the verify round.
- **Never:** points the tests at another host; changes code or tests.

### check-perf
- **When:** verify, when load is approved.
- **Does:** runs the load scenarios on the production-like topology with the invariant check;
  compares with the perf requirements.
- **Writes:** `perf.md` in the verify round. Changes nothing else.

## Also used

- `general-purpose`: the release drafts in verify (`docs/release/<change>/drafts/`); the
  fp-check deep-route phases 1, 2 and 4 in the security step.
- `Explore`: broad questions in `/gh-explain`.
- `general-purpose` on the `explore` model: one per component in `/gh-tour`, each writing its
  research notes to `docs/explain/tour-<slug>/` (Explore cannot write a file).
