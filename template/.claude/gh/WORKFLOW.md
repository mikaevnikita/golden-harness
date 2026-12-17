# WORKFLOW.md — engineering workflow and rules

Generic rules for software built with Claude Code agents, in any language and of any kind:
backend services, workers, web, mobile and desktop apps, games, smart contracts. The project is
made of **components** (`.claude/gh/PROJECT.md` → *Components*: name, path, profile, rule packs). Each
component has a **profile** (`.claude/gh/profiles/<profile>.md`) that holds everything
kind-specific: architecture layers, stack slices, shape and design additions, test levels, what
the quality keys mean, observability, security, "Try it", release. **Always read the profile of
every component the change touches** before shape, design, build, verify or release work.
Everything specific to this project (the task, components, approved stack, commands, enabled
rule packs) lives in `.claude/gh/PROJECT.md`; the owner's settings (languages, channel, models and context windows per step) and the project's **quality defaults**
(tests, thresholds, stages, TDD cycle — decided at the plan review of the first change) in
`.claude/gh/defaults.ini`, written only through `.claude/gh/scripts/gh_quality.py` (models:
`.claude/gh/scripts/gh_models.py`, which also writes them into `.claude/agents/*.md` and the
main session's window into `.claude/settings.local.json`; the main session's model is the
owner's own; everything of the workflow stays on this machine, listed in
`.git/info/exclude`) and printed at session start; the writable paths of the stack in `.claude/gh/paths.ini`:

@PROJECT.md

Rules in enabled rule packs are as binding as the rules below. Packs live in `.claude/gh/rules/`
(`.claude/gh/rules/README.md`: layout, format, how to enable them): `common/`, one folder per profile,
`domain/` (fintech, crypto) and `llm-app/` (ranks with domain). **Precedence: domain pack >
profile pack > common pack**; a conflict between two packs the project actually meets is
recorded in an ADR stating both rules and the one we follow. Every pack lists required tests with stable IDs (`RT:<pack-path>/<slug>`);
`make -f .claude/gh/gh.mk gate-plan` requires each enabled one in the change's test plan, naming
the test that proves it (or `n/a` with a reason). The ID lives only in the plan, never in test code.

The person who owns the repository is the **owner**. Languages are asked by
`/gh-setup` right after the install (`[owner]` in `defaults.ini`): **Chat** for every message and card to the owner; **Documents** for what the
owner reads at the stops (proposal, specs, design, test plan, tasks, ADRs, glossary, living docs,
reports — subagents write their reports in it too); **Commits** for commit messages, the PR
title and description and CHANGELOG (the Conventional Commits type and scope stay English);
**Code** (always English) for code, identifiers, test names, comments and the contract.
README keeps the language it is written in (a new one: the commits language).
Not set yet → the language the owner writes in, documents and commits in English.

Where things live — every project document is in `openspec/`: living specs `openspec/specs/`,
changes `openspec/changes/<change>/` (working documents: proposal, acceptance criteria,
design, test plan, work plan, tasks, notes — they stay on this computer, listed in `.git/info/exclude`, and never go to a PR), domain terms
`openspec/glossary.md` (only when the domain has terms that needed settling; format
`.claude/gh/vendor/mattpocock/plugins/mattpocock/skills/domain-modeling/GLOSSARY-FORMAT.md`), layers and layout
`openspec/architecture.md`, the threat model `openspec/security-model.md`, decisions
`openspec/adr/NNNN-title.md` (format `.claude/gh/vendor/mattpocock/plugins/mattpocock/skills/domain-modeling/ADR-FORMAT.md`,
plus our `Status`, `Covers` and `Stale when` lines for new ADRs: `.claude/gh/adr-format.md`).
Colleagues get only the lasting documents: living specs, ADRs, architecture, security model,
glossary. **No trace of the workflow in the product's files** (code, tests, build files,
configs, CI, lasting documents): no `.claude` path, `GH_*` variable, `RT:` ID, gate name,
"owner", "rule pack" or `suppressions.txt`; ADRs say "we" and the reason, for the team; the
workflow's thresholds, switches and exclusions live only in `.claude/gh/commands.mk`
(`make -f .claude/gh/gh.mk gate-traces` lists any trace). Release merges what lasts from a change's `design.md` into them. Outside it: the contracts in `api/` (read by tools) and reports
in `docs/build/<change>/`, `docs/verify/<change>/round-N/`, `docs/release/<change>/` (never in
the PR).

---

## 1. Non-negotiable rules

<!-- Rules 1-4 adapted from the Karpathy guidelines (MIT), .claude/gh/vendor/karpathy/ -->
1. **Think before coding.** State your assumptions; do not guess silently. Ask the owner when
   the possible readings would build something different (behaviour, data, an error, a limit,
   who may do what), or when the answer touches the contract, the plan, a threshold or the
   stack: name the readings and ask. A smaller ambiguity, one a sensible builder settles
   without changing what gets built, is a ruling: decide it and record it in
   `notes/rulings.md` (*Rulings* below). When a simpler approach exists, say so before doing
   the complex one.
2. **Simplicity first.** The least code that solves the problem; nothing speculative. No clever
   or rarely used mechanisms: no monkey patching, metaclass magic, obscure library functions,
   exotic database features or undocumented behaviour. Prefer the boring way a reviewer
   recognises at a glance.
3. **Surgical changes.** Touch only what the current task needs. No drive-by refactors,
   reformatting or "improvements" of nearby code; clean up only what your own change made
   unused. Every changed line traces back to the task.
4. **Goal-driven execution.** Turn every task into a verifiable goal (a failing test, a gate)
   and loop until it is met, with evidence. "Done" means the gate is green, not "looks right".
5. **Every new technology or library needs the owner's approval first** — runtime dependencies,
   dev tooling, Docker images, Claude skills and plugins. Ask, explain why, wait for "yes",
   then record it in *Approved stack* in `.claude/gh/PROJECT.md`. The standard library is fine.
6. **Use library mechanisms for concurrency, parallelism and async** (driver/ORM transactions and
   pools, framework request handling, the standard library's executors, async runtime or
   goroutines with its synchronisation types in tests). Never hand-roll thread pools, lock
   schemes or sleep-based retry loops.
7. **Contract first.** Every boundary between components, or to the outside, has a contract
   file written and approved in design before the code on either side: `api/openapi.yaml` for
   HTTP APIs (shared by every component that calls it, with a client generated on the calling
   side), a message schema for queues (`api/asyncapi.yaml`, JSON Schema, `.proto`), the ABI/IDL
   for contracts (the profile names it). Every contract file lives under `api/`: the guard keeps
   the folder closed outside design and `gate-contract` lints it. Code and tests conform to it;
   it changes only in design with the owner.
8. **Pinned toolchain.** Code and tests build and run on the language, runtime, SDK or engine
   versions pinned in `.claude/gh/PROJECT.md` (in Docker where the profile allows it), not on whatever the
   host has.
9. **Owner cards.** Every message to the owner follows the output style `owner-brief`: the
   conclusion first, at most 5 one-line bullets, decisions with a recommendation,
   links to files, about 15 lines. **Every question to the owner goes through `AskUserQuestion`**
   (at most 4 per call, only questions whose premises are decided, recommendation first;
   `.claude/gh/owner-gate.md` section 0), not as a numbered list in the message: the tool gives
   the owner options to pick and records the answer, typed replies like `ok, 2: B` get lost.
   Details, logs and subagent reports go to files.
   Before a blocking question, start in the background the work that does not depend on the
   answer, and say on the card what runs meanwhile. Ask nothing new until the open question
   is answered: what you find meanwhile goes on the next card. The fixed cases: **the
   interview runs** → a draft of design part 1 and of the test plan from what is already
   decided, into `<change>/notes/drafts/` (the guard keeps `design.md` closed in shape; the
   drafts move in when shape ends); **the stack chosen** → `skeleton-builder` builds the skeleton while the rest of
   design and the plan draft are written; **build** → the autotest and load drafts after the
   scaffold; **verify** → the
   release drafts (README, CHANGELOG, `pr.md`, the living-doc merges) in
   `docs/release/<change>/drafts/` beside the checks. An answer that changes what a draft
   rests on discards it, and the next card says so.
