# WORKFLOW.md — engineering workflow and rules

Generic rules for software built with Claude Code agents, in any language and of any kind:
backend services, workers, web, mobile and desktop apps, games, smart contracts. This file is
loaded into every session and subagent; the long parts are read on demand (§4). The project is
made of **components** (`.claude/gh/PROJECT.md` → *Components*: name, path, profile, rule
packs). Each component has a **profile** (`.claude/gh/profiles/<profile>.md`) that holds
everything kind-specific: architecture layers, stack slices, shape and design additions, test
levels, what the quality keys mean, observability, security, "Try it", release. **Always read
the profile of every component the change touches** before shape, design, build, verify or
release work. The project's data (task, components, approved stack, commands, enabled rule
packs) is in `.claude/gh/PROJECT.md`; the owner's settings and the project's **quality
defaults** in `.claude/gh/defaults.ini`, written only through `.claude/gh/scripts/gh_quality.py`
(models and context windows: `.claude/gh/scripts/gh_models.py`) and printed at session start;
the writable paths of the stack in `.claude/gh/paths.ini`. Everything of the workflow stays on
this machine, listed in `.git/info/exclude`.

@PROJECT.md

**Rule packs** (`.claude/gh/rules/`; layout, format and how to enable one in its `README.md`)
are as binding as the rules below. They are not loaded into every context: the packs enabled
for the project are listed in `.claude/gh/PROJECT.md` → *Rule packs*, and every agent that
plans, writes or checks code **reads the enabled packs of the components it touches** before
it starts. **Precedence: domain pack (and `llm-app/`) > profile pack > common pack**; a
conflict between two packs the project actually meets is recorded in an ADR stating both rules
and the one we follow. Every pack lists required tests with stable IDs
(`RT:<pack-path>/<slug>`); `make -f .claude/gh/gh.mk gate-plan` requires each enabled one in the
change's test plan, naming the test that proves it (or `n/a` with a reason). The ID lives only
in the plan, never in test code.

The person who owns the repository is the **owner**. Languages (`[owner]` in `defaults.ini`):
**Chat** for every message and card to the owner; **Documents** for what the owner reads at the
stops (proposal, specs, design, test plan, tasks, ADRs, glossary, living docs, reports —
subagents write their reports in it too); **Commits** for commit messages, the PR title and
description and CHANGELOG (the Conventional Commits type and scope stay English); **Code**
(always English) for code, identifiers, test names, comments and the contract. README keeps the
language it is written in (a new one: the commits language). Not set yet → the language the
owner writes in, documents and commits in English. Specs in another language keep OpenSpec's
structure in English: the headings, SHALL / MUST, **WHEN** / **THEN** / **AND**, and the
requirement and scenario names, since scenario IDs are made from them
(`bulk-payments/execute-bulk-payment/example-from-the-task`); strict validation fails a
requirement without SHALL or MUST.

Where things live — every project document is in `openspec/`: living specs `openspec/specs/`,
changes `openspec/changes/<change>/` (working documents: proposal, acceptance criteria, design,
test plan, work plan, tasks, notes — they stay on this computer and never go to a PR), domain
terms `openspec/glossary.md` (only when the domain has terms that needed settling), layers and
layout `openspec/architecture.md`, the threat model `openspec/security-model.md`, decisions
`openspec/adr/NNNN-title.md` (format: `.claude/gh/adr-format.md`). Colleagues get only the
lasting documents: living specs, ADRs, architecture, security model, glossary; release merges
what lasts from a change's `design.md` into them. **No trace of the workflow in the product's
files** (code, tests, build files, configs, CI, lasting documents): no `.claude` path, `GH_*`
variable, `RT:` ID, gate name, "owner", "rule pack" or `suppressions.txt`; ADRs say "we" and the
reason, for the team; the workflow's thresholds, switches and exclusions live only in
`.claude/gh/commands.mk` (`make -f .claude/gh/gh.mk gate-traces` lists any trace). Outside them:
the contracts in `api/` (read by tools) and reports in `docs/build/<change>/`,
`docs/verify/<change>/round-N/`, `docs/release/<change>/` (never in the PR).