10. **Context hygiene.** Read large files in parts (search first, then the lines you need): the
   context is shared by the whole stage. Gate and test output goes to a log file
   (`make -f .claude/gh/gh.mk gate-task > docs/build/<change>/gate-task-<task>.log 2>&1`); a log
   over about 50 lines is read by its tail and the failing lines, a shorter one whole.
   A subagent hands back at most about 15 lines (status or verdict, counts, file paths); its
   full report is a file. The shape interview keeps its running record in
   `<change>/notes/interview.md` (question, answer, decision per round, written after each
   round; every decision names where it landed — `AC-n`, a scenario ID or `Not needed:
   <reason>` — checked by `trace_check.py interview` when shape ends), so a session resumes from files
   after a compaction.
11. **The orchestrator writes no product code.** In `build:*` stages, code, tests and the files
   the guard protects are written by the subagent of the step (`implementer`, `test-writer`,
   `domain-scaffolder`, …), even a one-line fix: the orchestrator briefs, checks the claim
   against files and gates, and switches stages. The path guard holds it: in `build:*` a write
   to a `code`, `build`, `tests`, `autotests`, `loadtests` or `securitytests` path passes only from the subagent
   that owns the group (`agent_type` of the hook input; the main session has none).
   The long documents of design are written by subagents too, so the main session keeps its
   context for the gates: `design:skeleton` and adoption by `skeleton-builder`, `test-plan.md`,
   `plan.md` and `tasks.md` in `design:plan` by `planner`. The main session briefs them with
   file paths, not content, and reads back their summaries; it may still write these files
   itself when the subagent cannot run. The guard refuses any other subagent there.

## 2. Architecture — clean architecture

Dependencies point inwards only: the outer layers (UI, HTTP handlers, entry points, engine
scripts) depend on the use cases, the use cases on the **domain**; adapters to the outside
world (database, network, OS, engine, chain) implement ports declared inside. The domain holds
the business rules as plain code and imports only the standard library. **The layer table of
each component is in its profile** (`.claude/gh/profiles/<profile>.md` → *Architecture*; e.g.
`backend`: domain / application / infrastructure / interface; `web`: domain / state / ui /
platform). In a repository with several components, components depend on each other only
through their contracts (rule 7), never by importing each other's inner layers.

The package layout is fixed when the skeleton is built (`openspec/architecture.md`) and checked
by the approved architecture tool. Significant decisions (hard to reverse, surprising without
context, a real trade-off) are ADRs in `openspec/adr/`, written in design.

### Code rules
- **KISS / YAGNI inside the layers.** No factories, strategies, builders or generic hierarchies
  unless design asked for them. Three clear duplicated lines beat a confusing helper.
- **DRY is about knowledge, not form.** One business rule (a limit, a formula, a validation, a
  mapping) has one home; the same rule in two places is a finding, similar-looking lines are not.
- **Deep modules, few seams.** A small interface over real behaviour beats many shallow pieces
  (vocabulary: the `codebase-design` skill).
- **SOLID and GRASP map onto the rules above.** Dependency inversion, low coupling and protected
  variations = the layers and ports declared inside, implemented by adapters (checked by `arch`);
  single responsibility = the reviewer's *Structure* check; open/closed only where design names
  the variation point, never speculatively.
- **Immutability.** Value objects and DTOs are immutable with the language's own means (frozen
  dataclasses, records, readonly types, unexported fields with no setters); no shared mutable
  defaults.
- **Null-safety.** Full static types; an optional value is explicit in the type and handled; a
  missing or `null` input is a validation error, never a 500.
- **Doc comments** (docstrings, GoDoc, JSDoc/KDoc) on modules, types and public functions:
  behaviour, limits, edge cases.
- No catch-all error handling that swallows errors; fail closed.
- Use the words from `openspec/glossary.md` in code, tests and documents.

## 3. Quality bar

| Layer / level | Tested by | Threshold |
|---|---|---|
| domain | unit tests, no mocks | `tests.coverage_domain` line + branch (built-in 100 %); `tests.mutation` (built-in 60 %, 0 = off) |
| use cases (application, state, presentation) | unit tests with fake ports | `tests.coverage_other` (built-in 0 = off); unit tests of every module when `tests.scope = all` |
| adapters, contract, UI, system, performance | the levels of the component's profile → *Test levels* (backend: integration on the real database, contract tests, black-box autotests, load; UI profiles: component tests, visual regression, E2E through the UI, a11y, performance budgets; game: simulation tests, smoke builds; smart-contract: fuzz, invariant, fork, gas) | per test plan; the stages as decided at the plan review |

The nine quality keys are the same for every profile; **the profile says what each one means
for its kind** (*Quality keys meaning*: e.g. `stages.autotests` = black-box E2E through the UI
for UI profiles; `stages.load` = performance budgets — bundle size, startup, frame time, gas —
for UI, game and smart-contract profiles). A change touching several components decides the
keys once; the plan names per component what they mean.