---

## 1. Non-negotiable rules

<!-- Rules 1-4 adapted from the Karpathy guidelines (MIT), .claude/gh/vendor/karpathy/ -->
1. **Think before coding.** State your assumptions; do not guess silently. Ask the owner when
   the possible readings would build something different (behaviour, data, an error, a limit,
   who may do what), or when the answer touches the contract, the plan, a threshold or the
   stack: name the readings and ask. A smaller ambiguity, one a sensible builder settles
   without changing what gets built, is a ruling (§4): decide it and record it. When a simpler
   approach exists, say so before doing the complex one.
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
   Several tools for one step are one question with the full list, not one per tool.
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
   versions pinned in `.claude/gh/PROJECT.md` (in Docker where the profile allows it), not on
   whatever the host has.
9. **Owner cards and questions** follow `.claude/gh/owner-gate.md` §0–§1 (the output style
   `owner-brief`; every question through `AskUserQuestion`, never as a list to answer by
   typing; a decided question is never asked again). Before a blocking question, start in the background the work that does not depend
   on the answer and say on the card what runs meanwhile; ask nothing new until the open
   question is answered. An answer that changes what such a draft rests on discards it, and the
   next card says so.
10. **Context hygiene.** Read large files in parts (search first, then the lines you need): the
   context is shared by the whole stage. Gate and test output goes to a log file
   (`make -f .claude/gh/gh.mk gate-task > docs/build/<change>/gate-task-<task>.log 2>&1`); a log
   over about 50 lines is read by its tail and the failing lines, a shorter one whole.
   A subagent hands back at most about 15 lines (status or verdict, counts, file paths); its
   full report is a file. Work is resumable from files after a compaction.
11. **The orchestrator writes no product code.** In `build:*` stages, code, tests and the files
   the guard protects are written by the subagent of the step (`implementer`, `test-writer`,
   `domain-scaffolder`, …), even a one-line fix: the orchestrator briefs, checks the claim
   against files and gates, and switches stages. The path guard holds it: in `build:*` a write
   to a `code`, `build`, `tests`, `autotests`, `loadtests` or `securitytests` path passes only
   from the subagent that owns the group (`agent_type` of the hook input; the main session has
   none). The long documents of design are written by subagents too: `design:skeleton` and
   adoption by `skeleton-builder`, `test-plan.md`, `plan.md` and `tasks.md` in `design:plan` by
   `planner`. The main session briefs them with file paths, not content, and reads back their
   summaries; it may still write these files itself when the subagent cannot run. The guard
   refuses any other subagent there.

## 2. Architecture — clean architecture

Dependencies point inwards only: the outer layers (UI, HTTP handlers, entry points, engine
scripts) depend on the use cases, the use cases on the **domain**; adapters to the outside
world (database, network, OS, engine, chain) implement ports declared inside. The domain holds
the business rules as plain code and imports only the standard library. **The layer table of
each component is in its profile** (`.claude/gh/profiles/<profile>/architecture.md`; e.g.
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
  (vocabulary: read `vendor/mattpocock/plugins/mattpocock/skills/codebase-design/SKILL.md`).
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
  (required, the same check). Many criteria usually mean the change should be split: the
  agent proposes it to the owner.
- **The test plan is the contract for tests.** It is built from `acceptance.md`: one row per
  test, naming the check it proves (`AC-n.k`, or `tech` for a technical check) and its
  scenario, and the test that proves it (`<path>::<test name>`); every mandatory check has a
  row (`gate-plan`), every row's test exists (`gate-trace`) and ran and passed
  (`gate-verify`). `test-writer` writes exactly the
  approved `test-plan.md`, testing each scenario at the lowest level that proves it, only at
  agreed seams, never coupled to the implementation
  (read `vendor/mattpocock/plugins/mattpocock/skills/tdd/SKILL.md`). Changing the plan goes back to
  design (T14).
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
  named in the log), which seals the tests; `gate-tamper` in gate-task and gate-verify (`.claude/gh/workflow/gates.md`
  lists what it checks) fails when a sealed test changed outside RED or the test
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

### Machine gates

`make -f .claude/gh/gh.mk <gate>` (commands in `.claude/gh/PROJECT.md` → *Commands*):
`gate-fast` after every edit, `gate-red` at the end of RED, `gate-guard` before a refactor or a
chore, `gate-task` at the end of a task, `gate-plan` before the plan review, `gate-trace`,
`gate-verify` / `gate-verify-fast` in verify, `gate-review` and `gate-security` in review,
`gate-release` before the squash; `gate-tamper`, `gate-quality` and `gate-contract` run inside
them. When each runs and what it checks: `.claude/gh/workflow/gates.md`.

## 4. Workflow

Work happens in **changes** (OpenSpec changes), moved through stages by the `/gh-*` skills in
`.claude/skills/`. The details are files of `.claude/gh/workflow/`, read on demand and not
loaded into every context: the skill that moves a change reads them at its start, a subagent
only when its brief says so. Transitions are cited as T1–T17 everywhere.

| File | What | Who reads it, when |
|---|---|---|
| `.claude/gh/workflow/stages.md` | commands and their stages, the plan review document, the contract and domain review, the builder check, lanes, transitions T1–T17, the owner stops | the `/gh-*` skills that move a change, at their start |
| `.claude/gh/workflow/build.md` | build pipeline: scaffold, RED, GREEN, waves and `build:merge`, interim demo, review ∥ security, e2e, straight into verify | `/gh-build`, `/gh-fix`, `/gh-chore` at their start; `planner` (build modes, waves); `merger` |
| `.claude/gh/workflow/state.md` | state files, going back, the amend window, the path guard and the owner's unlock, rulings, owner channel, how approvals are recorded, who writes what, done gate, running subagents | the skills that move a change, at their start; an agent the guard or the done gate refused without a clear reason |
| `.claude/gh/workflow/gates.md` | every machine gate: when it runs, what it checks | when you plan for a gate, run one, or fix one |

Always in force (details in those files):
- **At most three owner stops per change:** the plan review, the optional contract and domain
  review, and acceptance (the `bug` lane: the short plan review and acceptance; `chore`:
  acceptance only; the `large` lane adds an interim demo, which is not an approval). **The
  owner reviews code once, at acceptance.** **Facts decide, review only vetoes:** a change is
  ready only when the gates and tests that ran are green (a check that did not run is "not
  checked", not clean) and no proven must-fix is open.
- **Stage files** (`.claude/phase`, `.claude/change`, `.claude/fix-round`, …) change only through
  the shell, by the main agent, after the gate. A stage back into shape or design is written
  only by `python3 -I .claude/gh/scripts/gh_phase.py set <stage> --reason "<the owner's
  words>"`. A task is `[x]` only with gate evidence.
- **The path guard** (`.claude/hooks/guard_paths.py`) limits what each stage and agent may write
  and fails closed. If it blocks needed work, stop and tell the owner. Only the owner unlocks it: the main session runs
  `python3 -I .claude/gh/scripts/gh_guard.py unlock` only when the owner asked for it in their
  own words (quoted in `--reason`), never on its own initiative and never from a subagent.
- **Rulings.** A small call the agent makes without the owner (an ambiguity a sensible builder
  settles, a refused review finding) is one line in `<change>/notes/rulings.md`, listed at the
  plan review and on the acceptance card so the owner can overturn it. A call that changes
  behaviour, the contract, the plan, a threshold or the stack is never a ruling: ask. A clash
  with a lint or type rule found in build is a ruling, never a question about rule codes. So is
  a technical edit that keeps what is built and tested: a file added to a task's `Files:` line,
  a signature in `design.md` that no contract names, a task split in two.
- **Every subagent ends with a status:** `DONE`, `DONE_WITH_CONCERNS`, `NEEDS_CONTEXT` or
  `BLOCKED`; a reply that stops with work left undone is never `DONE`.
- Scope changes need the owner. `.claude/gh/vendor/` holds third-party skills unchanged; update
  them only by re-vendoring.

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