These values are decided at the **plan review** of each change, before any code, and written in its
`test-plan.md` → `## Quality decisions` (all nine keys; `.claude/gh/commands.mk` gets them as
`GH_*` variables and passes them to the tools as options; the product's files never name them).
The first change's values become the project defaults; later changes start from them. A value
looser than the project default is the owner's call and is named as such in the plan review
(`make -f .claude/gh/gh.mk gate-quality` prints it as a note).

**UI E2E is on by default.** A change that touches a UI component (profile `web`, `mobile` or
`desktop`; the names in its `proposal.md` → `## Components`, else every component) starts with
`stages.autotests = yes`, whatever the project default: `autotest-writer` writes E2E tests
through the UI (Playwright for web, the profile's driver for mobile and desktop), each tied to
a scenario ID, with a screenshot per step and the runtime-health checks. The `bug` and
`small` lanes start with it off, `large` with it on. The owner turns it off for one change in
the setup at the start of `/gh-shape` or at the plan review (named there as a note) or for the project with `gh_quality.py set project.ui_autotests off`. Not part of it: a
model browsing the app as the test, or a tool that rewrites failing tests by itself.

- **Adopted repositories** (existing code, `[project] kind = adopted`, `.claude/gh/adopt.md`):
  every threshold applies to the code a change writes or touches, measured against `GH_BASE`
  (diff coverage, incremental mutation, lint and types on changed files); old code is not
  made to meet the bar, and new modules follow the target layout in `openspec/architecture.md`.
- Mutation testing runs **only on the domain**: incremental on changed domain files in
  `gate-task`, the full domain in verify. Coverage is measured per layer.
- Lint, type check and architecture checks with the approved tools are clean.
- **Acceptance criteria and checks** (`acceptance.md`, written in shape, approved at the plan
  review): criteria
  `AC-n` in plain words, grouped by what the user does, one line and an example each. Under
  each criterion its checks `AC-n.k` (the normal case, the edge cases, the errors); the
  **mandatory** ones are marked (proposed in shape, the owner changes them at the plan review), and one line says how many technical checks the builder adds
  for coverage without the owner's decision. Every spec scenario names its criteria
  (`Criterion: AC-n`) and every criterion has a scenario (`trace_check.py criteria`).
  `## Out of scope` says what the change deliberately does not do, one line each, or `- none`
  (required, the same check). There is no limit on the number of criteria; many criteria
  usually mean the change should be split, which the agent proposes to the owner.
- **The test plan is the contract for tests.** It is built from `acceptance.md`: one row per
  test, naming the check it proves (`AC-n.k`, or `tech` for a technical check) and its
  scenario, and the test that proves it (`<path>::<test name>`); every mandatory check has a
  row (`gate-plan`), every row's test exists (`gate-trace`) and ran and passed
  (`gate-verify`). `test-writer` writes exactly the
  approved `test-plan.md`, testing each scenario at the lowest level that proves it, only at
  agreed seams, never coupled to the implementation (the `tdd` skill). Changing the plan goes
  back to design (T14).
- **Fewer checks than the coverage threshold needs.** The threshold is never lowered for it.
  Code that no check (mandatory or technical) and no design line requires is cut in review
  (minimal implementation). What still lacks coverage gets **technical tests** from
  `test-writer` (domain lines, branches, surviving mutants): marked in its report and listed
  in `docs/build/<change>/technical-tests.md`, shown on the acceptance card as a separate list, apart
  from the tests of the owner's checks.
- **Every new test fails first** (RED): for a defect it reproduces the bug on the unfixed code.
  A test that passes before the code exists tests nothing new. With the TDD cycle `test` (decided
  at the plan review) RED → GREEN runs one test at a time; with `task` (default)
  once per task.
- **Visual baselines are the one exception.** A screenshot or snapshot baseline is recorded
  output, not an assertion written first: it is recorded only after the owner approved the
  screen (the prototype of the plan review, or an interim demo), by the test's writer through `make`, and from then
  on guards against regressions. Updating a baseline is a test change (its writer, with the
  reason); the implementer never re-records one to make a test pass.
- Every test of a scenario carries its ID `<capability>/<requirement-slug>/<scenario-slug>`
  (marker or docstring, as fixed with the skeleton) at every level, including component and
  E2E tests of UI components, so `make -f .claude/gh/gh.mk gate-trace` can map scenarios to tests.
- Mandatory test groups: input parsing/validation edge cases; examples from the specs with
  exact expected results; contract conformance; plus the required tests (`RT:`) of the enabled
  rule packs, mapped to their tests in `test-plan.md` (`RT:<id> → <path>::<test name>`); a test
  never carries an `RT:` ID.
- Test names read as sentences (`test_rejects_order_when_quantity_is_zero`,
  `TestRejectsOrderWhenQuantityIsZero`, `"rejects an order when the quantity is zero"`); test
  files are named for the behaviour too (`test_request_id.py`), never for workflow terms
  (`test_required_tests.py`).

### Testing rules
- **Test immutability.** Never edit, delete, skip or weaken a test to get a pass. A wrong test
  is reported and changed only by its writer (`test-writer`, `autotest-writer`,
  `loadtest-writer`, `securitytest-writer`). **Test fix in GREEN:** when `implementer` proves a test defective (it
  contradicts the spec, the plan row or the contract — quoted, not "hard to pass"), the
  orchestrator checks the proof, writes the test's path to `.claude/test-fix` through the shell,
  and runs `test-writer` on that test without leaving `build:green`. The guard lets only
  test-writer change only that file, with the same number of tests; then the orchestrator
  reseals that test (`tamper_check.py seal`), removes `.claude/test-fix` and adds a ruling
  (`test <id>: <defect>, <proof>`). Weakening an assertion is never a defect fix: that is a
  question for the owner.
- **Sealed tests, checked diff.** RED ends with `gate-red` (the run failed, with failing tests
  named in the log), which seals the tests; `gate-tamper` in gate-task and gate-verify (the
  table below lists what it checks) fails when a sealed test changed outside RED or the test
  fix, and on any way of hiding a failure in the change's diff. A finding the change really needs (a test the plan drops after
  T14) is accepted by the orchestrator as a ruling (`tamper_check.py allow --id <id>
  --reason …`); build subagents write no rulings.
- **No skipped tests, no suppressions.** Skip / xfail / only markers, and lint, type,
  coverage, mutation and security-scanner suppressions (`noqa`, `type: ignore`,
  `eslint-disable`, `biome-ignore`, `nolint`, `pragma: no cover`, `nosemgrep`,
  `gitleaks:allow`, `Stryker disable`, `pragma: no mutate`, …) are refused by the path guard;
  a needed suppression is an ADR and a line in `.claude/gh/suppressions.txt`. Bypassing git
  hooks (`--no-verify`) is refused too.
- **No tautological tests**: a test that only checks a mock was called, re-states the
  implementation, or passes with the code deleted proves nothing.
- **Mock only boundaries** (clock, network, ports in unit tests). Database behaviour
  (constraints, transactions, locks) is tested against the real database.
- **Every concurrent test has a timeout.**
- **UI evidence per step.** A UI end-to-end test of a scenario takes a screenshot after each
  WHEN and THEN step and writes `<evidence dir>/<scenario-id>/` (numbered screenshots and
  `evidence.json`: steps, console and network errors, axe, verdict); it fails on a console
  error, an uncaught exception or a failed request it does not list as expected, with the
  reason (`.claude/gh/rules/web/runtime-health.md`). In verify the evidence lands in the
  round folder, `.claude/gh/scripts/evidence_index.py` builds `evidence/index.md`, and the
  acceptance card links it with at most 3 key screenshots. Evidence stays local like every report.
- **Evidence in files.** Every claim is paired with its proof: "red" / "green" / "coverage X %"
  / "mutation Y %" each has the exact command and output saved to a log; chat gets one line such as
  `make -f .claude/gh/gh.mk gate-task: PASS (log: docs/build/<change>/gate-task.log)`. TDD steps are labelled
  `[RED]`, `[GREEN]`, `[REFACTOR]`.

### Machine gates (`make` targets from `.claude/gh/gh.mk`, commands in `.claude/gh/PROJECT.md`)

| Gate | When | Contents |
|---|---|---|
| `gate-fast` | after every edit | unit tests of the affected code (in a wave: of the agent's task files, `GH_FILES`) |
| `gate-red` | end of RED, by `test-writer` (`TASK=<id>`) | the tests run into `docs/build/<change>/red-<task>.log`; passes only when the run failed with failing tests named in the log (not a crash or a compile error; output it cannot read passes with a note), then seals the tests (`tests.seal.json`) |
| `gate-guard` | start of a refactor (`/gh-fix`, kind refactor) or a chore (`/gh-chore`); no RED; in `build:red` | the checks in `GUARD_CHECKS` (a chore: `build lint`), then the guard tests the plan names (`GH_FILES`; `GUARD_TESTS=no` when no test covers a docs-only chore) run into `docs/build/<change>/guard.log`; passes only when all pass before the change (`tamper_check.py guard`, record `guard.json`), then seals the tests as RED would, so `gate-tamper` fails on any later change to them |
| `gate-tamper` | inside gate-task, gate-verify and gate-verify-fast | the change's diff against its base (`docs/build/<change>/base.txt`, recorded when build starts): no skipped, deleted or weakened test, no removed assertion, no `\|\| true` / `exit 0` / `continue-on-error` in build or CI files, no lowered threshold, no new lint or type ignore, no sealed test changed outside RED or the test fix (waves: a test file merged from several tasks keeps every side whole and the sum of their test counts); a finding the change needs is a ruling (`tamper_check.py allow`) |
| `gate-quality` | inside gate-task; any time | `defaults.ini` and the change's Quality decisions parse and every value is allowed; every lane keeps the irremovable minimum and the change names a known lane; `stages.security = yes` while a `domain/fintech` or `domain/crypto` pack is enabled; values looser than the project default are printed as notes; the agents' models match `[models]` (`gh_models.py check`) |
| `gate-task` | end of a task (iteratively), of a wave after its merge (waves) or of build:code (at-once) | gate-quality, gate-contract, gate-tamper, lint, types, architecture, all tests, coverage per layer, incremental domain mutation (unless `mutation = 0`), `openspec validate <change> --strict`; lint, types, arch, tests and mutation run at the same time (`make -j`, any make, each check's output in its own log, printed in a fixed order), except the targets in `GH_SERIAL` of `commands.mk`, run after them |
| `gate-contract` | design (before the skeleton and the plan review), inside gate-plan and gate-task | every contract file in `api/` (OpenAPI, AsyncAPI, message schemas, `.proto`, ABI) is valid and passes its linter (`make -f .claude/gh/gh.mk contract`); skipped while `api/` holds none |
| `gate-plan` | end of design part 2 (before the plan review, and again after the owner's comments are applied) | scenarios and acceptance criteria match both ways (`trace_check.py criteria`); every mandatory check of `acceptance.md` has a `test-plan.md` row with its scenario (`trace_check.py checks`); every scenario of the change has a `test-plan.md` row and a task; the plan cites no unknown scenario or check; `plan.md` and `tasks.md` list the same tasks; every task has a `Demo:` line; the tasks form waves (`trace_check.py waves`: no unknown blocker, no dependency cycle; with build mode waves every task names its `Files:`); the Quality decisions table is complete and valid; the owner's yes or no on security tests is recorded when the `llm` kit or an `llm-app/` pack is on (lanes with a design step); every required test (`RT:`) of the enabled rule packs names its test in the plan or is `n/a` with a reason (`trace_check.py required`); the contract lints; the last full `gate-canary` run passed and recorded the hash of the current `commands.mk` (`gate_canary.py --check`; passes when no canary and no required gate is configured); `review.md`, once assembled, has its sections in order, holds no API contract or domain model section, and is not older than its sources (`trace_check.py review`) |
| `spec_lint.py` (advisory) | end of shape, with the other machine checks | vague words in the delta specs' requirements and scenarios (word lists per language in `.claude/gh/spec-lint/`) and scenarios of one requirement with the same GIVEN/WHEN but a different THEN; warnings only, never a FAIL; fixed in the specs when clear, else one line and the log path in the plan review |
| `gate-trace` | check-acceptance | every scenario of the change has a test with its ID, and every ID in tests exists; no test carries an `RT:` ID; every test the plan names for a required test exists; every row of `test-plan.md` → `## Tests` names its test (`<path>::<test name>`) and that test exists |
| `gate-canary` | skeleton (T4s), adoption baseline; after `commands.mk` changes | each configured gate catches a known violation: the canaries in `.claude/gh/canaries/` (one per gate, written by `skeleton-builder` in the stack's language: an unused import for lint, a type error for types, a forbidden import across layers for arch, a failing assertion for test, an uncovered domain branch for coverage, a surviving mutant for mutate, an invalid contract for contract, a planned test kept out of the run for junit (`planned: <path>::<test name>`: the clean run's JUnit report shows it passed, the canary's does not; skipped when the owner accepted no report); autotests and security tests when on) are applied one by one in a temporary `git worktree` of HEAD plus the uncommitted work (never the working tree), and the gate's target must fail with the canary and pass clean (`gate_canary.py`); a coverage, mutate or arch canary names the tool's message in `expect: <regex>`, and a failure without it is "broke for another reason"; `mutation = 0`, stages that are off, stub targets and targets an ADR declares unused are skipped with a note. With build mode waves a merge canary (`merge-<what>.patch`: two changes to the same files) proves that the project's merge configuration (`.git/info/attributes`, merge drivers, regeneration targets) merges them without an agent; optional. Once per skeleton or adoption and after `commands.mk` changes (gate-plan fails on a stale or failed run), not per task. A gate that does not catch its canary is configuration, fixed in `design:skeleton`, else shown to the owner |
| `gate-traces` | skeleton, adoption, inside gate-release; any time | no workflow word in the product's files (`product_traces.py`: `.claude`, `GH_*`, `RT:`, gate names, "owner", "rule pack", …); false positives in `.claude/gh/traces-allow.txt` |
| `gate-verify` | verify (the orchestrator, beside the check agents) | gate-tamper, gate-task with the full domain mutation in place of the incremental one (unless 0), checks at the same time as in gate-task + every task `[x]`; then every test the plan names (rows and `RT:` lines of the `tests` group) ran and passed: the `test` target writes JUnit XML into the folder gh.mk passes as `GH_JUNIT_DIR` (`docs/build/<change>/junit/test`) and `trace_check.py results` fails on a planned test that is absent, skipped, failed or errored (matching rule in `junit_report.py`), and on no report unless the owner accepted at the plan review that the stack writes none (`test-plan.md` → `## Test results`: `- none: <reason>`; then `NOT CHECKED`, "not checked" on the acceptance card); `gate-autotests` and `gate-securitytests` check their groups the same way; trace, autotests, security tests (if on) and load are run by the check agents |
| `gate-verify-fast` | verify in a lane with `verify = trace` (`small`) | gate-quality, gate-tamper, every task `[x]`, every scenario has a test with its ID, then a fresh `test` run and `trace_check.py results` on its JUnit reports: every planned test of the `tests` group ran and passed, so a small change cannot pass without proof its tests ran |
| `gate-security` | build:review, when security is approved | the latest `security-<n>.md` has, for every candidate, the fp-check method's parts (route, verdict, sections, devil's-advocate answers, six gates, 13-item checklist; severity, location, fix for a true positive) and depth deep while a fintech or crypto pack is enabled |
| `gate-review` | build:review, when the reviewers and `security-auditor` have handed back | every finding of `review-<n>.md`, `ui-review-<n>.md`, `security-auditor-<n>.md` has a severity, `file:line`, a verbatim quote, why and the fix (`review_check.py`); a must-fix whose quote is not at its line (±3) or in the diff, or a ui finding without its screenshot, is listed as **unproven** and does not block; every finding goes to `docs/build/<change>/review-ledger.jsonl` with its outcome (open, unproven, fixed, rejected, wontfix); fails only on a report it cannot read (a finding block under `## Pre-existing` included); the base's defects listed there are counted, never block |
| `gate-living` | inside gate-release; any time | the living docs still match the code, over the whole repository: every scenario of `openspec/specs/` (with the active change's delta applied) has a test carrying its ID and no test carries a gone ID (`trace_check.py living`); every ADR with a `Status:` line has a known status, a `superseded by` that names an existing ADR, and, when accepted, `Covers:` paths that exist (`adr_check.py`). Warnings only; `STRICT=1` fails on any. Its two summary lines go on the acceptance card |
| `gate-release` | release, before the squash | gate-traces, gate-living (warnings), then `release_clean.py verify` on the change's branch against the merge-base with its base: no workflow file tracked or left unignored, no secret, no oversize file, no workflow word in a changed file; then the tracked files, copied clean, pass build, lint, types, arch, test, `openspec validate --all --strict` (one by one; skipped when the clean copy has no specs and no changes). Mutation, autotests and load are not rerun: release changes only docs, so verify's results stand |

## 4. Workflow

Work happens in **changes** (OpenSpec changes). The order is: what and why → how it is built →
how it is checked → code; each decision is made when there is a basis for it. Commands are project skills in `.claude/skills/`; each checks its precondition, does its stage, stops only where the owner has a stop, and only then switches the
stage.

| Command | Stage | Output | Owner stop |
|---|---|---|---|
| `/gh-shape` | `init` (first run only: OpenSpec, components and profiles — `.claude/gh/bootstrap.md`) → `shape` | the owner says in a few words what they want; the agent proposes a lane (its stops and size, in plain words) and a setup list with a recommendation each (security check, UI tests through the browser, API autotests, load tests, mutation testing, parallel build, a separate contract and domain review), recorded in `proposal.md` → `## Setup`; then the interview by the vendored `grill-with-docs` method (read from `.claude/gh/vendor/`; rounds of independent questions over a tree of the business entities and their lifecycles) with the business edge cases of each requirement, then non-functional requirements, technical edge cases and the rules of the enabled packs with proposed values; every round offers "Enough questions — decide the rest yourself", and what is left goes to `acceptance.md` → `## Assumed for you`; the profile's shape additions (UI: flows, screen list, states, low-fi wireframes; game: a short GDD); `proposal.md`, `acceptance.md` (criteria and their checks in plain words, the mandatory ones marked), delta specs whose scenarios name their criteria and `openspec/glossary.md`, written as the interview goes; it ends with one question, "here is what I understood, right?" (3–5 lines, not an approval) | — (on to design after the machine checks) |
| `/gh-design` part 1 | `design` | the stack per component (first change: language, then each slice of the profile with options, pros and cons, asked interactively), domain model, interface signatures, the profile's topics (backend: DB schema, transactions, contract `api/openapi.yaml`; UI: design system, screens, a clickable prototype; …), observability, rollout and the feature flag, threats, ADRs — in `design.md`; the decisions wait for the plan review, only real trade-offs (the stack, a new library, rule 5) are asked as they come | — |
| (skeleton) | `design:skeleton` (built ahead in `design` once the stack is chosen) | once, while there is none: `paths.ini`, layout, `make` commands, CI, a green skeleton (`.claude/gh/skeleton.md`); an existing repository is adopted instead: its own commands, a green baseline, quality on changed code (`.claude/gh/adopt.md`) | machine checks, shown at the plan review |
| `/gh-design` part 2 | `design:plan` | `test-plan.md` built from the checks (Quality decisions, starting from the setup: test scope, integration, thresholds, mutation, security / autotests / load, TDD cycle; tests per check and scenario; build mode), `plan.md` (what starts working after each task, order, what runs in parallel), `tasks.md` derived from it with a `Demo:` per task, all by `planner`; `plan-checker` once (lanes with `plan_checker = on`); then `review.md`, the one document of the plan review, assembled from these sources | **Plan review**; then, when chosen at the start, the **Contract and domain review** |
| `/gh-build [task]` | `build:*` | TDD code → review (+ `ui-reviewer` when a UI component changed) ∥ security (if approved), one fix round for both → autotests ∥ load tests (if approved) ∥ security tests (the owner's yes), then straight into verify | — (large lane: an **Interim demo**, not an approval) |
| `/gh-verify` | `verify` | check-acceptance ∥ check-autotests ∥ check-perf (+ `ui-reviewer` on the E2E evidence when a UI component changed), report in `docs/verify/<change>/round-N/`; the release drafts in `docs/release/<change>/drafts/` meanwhile; findings fixed in automatic rounds (at most 2) | — (the owner is asked only when a fix would change something approved, or 2 rounds did not fix it) |
| `/gh-release` | `release` | README/CHANGELOG, living docs (from the drafts when verify left them), gate-release, "Try it", a short PR text, the branch squashed into one commit; `openspec archive` in place after acceptance | **Acceptance** |
| `/gh-explain [question]` | any | a plain-language answer to one question about how something in the repository works, read-only; long ones in `docs/explain/` | — |
| `/gh-tour [what to tour]` | any | a guided tour of the project, a component or an area for a chosen reader: layer map, reading order, main flows with `file:line`, where to change what; read-only, one file in `docs/explain/`, refreshed on the next run for what changed since its commit | — |
| `/gh-status` | any | one screen: stage, change, lane, progress, next step | — |
| `/gh-remove [--purge]` | any | takes the workflow out of the repository after a card and the owner's yes; code, `openspec/` and the root `CLAUDE.md` stay | — |
| `/gh-fix [bug \| slow thing \| refactor \| finding IDs]` | idle → the `bug` lane, or verify → build | a bugfix, perf or refactor change in the `bug` lane (stages from the project defaults; perf: measure first, a guard test, before and after on the acceptance card; refactor: no RED, the guard tests named in the plan pass before the change and are sealed by `gate-guard`), an investigation only (a report, no change), or a fix round after verify | **Plan review** (the short version), **Acceptance** |
| `/gh-chore [what to do]` | idle → the `chore` lane → release | work no user sees (a dependency, CI, a linter or its config, config files, docs, a Docker image): one or two questions, no specs, design or plan review; `gate-guard` (the existing tests, build and lint pass before the change, the tests sealed), small tasks each closed by `gate-task`, one review pass, the short acceptance card; a behaviour change stops it and moves it to `bug` or `small` | **Acceptance** |

**Shape ends without a stop.** When the owner says the summary is right, the machine checks
run (`openspec validate --strict`, `trace_check.py criteria` and `interview`, `spec_lint.py`
advisory) and the change moves on to design by itself (T3).

**Design and plan, one stop: the plan review.** Part 1 of design ends without a stop: each
decision is written in `design.md` with a recommendation and waits for the plan review. Only
real trade-offs are asked while they come up (the stack of the first change, a new library,
rule 5), because the skeleton is built from the stack right after part 1; so the plan review
shows a green skeleton and the plan is written against real commands. The skeleton does not
wait for the rest of part 1: once the stack is chosen, `skeleton-builder` builds it in the
background while the main session writes the other topics (the guard lets it write what
`design:skeleton` allows while the stage is `design`); part 1 then goes through
`design:skeleton` only for the T4s checks. Then part 2 (`planner`), then one plan review. A
comment that changes the layout or the commands reopens `design:skeleton` for that part.

**The plan review document.** `openspec/changes/<change>/review.md` is assembled from the
sources (proposal, acceptance, specs, design, test plan, plan, tasks, rulings); the sources
stay the truth, so an edit goes to a source and `review.md` is assembled again
(`trace_check.py review` in gate-plan fails on a stale one). Its sections, in this order:
`## Decisions waiting for you` (each with a recommendation), `## What and why`,
`## Acceptance criteria` and `## Test scenarios` in plain words, `## Stack`, `## How it is
built` (architecture, mermaid), `## Edge cases` (case → handling → test), `## Checks and
thresholds`, `## Tasks and waves` (which agent does what), `## Decided for you` (*Assumed for
you* and the rulings). The `bug` lane's short version: `## Decisions waiting for you`, `## Root
cause`, `## The fix`, `## The test`, `## Checks and thresholds`, `## Tasks`, `## Decided for
you`. The API contract and the domain model are not in it. After the owner's comments **one
agent** updates the sources (back to `design`, or to `shape` when a criterion changes, through
`gh_phase.py set`), gate-plan runs again (and `plan-checker` when on), `review.md` is assembled
again, the chat gets a short "what I changed", and build starts. There is no second approval
unless the fix brings something new (a new library, a contract change).

**Contract and domain review** (optional, chosen in the setup: recommended when the change adds
or changes a public API, or business rules with money or access). After the plan review the
change goes back to `design` (`gh_phase.py set design --reason "contract and domain review"`);
one agent writes only the contract (`api/…`) and the domain model, summed up in
`<change>/contract-review.md`, for the owner's approval before build (rule 7: contract first).

**Builder check once, before the plan review.** `plan-checker` reads the finished documents
once, right before `review.md` is assembled: whether criteria and scenarios say the same thing,
and whether every mandatory check can be tested where the plan puts it. What the documents
settle, the agent fixes (a ruling in `notes/rulings.md`); what needs the owner goes to the top
of `review.md`, under *Decisions waiting for you*. On in `medium` and `large`, off in `bug` and
`small` (`plan_checker` in the lane).

### Lanes (ceremony by size, chosen in shape, by `/gh-fix` or by `/gh-chore`)

| Lane | When | Owner stops and size |
|---|---|---|
| **bug** | defect, slow query or endpoint, small fix, refactor without behaviour change | `/gh-fix`: the short plan review and acceptance; one fix, 1–2 tasks; the steps are in `.claude/skills/gh-fix/SKILL.md` (section A) only; starts with no autotests or load |
| **small** | a small, low-risk feature or tweak | plan review and acceptance; 1–3 tasks; no builder check; verify = `gate-verify-fast` (every scenario has a test, and the planned tests ran and passed in the JUnit reports); starts with mutation 0 and no security, autotests or load |
| **medium** | new or changed behaviour in an existing system | plan review and acceptance; 3–8 tasks; full cycle; parallel waves when the tasks do not overlap; verification stages as chosen in the setup (UI E2E starts on for a UI component) |
| **large** | new project or a large feature | plan review, acceptance and an interim demo; 8 or more tasks in several waves; full cycle (the first change of a new project also chooses the stack and builds the skeleton); all verification stages proposed by default |
| **chore** | no user-facing behaviour: a dependency update, a CI fix, a linter or its config, moved or renamed config files, docs or the README, a Docker image bump | `/gh-chore`: acceptance only; 1–3 tasks; no specs, design, plan review, RED, builder check or verify (`verify = off`); the existing tests, build and lint pass before the change and the tests stay unchanged (`gate-guard`); a behaviour change moves it to `bug` or `small` |

Each lane is described in `.claude/gh/lanes.ini`: its steps (stages and stops), the quality
values it starts the change's *Quality decisions* with (they replace the project defaults in
`gh_quality.py table --change`; a fintech or crypto pack keeps security on; `record` leaves
them out of the project defaults), the builder check (`plan_checker`), verify depth (`full` |
`trace` | `off`), build mode, rough size and when it fits. A lane is never described in time. The
change's lane is the `## Lane` line of its `proposal.md` (`gh_quality.py lane set|get`);
`/gh-shape` proposes it first, with its stops and size in plain words, and the setup list
beside it; the owner's choices go to `proposal.md` → `## Setup` and start the change's
Quality decisions. A team's own lane is saved by `gh_quality.py lane define <name>
from=<lane> key=value…` as `[lane.<name>]` in `defaults.ini` and offered from then on. **The
irremovable minimum** (hard-coded in `gh_quality.py`): the plan review (the short version in
`bug`), acceptance, RED → GREEN (except a refactor), gate-task, one review pass and the branch
check before the PR; a lane without one of them is refused, and `gate-quality` fails on a
hand-written one. The `chore` lane (and a team lane `from = chore`) has its own minimum:
acceptance, the guard (the existing checks green before the change, the tests sealed),
gate-task, one review pass and the branch check.

Changes started on an older version keep working: their lane and status lines still read.

If a `bug` lane fix reveals a gap in the specs, the change moves to the `medium` lane (T15). If a
`chore` turns out to change behaviour (a library's changed API, a test that would have to
change), it stops and the owner moves it to `bug` or `small` (`gh_quality.py lane set`).

### Build pipeline

1. **build:code** = `build:scaffold` **once for the whole change** (domain-scaffolder: every
   interface design.md names, signatures, stub bodies that fail) → then per task `build:red`
   (test-writer) → `build:green` (implementer) → REFACTOR → `make -f .claude/gh/gh.mk gate-task`. Mode from the
   test plan: **iteratively** (one task at a time through red → green → gate), **at-once**
   (RED all, GREEN all, one gate-task) or **waves** (`medium` and `large` by default, when the tasks do not overlap). In waves the planner
   slices the work vertically with little file overlap and puts the common work (configs,
   dependency manifests, shared migrations, wiring, shared types) into a foundation task built
   first, alone. `trace_check.py waves` groups the tasks by `blocked by:`, `Files:` and
   `Parallel with:` of `tasks.md` into waves of at most `build.wave_width` tasks (default 4,
   `gh_quality.py`); tasks whose `Files:` overlap go to different waves unless they name each
   other in `Parallel with:` (a small overlap that merges; the plan review shows the waves and the
   overlaps). A wave of two or more tasks is built in git worktrees, one per task, branched from
   the change's branch after the previous wave (`.claude/worktrees/`, local, removed after the
   merge; `trace_check.py waves --write <n>`): all test-writers in parallel, then all
   implementers in parallel, each in its worktree running `gate-fast` on its task's files. The
   guard limits each agent to the files of one task, bound at its first write and released when
   the agent stops. Then **build:merge**: `gh_wave.py merge` merges the branches into the
   change's branch in task order; the project's merge configuration (`.git/info/attributes`,
   merge drivers, regeneration targets in `commands.mk`) merges what it can, the `merger` agent
   the rest. A task the merger cannot merge reliably is `BLOCKED`: it is dropped from the merge
   and built again in sequence on the merged branch, without asking the owner. The merged tests
   must match their seal and the sum of the test counts; one gate-task runs on the merged
   result (a break goes back to the merger). A new dependency is known at the plan review and goes into the
   foundation task; a wave agent that needs one stops with `NEEDS_CONTEXT`.
   Integration tests on one database get a schema per agent or run one by one in the wave's gate-task (`.claude/gh/skeleton.md`). TDD cycle `test` (chosen at the plan review): inside a task, RED → GREEN
   one test-plan row at a time, the same two agents continued. Every subagent ends with a
   status (`DONE`, `DONE_WITH_CONCERNS`, `NEEDS_CONTEXT`, `BLOCKED`; a reply that stops with
   work left undone is `BLOCKED` or `NEEDS_CONTEXT`, never `DONE`); the orchestrator proves a
   `DONE` with one gate-task run of its own before marking the task (no re-read of the diff,
   no extra checking agent). After two red gate-task runs in a
   row on one task by the implementer's fault, it reruns `implementer` once on the stronger
   model (`gh_models.py get escalation`) and records a ruling.
2. **Interim demo** (`large` lane, iteratively or waves): after the first task (waves: the first wave), a card with what now works end
   to end and how to try it; the owner says "continue" or redirects (T14 / T15). Not an approval:
   nothing is recorded, the owner does not review code. For a UI component the card shows the
   screens (screenshots); for a game it is the **playtest checkpoint**: the owner plays the
   build (`profiles/game.md`).
3. **build:review** — review and security side by side. `reviewer`, two axes: Standards (this file, rule packs, architecture) and
   Spec (the change's delta specs), plus
   **minimal implementation**: code that no check of `acceptance.md` (through its tests), no
   technical test of the plan and no design line requires is must-fix, cut rather than covered. When the
   change touches a UI component, `ui-reviewer` runs beside it: screenshots of every screen
   and state compared with the approved prototype (or Figma) and the UI packs. **Security** (if approved)
   starts at the same moment, in the same stage: Trail of Bits plugins, the enabled security
   kits (`.claude/gh/security-kits.md`) and `security-auditor` collect candidates; each is
   verified with the fp-check method read from `.claude/gh/vendor/` (standard; deep with a
   fintech or crypto pack), and `make -f .claude/gh/gh.mk gate-security` checks the report is
   complete. Review and security start only when every build task is `[x]` (in waves: the last
   wave merged and its gate-task green). `make -f .claude/gh/gh.mk gate-review`
   then checks the evidence of every finding: a must-fix that does not quote its line is
   **unproven** and does not block. The reviewers' prompts list what never blocks (style,
   speculative performance, "what if" with no trigger, invented requirements); a defect the
   base already had goes to the report's `## Pre-existing` list, never a finding, and the
   acceptance card names it as a follow-up. A dependency the change adds or upgrades is checked against
   its changelog and the lock-file diff; the planner gives each upgrade its own task. **One fix round
   for both, one pass:** proven must-fix review findings become tasks `R-n`, confirmed
   security findings `S-n`; together they go back to build:code (code to implementer, tests
   to test-writer), each with the spec requirements and test-plan rows it touches, and the gates check the fixes. No second
   review round and no review of the fix diff — **except** with a `domain/fintech` or
   `domain/crypto` pack: `security-auditor` then checks the diff of the security fixes once
   (`fix-check`). A fix round after verify does not run review again either. Autotests and
   load do not start before both are closed.
4. **build:e2e** — `autotest-writer` ∥ `loadtest-writer`, each only if its stage is approved;
   `securitytest-writer` beside them only when the change's `test-plan.md` → `## Security tests`
   has the owner's `Decision: yes`. **Security tests** are prompt-injection regression tests
   for an LLM feature, in their own path group `securitytests` (`securitytests/`), black-box
   against the app started locally — never an external or production system. They are offered
   in the plan review only when the `llm` kit or an `llm-app/` pack is on, as a separate question, off by
   default: no lane and no project default turns them on, and the guard refuses the group in a
   change without the yes. They run in verify beside the autotests (`gate-securitytests`).
5. **Straight into verify** (T11, T12 auto): when the last approved build stage is done,
   `/gh-build` switches to `verify` and does the `/gh-verify` steps in the same session —
   no question to the owner in between, no question about committing (release squashes the
   change's branch into one commit). The owner's next stop is acceptance; verify findings are fixed in
   automatic rounds first (T13). A verify that never ran is not
   skipped at release: `/gh-release` offers the full verify or a fast one (`gate-verify-fast`:
   every scenario has a test and the planned tests ran and passed), full recommended. A lane
   with `verify = trace` (`small`) always runs the fast one.

### Transitions

"Owner stop" = an explicit approval or answer in the owner channel; "auto" = the orchestrator
checked the condition.

| # | From → to | Trigger | Condition |
|---|---|---|---|
| T1 | init → idle | first `/gh-shape` | languages, channel, the models preset and the agents' context windows in `defaults.ini` (asked by `/gh-setup`); OpenSpec >= 2.3 found or installed; `tdd-clean` schema valid (`openspec/config.yaml` is never changed) |
| T2 | idle → shape | `/gh-shape` (no arguments needed) | the owner says what they want; the agent proposes the scope, the name, the lane and the setup list, the owner confirms or toggles; change created by the OpenSpec CLI; its branch cut from the base (§5); `## Lane` and `## Setup` in `proposal.md`; the main session's context window asked in the same call (`gh_models.py window main`) |
| T3 | shape → design | auto, after the owner says the summary is right (not an approval) | `openspec validate <change> --strict`; `trace_check.py criteria` (no scenario without a criterion, no criterion without a scenario, a filled `## Out of scope`); `trace_check.py interview` (every decision of `notes/interview.md` names its criterion, check, scenario or `Not needed`, no question left open, every assumption with its reason); `spec_lint.py` (advisory); every requirement has a scenario; no technology in specs. A failed check is fixed in shape first |
| T4a | design → design:skeleton / design:plan | auto | `design.md` complete (first change: the stack chosen with the owner, rule 5); `openspec validate <change> --strict`; the contract lints. To `design:skeleton` while the skeleton is not checked green (none yet, or built ahead in `design` by `skeleton-builder`) |
| T4s | design:skeleton → design:plan | auto | skeleton green: gh-selftest, lint, types, arch, test, gate-quality, gate-contract, gate-traces, gate-canary (every configured gate catches its canary; `gate-plan` checks that the last full run passed against the current `commands.mk`), `openspec validate --all --strict`; logs in `docs/build/skeleton/` |
| T4b | design:plan → build:scaffold | **Plan review**: `review.md` (decisions waiting first, then what and why, criteria, scenarios, stack, how it is built, edge cases, checks and thresholds, tasks and waves, what the agent decided), looser-than-default values named | `make -f .claude/gh/gh.mk gate-plan` (with `trace_check.py review`); `plan-checker` ran once before it (unless the lane turns it off); `Status: accepted by owner, <date>, plan review` in `plan.md`; first change: `gh_quality.py record` writes the project defaults. The owner's comments: one agent updates the sources (back to `design` or `shape` through `gh_phase.py set`), gate-plan again, `review.md` again, a short "what I changed", then build; asked again only when the fix brings something new (a new library, a contract change) |
| T4c | design:plan → design → build:scaffold | **Contract and domain review**, when chosen in the setup | after the plan review: `gh_phase.py set design --reason "contract and domain review"`; one agent writes only the contract (`api/…`) and the domain model and sums them up in `contract-review.md`; the contract lints; `Status: accepted by owner, <date>, contract review` in `plan.md` (the guard refuses `build:scaffold` without it or without `contract-review.md`); `review.md` assembled again and gate-plan rerun; then `build:scaffold` |
| T5 | inside build:code | auto | scaffold once; RED: tests collect and fail on an assertion or the stub (refactor: `gate-guard`, the guard tests pass and are sealed); GREEN: gate-task green; waves: each wave merged in `build:merge`, then one gate-task on the merged result; `large` lane: the interim demo after the first task or wave |
| T6 | build:code → build:review | auto | all tasks `[x]`, gate-task green (waves: the last wave merged); `reviewer` (+ `ui-reviewer`) and security (if approved) start together |
| T7 | build:review → build:code | auto | review findings → tasks `R-n` and confirmed security findings → tasks `S-n`, in one fix round (one pass: the gates check the fixes, no second review; fintech/crypto pack: one `fix-check` of the `S-n` diff by `security-auditor`) |
| T8 | build:review → build:e2e / verify | auto | review and security closed (`gate-review` passed; each finding's outcome in the ledger): no proven must-fix left, or the `R-n` / `S-n` tasks `[x]` with a green gate, and `gate-security` passed; next = first approved of e2e, verify |
| T11 | build:e2e → verify | auto | approved writers done; autotests, load scenarios and security tests (if on) build and run |
| T12 | verify → release | auto | every check that ran is PASS; the release drafts in `docs/release/<change>/drafts/` (if written) go on to `/gh-release` |
| T13 | verify → build:code | auto, on findings | findings → `FIX-n` in a fix plan; fix round + 1; the fixes are checked by the gates (no second review); **at most 2 rounds**; the owner is asked only when a fix would change something approved (a criterion, the contract, a threshold) or 2 rounds did not fix it; the acceptance card shows "verify found N, fixed in K rounds" |
| T14 | build → design / design:plan | owner, on the agent's request | an interface, the DB schema or the contract → `design`, then `design:plan`, the plan review for the changed part; only the test plan, the work plan, a stage, a threshold or the TDD cycle → `design:plan`, the plan review for the changed part |
| T15 | design / build / verify → shape | owner | a requirement, a criterion or a check is wrong or ambiguous; `acceptance.md` and the delta specs fixed, the summary confirmed again, then on through design to the plan review for what changed |
| T16 | release → idle | **Acceptance**: "Try it" per the profile (UI: screenshots or a short video of the flows; smart-contract: the external audit report before mainnet), the check results, the review findings, the diff with "look here" points, "verify found N, fixed in K rounds", what the agent decided, README/CHANGELOG, the PR text | gate-release green and the branch squashed into one commit before acceptance; the approval names that commit (`release_clean.py approve`); **after** approval: change archived, `openspec validate --all --strict` ok, `release_clean.py approved` (HEAD differs from the approved commit only in `openspec/specs/`, else a new acceptance), PR opened, cleanup done |
| T17 | any → idle | owner cancels | change archived as `abandoned` or deleted |

T9 and T10 (the separate security stage of earlier versions) are folded into T6–T8.

**At most three owner stops per change:** the **plan review** (what is built, how and in what
order: one document), the optional **contract and domain review**, and **acceptance** (the
code). The `bug` lane has the short plan review and acceptance, the `chore` lane only
acceptance; the `large` lane adds an
**interim demo**, which is not an approval. Shape ends with one "right?" question, not an
approval, and verify findings are fixed without one. **The owner reviews code once, at
acceptance**, over the full diff of the change. Inside build, quality is held by the machine
gates and the review and security agents. **Facts decide, review only vetoes:** the acceptance
card calls a change ready only when the gates and tests that ran are green (a check that did
not run is "not checked", not clean) and no proven must-fix is open; the reviewer cannot clear
a red gate, and an unproven finding, a should or a nit never blocks. The card carries one line
from the ledger: `review: N findings, M fixed, K rejected, …` (`review_check.py summary`).

### State and invariants
- Stage: the single word in `.claude/phase` (`init | idle | shape | design | design:skeleton |
  design:plan | build:scaffold | build:red | build:green | build:merge | build:review | build:e2e |
  build:amend | verify | release`).
  Active change: `.claude/change` (one at a time). Fix rounds: `.claude/fix-round`. The
  running wave: `.claude/wave` (written and cleared by `trace_check.py waves`, with its
  worktrees and branches; merged by `gh_wave.py merge`), its agents in
  `.claude/wave-agents.json` (written by the guard, released by the `SubagentStop` hook). The
  hooks of an agent in a wave's worktree read and write the main checkout's `.claude/`. These
  files change only through the shell, by the main agent, after the gate. A stage **back** into
  shape or design (`shape`, `design`, `design:skeleton`, `design:plan`) from build, verify or
  release is
  written only by `python3 -I .claude/gh/scripts/gh_phase.py set <stage> --reason "<the
  owner's words>"` (T14, T15; the reason goes to `notes/rulings.md`).
- **Amend window.** A document fix during build that a ruling needs — a name in `design.md`,
  an ADR and its `suppressions.txt` line, a delta spec that contradicts the design without
  changing what the owner approved — goes through `gh_phase.py amend design|spec --files
  <paths> --reason <text>`: only from `build:*`, it opens exactly the named files (stage
  `build:amend`, window in `.claude/amend`), records the ruling, and `gh_phase.py amend done`
  returns to the stage it came from. After a design amend `plan-checker` compares it with the
  delta specs. Behaviour, the contract or the plan are never amended: ask the owner (T14).
- `.claude/hooks/guard_paths.py` limits writable paths per stage; `openspec/specs/` and the
  archive change only through `openspec archive`. A refusal is the guard doing its job, not an
  obstacle: if it blocks needed work, stop and tell the owner (only the owner unlocks it, below).
  It also reads what is written: skip markers in tests,
  lint/type suppressions, more than one new test per write at RED with the TDD cycle `test`,
  linter/CI configuration outside `init` and `design:skeleton`, and shell commands that bypass
  git hooks. After every shell command it compares the stage files and the documents
  (proposal, design, test plan, specs, `api/`, ADRs, living docs, `suppressions.txt`) with a
  snapshot taken before it, and reverts what the command changed against these rules: a
  stage written back by hand, the amend window touched outside `gh_phase.py`, and in build and
  verify a document written by `sed -i`, `python3 -`, a heredoc or the like, and a stack
  file (code, build, tests) the one who ran the command may not write in that stage
  (compared through git; skipped while another subagent runs). It also refuses build files
  that hide a failure or lower a bar (`|| true`, `exit 0`, a lower `fail_under`), and records
  the change's base for `gate-tamper` when the stage first enters build. It **fails closed**:
  an error inside the guard (a malformed `paths.ini`, a broken script) blocks every write with
  what broke and in which file, and the hook settings block on a crash or a timeout
  (`"onFailure": "block"`). A second, static lock sits in the settings: `permissions.deny`
  refuses Edit and Write of `.claude/hooks/`, `.claude/gh/scripts/`, `.claude/gh/vendor/` and
  the settings files (the workflow's own scripts still write them through the shell).
- **The owner's unlock of the guard.** When the guard blocks work the owner wants done, or is
  broken itself, only the owner lets it through: the main session runs
  `python3 -I .claude/gh/scripts/gh_guard.py unlock --paths <globs> --reason "<the owner's
  words>"` **only when the owner asked for it in their own words** (quoted in `--reason`),
  never on its own initiative, never to get past a refusal it merely finds inconvenient, and
  never from a subagent (the guard refuses `gh_guard.py unlock|lock` there; a subagent reports
  what was refused). `--paths '*'` is for a broken guard. It records who, when, why, which
  paths and the stage in `.claude/guard-unlock.json`, takes out the deny rules the paths touch
  (Claude Code reloads the settings, no restart), and lets the listed paths through, also for
  the main session in build. It closes itself when the stage changes, or with `gh_guard.py
  lock` once the work is done; `gh_guard.py status` shows it, the session start prints it
  loudly and the acceptance card names it. When the guard cannot even start, Bash is blocked too: the
  owner runs the unlock in their own terminal.
- **Rulings.** Small calls the agent makes without the owner (an ambiguity a sensible builder
  settles, a refused review finding) are one line each in `<change>/notes/rulings.md`, listed
  in the plan review (*Decided for you*) and on the acceptance card so the owner can overturn them. A call that changes behaviour,
  the contract, the plan, a threshold or the stack is never a ruling: ask. For example: dropping, merging or
  weakening a test-plan row; an HTTP status or error code the contract does not name; a limit,
  timeout or retry count the specs do not give; lowering a coverage or mutation threshold; a
  new dependency. A clash with a lint or type rule found in build **is** a ruling, never a
  question about rule codes (details in `/gh-build`, *Rulings*): renaming to satisfy a rule
  (ruff N818: `InsufficientFunds` → `InsufficientFundsError`) when the name is not in the
  contract; a rule exception for one folder (S311 for a seeded random in a simulator, S603 for
  `subprocess` in autotests) — still an ADR and a line in `.claude/gh/suppressions.txt`;
  choosing among libraries already in the approved stack or already installed (reading YAML
  with a parser a test tool already pulls in).
- Progress lives in `openspec status --change <name> --json` and the checkboxes of
  `tasks.md`. A task is `[x]` only with gate evidence.
- **Owner channel** (`owner.channel` in `.claude/gh/defaults.ini`, asked by `/gh-setup`):
  - `plannotator` — documents open in an annotate session with `gate: true`, code in a review
    session with `gate: true`; decisions are `:::question` blocks inside the document; only an
    explicit approval passes.
  - `terminal` — a card in chat with file paths; the decisions and the approval through
    `AskUserQuestion` (recommendation first, last question "Approve?"); for acceptance a
    card with `git diff --stat`, 3–7 "look here" points with `file:line` and "Try it".
- An owner stop's approval is recorded in the artefact: `Status: accepted by owner, <date>,
  <stop>` — `plan review` in `plan.md` (the `bug` lane: in `test-plan.md`), `contract review`
  in `plan.md`, `acceptance` in `docs/release/<change>/pr.md` with the approved commit
  (`, commit <sha>`; the `chore` lane records only this one). `acceptance.md` and the fix plans carry no approval.
- Agents and what they write (path groups from `.claude/gh/paths.ini`): `domain-scaffolder`
  and `implementer` — `code` and `build`; `merger` — `code`, `build` and `tests` only in `build:merge` (a wave's
  conflicts; a test file only taken whole from both sides); `test-writer` — `tests` (and the component tests'
  visual baselines); `autotest-writer` — `autotests` (black-box through the API or the UI,
  never the component's code); `loadtest-writer` — `loadtests` (load, or the profile's
  performance budgets); `securitytest-writer` — `securitytests` (prompt-injection tests
  against the local app, only after the owner's yes at the plan review); `reviewer`, `ui-reviewer` (UI components: in build screenshots against the approved
  prototype and the UI packs, in verify the E2E evidence), `security-auditor`, `check-*`, `plan-checker` —
  reports only; `skeleton-builder` — what `design:skeleton` allows (layout, `paths.ini`,
  `commands.mk`, CI, living architecture and security docs), in `design:skeleton` and, built
  ahead, in `design`; `planner` — the change's `test-plan.md`, `plan.md`, `tasks.md` in
  `design:plan` (drafts in `notes/drafts/` before it); `review.md` in `design:plan` and
  `contract-review.md` in `design` by the main session or the one agent it briefs; in `verify` a `general-purpose`
  subagent writes the release drafts in `docs/release/<change>/drafts/`. `implementer` never touches tests,
  the contract or files in `.claude/protected-interfaces.txt`.
- **Done gate.** `.claude/hooks/done_gate.py` (PostToolUse, PostToolUseFailure, Stop,
  SubagentStop): an agent that changed a `code` or `tests` path (`paths.ini`) with
  Edit/Write after its last test run cannot finish. A test run is `make -f .claude/gh/gh.mk
  gate-fast | gate-task | gate-verify | gate-release`, the `test` / `test-fast` command of
  *Commands*, or a common runner (pytest, npm test, go test, …); it clears only when it
  passes (in `build:red` a failing run counts too), and never when the command hides its exit
  code (`| tail`, `|| true`, `; …`: write the log with `> <log> 2>&1`). The stop is blocked
  with the command to run, at most 2 times in a row; then the agent stops and a line goes to
  `docs/build/<change>/done-gate.md` and to the owner's screen. Each agent has its own
  record (`.claude/done-gate.json`, by `agent_id`, the main session by `session_id`);
  reviewers and checkers are never held, and nothing happens without an active change.
- **Running subagents.** `.claude/gh/scripts/gh_timing.py` keeps the subagents that run now in
  `.claude/timing.json` (never edited by hand): the `SubagentStart` hook adds one, the done
  gate's `SubagentStop` drops it and frees its wave task. The guard reads the list.
- Scope changes need the owner. `.claude/gh/vendor/` holds third-party skills unchanged; update them only
  by re-vendoring.

## 5. Git and AI logs

- **One branch per change**, from `/gh-shape` to the PR: named the team's way (`project.branch`
  in `defaults.ini`, e.g. `PAY-<name>`; `feature/<name>` when unset; `gh_quality.py branch
  <change>` prints it), cut from the base branch (`project.base`, else `main`); a branch the
  owner already chose is kept. Everything of the workflow is in `.git/info/exclude`, so every
  commit on it holds only product files: code, tests, build files and the lasting documents
  (living specs, ADRs, architecture, security model, glossary; the change's working documents
  never). `gate-release` (`release_clean.py`) checks it against *Release exclusions* in
  `.claude/gh/PROJECT.md`, secrets, file sizes and workflow words.
- Commits in the commits language (`owner.commits`; Conventional Commits, type and scope in
  English). Intermediate commits only when the owner asks or approves a stop, and the work
  commits of build mode waves (each wave's base and merges), which release squashes — never ask about
  committing in the middle of the pipeline (build → verify → release runs through). Before acceptance
  `/gh-release` squashes the branch into **one commit** with the text of its `pr.md`
  (`git reset --soft $(git merge-base <base> HEAD)`, then one commit; a new project's skeleton
  committed at the plan review stays its own commit), and acceptance reviews that commit on the same branch. No
  `Co-Authored-By` or "Generated with" lines (the installer turns Claude Code's attribution
  off). `openspec archive` runs in place after acceptance; push and open a PR only after
  acceptance.
- Raw AI transcripts may be a deliverable, so anything under `~/.claude/projects/` is edited,
  trimmed or deleted only when the owner explicitly asks.
