---
name: gh-design
description: Stage design - HOW the change is built, HOW it is checked and in what order. Part 1, architecture (the stack per component in the first change, domain model, interfaces with signatures, the topics of each touched component's profile - e.g. database schema, transactions and the OpenAPI contract for backend, design system and a clickable prototype for UI - observability, rollout, threats and ADRs), no gate of its own. Then, once per repository, the green skeleton. Part 2, the plan (the quality decisions - required tests, thresholds, mutation, security / autotests / load stages, TDD cycle - the test plan built from the approved checks, plan.md with order and parallel work, tasks derived from it, build mode). No stop on the way: one owner stop at the end, the plan review over one document, review.md; then, when chosen at the start, the contract and domain review. The first change's decisions become the project defaults.
disable-model-invocation: true
---

**First**, read `.claude/gh/workflow/stages.md` (stages, lanes, transitions, owner stops) and `.claude/gh/workflow/state.md` (state, guard, rulings, done gate); they are not in your context. `.claude/gh/workflow/gates.md` when a gate needs explaining.

Preconditions, by the current stage:
- `design` with an active change that shape handed over (its machine checks passed): part 1.
- `design:skeleton`: the skeleton is being built or checked — start `skeleton-builder` again
  with the brief "resume" (*Skeleton* below; it reads what is already built).
- `design:plan`: part 2.
- `build:*` (**T14**, the owner agreed to a change of the design):
  - an interface, the database schema or the contract must change → `python3 -I
    .claude/gh/scripts/gh_phase.py set design --reason "<the owner's words>"`, change only what is needed, then `design:plan` for what it touches,
    a short plan review of the changed part, then back to `build:scaffold`;
  - only the test plan, the work plan, a stage, a threshold or the TDD cycle → `python3 -I
    .claude/gh/scripts/gh_phase.py set design:plan --reason "<the owner's words>"`, a short plan review of the changed part, then back to `build:red`.
  Uncheck the tasks the change reopens.
- anything else: stop and say which stage we are in.

**Drafts from shape.** When shape left drafts (`notes/drafts/design.md`,
`notes/drafts/test-plan.md`; session start names them), start part 1 from the design draft:
check every line against `acceptance.md` and the specs, keep what holds, and write
`design.md` yourself; the test-plan draft goes to the `planner` in part 2. A draft that
disagrees with the criteria is deleted, not patched.

**No stop until the plan review.** Shape ended with the owner's "right?" and its machine
checks; design and planning run through. Ask the owner on the way only for a real trade-off:
the stack, a new library or tool (WORKFLOW.md rule 5), or a choice that blocks the rest with
no confident recommendation. Everything else is decided with a recommendation and shown at
the plan review.

**First, in part 1:** if shape left `notes/packs.md`, move its lines into `.claude/gh/PROJECT.md`
(*Rule packs* lines as code spans, *Security kits*, kit sources in *Approved stack*; each
section's format: `.claude/gh/project-guide.md`) and run
`python3 -I .claude/gh/scripts/gh_models.py apply`.

Read **the profile of every component the change touches**
(`.claude/gh/profiles/<profile>.md`), the rule packs listed in `.claude/gh/PROJECT.md` → *Rule packs* for those components (not in your context), the accepted proposal and delta
specs and `acceptance.md` (the criteria and the owner's mandatory checks), `notes/wireframes/` and `notes/gdd.md` when shape wrote them, `openspec/glossary.md`,
`notes/adr-drafts.md`, `notes/for-design.md` (technical points parked in shape — settle each one here), `openspec/architecture.md`, `openspec/security-model.md`,
`openspec/adr/`, `api/openapi.yaml`, the code the change touches, and the settings printed at
session start (owner, project defaults, skeleton). Use `mattpocock:codebase-design` as the
vocabulary for modules, interfaces, depth and seams (a reference, not a session). Write in the
documents language; code names, the contract and scenario IDs stay English. Get each
artifact's instructions with `openspec instructions <artifact> --change <name> --json`.

## Part 1 — architecture (no stop; its decisions go to the plan review)

The stack (topic 1) is chosen **first, with the owner, interactively**: everything after it is
written in the chosen language. Every other topic you work out yourself, with a
recommendation and the main alternative; skip what the change does not touch. Ask the owner
during the other topics only when a choice blocks the rest and you have no confident
recommendation (a new technology always counts). Everything else goes to the plan review.

1. **Stack** — only while the skeleton is not built (the first change, `Skeleton: not built
   yet` or `not adopted yet` at session start), or when the change needs a new technology. Write the options to
   `openspec/changes/<name>/notes/stack-options.md` as you go: for each slice a table (option,
   pros, cons, fit for this task — the NFRs, the domain, the existing code; maintenance —
   releases, licence, how common) and your recommendation with why. Show its path before the
   first question.
   - **Existing code:** find what is there (manifests, lock files, configs, CI) and show one
     table "slice → what is used → where seen". Ask only about the slices that are missing (no
     migrations tool, no metrics) or that break a rule, the same way as below. Keep what works:
     replacing a tool in an existing project is a change of its own.
   - **Round 1 — language and runtime.** One `AskUserQuestion` question; before it, two or
     three lines on what in the requirements drives the choice (load, money, team, the
     existing code). 2–4 languages, the pinned version in the label, each description the main
     plus and the main minus **for this task**; your recommendation first.
   - **Then one question per slice, up to 4 per call**, options only from the chosen
     language's ecosystem, 2–4 real alternatives each, description "+ … / − …" in one line,
     your recommendation first. The slices, in this order (skip what the service does not
     need and say why; a slice the framework already settles is shown, not asked): **the
     slices of the component's profile** (`.claude/gh/profiles/<profile>.md` → *Stack
     slices*; `backend`: HTTP framework, concurrency, database, data access, migrations, …,
     feature flags; `web`: framework, rendering, state, styling, component library, …). A
     change with several components runs language and slices per component; a shared
     contract tool is asked once.
   - Each answer is the owner's "yes" for that technology (WORKFLOW.md rule 5). After the last
     round: ADR `openspec/adr/0001-stack.md` (per slice: the choice, the alternatives
     considered, why; link `notes/stack-options.md`); the rows of *Approved stack* in
     `.claude/gh/PROJECT.md` (owner, date) are written right after the last answer: the answers
     are the owner's approval, and the skeleton is built from them before the plan review. Tools only some
     stages need (mutation, autotests, load) are proposed in part 2, when the stages are
     decided.
   - **Then start the skeleton at once, in the background** (only while it is not built): the
     `skeleton-builder` subagent with `run_in_background`, brief `ahead` (*Skeleton* below);
     the stage stays `design`, and the guard lets only that subagent write the skeleton's
     paths meanwhile. Go on with topics 2–7 while it builds; do not read its logs.
2. **Domain model** — entities, value objects, invariants (they become `INV-n` in
   `openspec/security-model.md` where they guard money, access or data).
3. **Domain interfaces** — ports and use cases with their **signatures** (names, parameter
   and result types, errors), in the code language.
4. **Profile topics** — for each touched component, the topics of its profile
   (*Design topics*): `backend` — the database schema (ER + DDL) **with its rationale**: why this shape,
   the alternatives of each real choice with pros and cons, what would change the choice
   (`profiles/backend.md` → *Why this schema*), transactions and
   concurrency (`## Concurrency`: lock order with the implicit FK and unique-index locks, every
   pair of operations checked for deadlock — *Transactions and concurrency* in the profile), the contract `api/openapi.yaml` (API first, linted by
   `make -f .claude/gh/gh.mk gate-contract`); `web` / `mobile` / `desktop` — the design system and
   tokens (read through a Figma MCP server when one is available), screens and navigation,
   **a clickable prototype** in `openspec/changes/<name>/notes/prototype/` with every state
   from the shape screen list, the contract operations the UI calls; `worker` — the message
   schemas, delivery and retry, scheduling; `game` — the core loop, scenes, the simulation
   step, save format; `smart-contract` — storage layout, access control, the ABI, upgrade and
   deploy. Every contract between components (WORKFLOW.md rule 7) is written here, before code
   on either side.
   **With an `llm-app/` pack enabled**, also `design.md` → `## LLM`, per feature that calls a
   model: the model and provider (exact version ID, the main alternative, the rough cost per
   request at the expected load, the provider's data terms); where the prompts live and how
   they are versioned; the untrusted inputs (a table: source, trust, what it may cause); the
   tools the model can call (a table: tool, rights, can it be undone, needs the user's
   confirmation); the limits (timeout, retries, token ceilings, rate per user, daily budget
   and its alert); the fallback (what the user sees on a failure, a timeout or a refusal);
   what is logged (metadata only, or masked text with a retention period); how it is tested
   (the fake model client, recorded answers, the injection fixture). The packs' rules are the
   checklist (`.claude/gh/rules/llm-app/`). The model choice and the fallback are one line
   each in the plan review.
5. **Observability** — from the observability requirements of the specs,
   `.claude/gh/rules/common/observability.md` (when enabled) and the profile's *Observability*: the log
   format and the fields of every line (time, level, request or job or session id,
   operation, outcome; never secrets or personal data), which events are logged at which
   level, the metrics (rate, errors and duration per endpoint, job or screen; the business
   counters the specs name), the spans when tracing is on, health (the endpoints, a heartbeat,
   or crash reporting for client apps). In an existing project extend what is there and name
   what is missing. One line per item in `design.md` → `## Observability`: the reviewer
   checks the code against it.
6. **Rollout and feature flags** — for every change, an explicit decision of the owner
   (`.claude/gh/rules/common/feature-flags.md`): does the new behaviour ship behind a flag? Recommend from the
   risk: yes for money movements, changes of existing behaviour, a new external dependency,
   anything you would want to switch off at night without a deploy; no for a new read-only
   endpoint or a fix. If the project has no flag tool yet and you recommend a flag, the
   question offers adding one (the profile's feature-flag slice). With a flag: its name, what
   it guards (the scenario IDs), the default (off), what the user sees when it is off, who
   turns it on, the rollout steps (internal → share → all; for store apps the release's
   staged rollout too), and the removal: the task or follow-up change that deletes the flag
   and the off path once rolled out. Without: one line why. Write `design.md` →
   `## Rollout and feature flags`.
7. **Threats and decisions** — the threat-model delta (trust boundaries, what an attacker can
   send; the profile's *Security*; when security is likely on, the design-time checklists of
   `.claude/gh/security-kits.md` → *At design time*: FIASSE/ASVS securability requirements, and
   with an LLM feature of two or more agents the MAESTRO threat model) and an ADR `openspec/adr/NNNN-title.md` for every
   significant decision (format:
   `.claude/gh/vendor/mattpocock/plugins/mattpocock/skills/domain-modeling/ADR-FORMAT.md` with
   our lines from `.claude/gh/adr-format.md`: every new ADR has `Status:`, `Covers:` (the code
   paths it is about, or `none`) and, when there is one, `Stale when:`; a decision that
   replaces an older ADR keeps the old file and sets its `Status: superseded by ADR-NNNN`;
   old ADRs without these lines are not migrated), including the
   drafts from shape that still stand, and any conflict between two enabled rule packs
   (precedence domain > profile > common; the ADR states both rules in its own words and the
   one we follow). **ADRs go to colleagues in the PR, so write them for the team:** "we"
   decided, and why, in the product's terms. Never the words of the workflow: no owner,
   agent, gate or stop name (plan review, acceptance, ...), rule pack, `RT:` ID, ruling, `suppressions.txt`, `.claude/`
   path or change folder (`make -f .claude/gh/gh.mk gate-traces` catches them). A lint exception
   says which rule, where, and why the code is right as it is. **With a
   `domain/fintech` or `domain/crypto` pack enabled, the first change writes the full threat
   model** in `openspec/security-model.md` (assets, trust boundaries, attackers, `INV-n`
   invariants, the mitigations), not only a delta.

Write `design.md` by component and layer with all of the above (signatures, the profile
topics — e.g. ER and DDL and the endpoint list, or screens and the prototype link — the threat
delta, ADR links); the living docs `openspec/architecture.md` and
`openspec/security-model.md` take the delta at release.

Check: `openspec validate <name> --strict`; the contract lints.

Then, without a gate (T4a):
- the skeleton is not built, or was built ahead and not yet checked → *Skeleton* below;
- else `printf 'design:plan\n' > .claude/phase`.

**Skeleton** (once per repository). Normally it was started ahead, right after the stack
(brief `ahead`: the change name, the guide, "the stage is design, do not write design.md").
When part 1 is done: wait for it if it still runs, apply the renames it reports in
`notes/skeleton-renames.md` to `design.md` (a name the linter rejects; built ahead it may not
write `design.md` itself, the guard refuses), then `printf 'design:skeleton\n' > .claude/phase`
and continue it (`SendMessage`) with the brief "check": the full `design.md` is written, run
the guide's checks again (the design's names against the linter included). Started only now
(adoption, or no background run): `printf 'design:skeleton\n' > .claude/phase`, then start
the `skeleton-builder` subagent. Brief it with paths, not content: the change name, the guide
(`.claude/gh/skeleton.md`, or `.claude/gh/adopt.md` when `project.kind` is `adopted`), and the
owner's answers it needs, if any. It hands back about 15 lines (status, "skeleton: green" with
the log folder, rulings, open questions; the full report in `docs/build/skeleton/report.md`);
do not read its logs unless a line is red. Ask its open questions (a new tool, a red
baseline) as the guide says, and continue it (`SendMessage`) with the answers. Then
`printf 'design:plan\n' > .claude/phase`. The main session builds the skeleton itself only
when the subagent cannot run (the guard allows both).

The design's decisions are shown at the plan review, with the plan (*Plan review* below). A
comment there that changes the design is applied as *After the owner's comments* says; one
that changes the layout or the commands reopens `design:skeleton` for that part.

## Part 2 — how it is checked, and the plan (ends at the plan review)

**Written by the `planner` subagent**, so the main session keeps its context for the gate.
Start it with the change name (paths, not content; name `notes/drafts/test-plan.md` when
shape left one, its starting point); it follows this section from *Quality
decisions* to *review.md*, writes `test-plan.md`, `plan.md` and `tasks.md`, runs `gate-plan`
and hands back about 15 lines (gate line, counts, the quality values with the looser ones
named, the decisions for the owner). When the lane has the builder check, that is the end of
its first pass: continue it after the check with what to fix and what goes to the owner, and
it assembles review.md. Without the check it assembles review.md in the same pass. The main session writes the plan itself only
when the subagent cannot run (the guard allows both).

### Quality decisions

All decisions about checking are made here, before any code. **First change** (the session
start says `built-in defaults`): propose each value from the project and its risk; the
values the lane and the start screen set (the rows `table --change <name>` marks as the lane's
starting value or `chosen at the start`, from `proposal.md` → `## Setup`) stay unless the risk
says otherwise.
**Later changes**: propose the project defaults (`python3 -I .claude/gh/scripts/gh_quality.py table
--change <name>`: the lane's starting values and the start screen's choices replace them,
e.g. the small lane starts with mutation 0 and no security, autotests or load; a fintech or crypto pack keeps security on; a change that
touches a `web`, `mobile` or `desktop` component starts with `stages.autotests = yes`, marked
`UI E2E`, unless its lane sets it or the owner turned it off with `project.ui_autotests`)
and change a value only for a reason this change gives. Write them into `test-plan.md` →
`## Quality decisions`, all nine rows, the reason in *Why*. The keys are the same for every
profile; **what each one means for a component is in its profile** (*Quality keys meaning*):
e.g. `stages.autotests` is E2E through the UI for `web`, `stages.load` is the performance
budgets for UI, game and smart-contract components. When the change touches several
components, *Why* names what the value means for each. When the stack's runner cannot write
a JUnit report (skeleton or adoption said so), the plan review asks the owner to accept that: the yes is
`- none: <reason>` under `## Test results`, and the acceptance card says "not checked" for test runs.

| Key | Values | What it decides |
|---|---|---|
| `tests.scope` | domain / all | unit tests required for the domain (business rules) only, other code covered by integration and autotests; or unit tests for every module |
| `tests.integration` | yes / no | integration tests of adapters (database, queues, HTTP clients) against the real dependency in Docker; yes when there is a database |
| `tests.coverage_domain` | % | line + branch coverage of the domain |
| `tests.coverage_other` | % | line coverage of the rest; 0 = not enforced (80 is usual with scope `all`) |
| `tests.mutation` | % | mutation score of the domain; finds tests that run code without checking it, costs minutes per run; 0 = off |
| `stages.security` | yes / no | the security review in build; yes for money, auth, personal data, input from outside — say which requirement or threat makes it yes |
| `stages.autotests` | yes / no | black-box tests of the running service through its API, or E2E through the UI for a UI component (on by default there: a test per scenario with a screenshot per step and runtime-health checks; a `no` is a note in the plan review); no for a library or CLI |
| `stages.load` | yes / no | load tests against several instances; yes only when an NFR has numbers to check |
| `process.tdd_cycle` | task / test | tests are always written first; **task**: all tests of a task, then the code; **test**: one test, then its code, then the next — strictest, catches code nobody asked for early, noticeably slower; the guard enforces it |

A value looser than the project default (lower threshold, a stage turned off, `test` → `task`)
is the owner's decision at the plan review: say it plainly there. `make -f .claude/gh/gh.mk gate-quality` prints
such values as notes. Stricter values need no special mention.

Recommendations that follow from the enabled packs:
- a `domain/fintech` or `domain/crypto` pack is enabled → `stages.security = yes`, always
  (`make -f .claude/gh/gh.mk gate-quality` fails otherwise);
- a `domain/fintech` pack → recommend `tests.mutation` 80 (money rules are where a surviving
  mutant costs most); a lower value is the owner's call, named in the plan review;
- an `llm-app/` pack → recommend `stages.security = yes` (untrusted text reaches the model)
  and, if not listed yet, the `llm` security kit; `no` is the owner's call, named in the plan review.
  No stage is forced;
- the `llm` kit or an `llm-app/` pack is on (and the lane has a design step) → ask the owner **separately**
  whether this change gets **security tests** (prompt-injection regression tests against the
  app started locally, `securitytest-writer`, `.claude/gh/security-kits.md` → *Security
  tests*). Off by default and never a lane's or the project's value: recommend yes only for a
  reason the change gives (a new input surface that reaches the model, a tool the model can
  call). Until the plan review the plan says `Decision: no — off by default, asked at the plan review`; the answer goes to `test-plan.md` → `## Security tests` as `Decision: yes — <the
  owner's words>` or `Decision: no — <the owner's words>`; `gate-plan` fails while it is
  missing, has no words, or says yes with no kit or pack on. Without the yes the guard refuses
  `securitytests/`;
- the property-based and invariant tests the domain packs require are planned like any other
  required test (below).

When a stage is turned on that needs a tool the stack does not have yet (a mutation tool, an
autotest runner, a load tool), propose it here (WORKFLOW.md rule 5) and add its `make` target
and *Approved stack* row after the plan review.

### Test plan and tasks

- `test-plan.md` — **built from `acceptance.md`**: one row per test, its first column the
  check it proves (`AC-n.k`) or `tech`, then the scenario ID, the test as it will be called
  (`<path>::<test name>`), the level, what is checked, why this level. Every mandatory check (`[x]`) gets a row with a scenario that names its
  criterion; the technical checks the criterion's last line counts get `tech` rows (domain
  branches, input parsing, the errors the owner left unmarked); every scenario has at least
  one row. When the mandatory checks alone would not reach the coverage threshold, add `tech`
  rows: the threshold is never lowered for it (WORKFLOW.md section 3). Then the
  minimal tests per scenario ID at the lowest level that proves it, the
  mandatory groups (integration tests only when `tests.integration = yes`; unit tests of every
  module when `tests.scope = all`; the contract tests that check every response against
  `api/openapi.yaml`), `## Quality decisions` (above), and `## Build mode` (start from
  `gh_quality.py get build.mode --change <name>`: the start screen's choice, else the lane's;
  waves — parallel build, on by default in the medium and large lanes — when the tasks touch
  different files, and every task then needs a `Files:` line; `trace_check.py waves` prints
  the waves for `plan.md`; tasks that all overlap → iteratively; at-once suits a small change
  with stable interfaces. A lane whose steps have `interim-demo` (large) shows the owner an
  interim demo after the first task, in waves after the first wave; it is not an approval). Observability gets rows too: every
  observability scenario of the specs by its ID, plus one test per `design.md` →
  `## Observability` item that a test can prove (a request's log line carries the request id;
  a rejected operation increments its error counter; no secret or personal field appears in
  any log line of the test run). Behind a flag, every guarded scenario is tested with the
  flag on, and one test proves the flag off keeps the old behaviour (or the answer
  `design.md` names); when the flag is removed, the off tests go with it.
- **Required tests of the enabled rule packs.** Every pack lists its tests with stable IDs
  under `## Required tests` (`RT:<pack-path>/<slug>`). Each enabled ID gets a line in
  `test-plan.md` → `## Required tests` that names the test proving it, as the test will be
  called (`` `RT:common/observability/request-id` → `tests/api/test_logging.py::test_log_lines_carry_the_request_id` ``,
  with its level), or a scenario ID when that scenario's tests prove it, or one line
  `RT:<id> — n/a: <reason>` when this change does not touch what it guards (e.g. no flag in
  this change). The ID stays in the plan: the test carries only its scenario ID (if any) and a
  name that says what it checks. `make -f .claude/gh/gh.mk gate-plan` runs
  `.claude/gh/scripts/trace_check.py required` and fails on a missing ID, a line that names no
  test, or an `n/a` without a reason; `gate-trace` later checks the named tests exist.
- **Per profile levels.** Each test is at a level the component's profile lists (*Test
  levels*): e.g. UI — component tests (with visual baselines once the screen is approved),
  visual regression at the breakpoints, accessibility checks (axe) per screen and state, E2E
  of each flow; game — simulation tests of the rules and a smoke build; smart-contract —
  unit, fuzz, invariant and fork tests, gas.
- **Property level (optional).** When a spec states an invariant of domain code (a total that
  never goes negative, a round trip that returns the input, an order that does not change the
  result), propose a `property` row for it: the test generates many inputs and checks the
  invariant on each, with the stack's property library (e.g. Hypothesis, fast-check, jqwik,
  proptest). It sits beside the example rows, never in place of them. A library not yet in
  *Approved stack* is a plan review decision (WORKFLOW.md rule 5); without the owner's yes the row
  stays an example-based test.
- `plan.md` — **the work plan the owner sees at the plan review**, in the documents language
  and plain words: one row per task in build order — the task number, what starts working
  after it (what a person can see or try), the tasks it waits for, what can run in parallel
  with it. No time estimates. Write it first; `tasks.md` is derived from it.
- `tasks.md` — the tasks of `plan.md`, the same numbers (`gate-plan` checks every task is in
  both), cut by the rules of mattpocock `to-tickets` (step 3 of
  `.claude/gh/vendor/mattpocock/reference/to-tickets/SKILL.md`; its tracker publishing is not
  used: `tasks.md` is the list). Cut the plan this way, so `plan.md` already has these tasks:
  - **Tracer bullets.** Each task is a vertical slice: a narrow but complete path through
    every layer it needs (schema, domain, API, UI, tests), not one layer of the whole feature.
  - **Verifiable alone.** Each task has a **Demo** line: what a person can see or run when
    the task is done, in one sentence, concrete (`Demo: POST /refunds for a paid order → 201,
    the balance goes back up by the amount`). A task you cannot demo is not a vertical slice:
    merge or re-cut it.
  - **Prefactoring first.** A change to existing code that makes the new work easy ("make the
    change easy, then make the easy change") is its own first task; its Demo is the old
    behaviour, still green.
  - **One fresh context window.** Each task is small enough for a fresh `test-writer` and a
    fresh `implementer` to hold the task, its tests and the code it touches. Bigger → split.
  - **Blocking edges.** `blocked by:` names only the tasks that really gate this one (it needs
    their code or their data), not the ones that come earlier by habit; `none` → it can start
    at once. These edges make the waves.
  - **Wide refactor, the exception.** One mechanical change that breaks many call sites at
    once (rename a column, retype a shared type) is not forced into a slice: expand (add the
    new form beside the old), then migrate the callers in batches (per package or folder),
    each blocked by the expand and green on its own, then contract (remove the old form),
    blocked by every batch. Batches that cannot be green alone are one task.

  Format:

  ```
  - [ ] N.M title — scenarios: …; tests: …; blocked by: …
    Demo: …
  ```

  The task's tests must fail before its code exists (RED); a planned test that would pass on
  the current code tests nothing new — drop it or say what it guards.

### Check

- `make -f .claude/gh/gh.mk gate-plan` passes (criteria and scenarios match both ways; every
  mandatory check has a test-plan row with its scenario; every scenario has a test-plan row
  and a task; no unknown IDs or checks; `plan.md` and `tasks.md` list the same tasks; every
  task has a `Demo:` line; the Quality decisions table is complete and valid; the security
  tests decision is recorded when the `llm` kit or an `llm-app/` pack is on; every required
  test of the enabled packs is planned or `n/a` with a reason; the contract lints; review.md,
  once assembled, is in order and not older than its sources).
- `openspec validate <name> --strict` passes; `openspec status --change <name> --json` shows
  every planning artifact done.

**Builder check, once, right before the plan review** (unless the lane turns it off:
`python3 -I .claude/gh/scripts/gh_quality.py lane get plan_checker` prints `off`; on in the
medium and large lanes, off in bug and small). Once the plan passes gate-plan, start
`plan-checker` with the brief `plan` and the change name, and wait for it. It reads the
criteria, the specs and the interview record, then design, test plan and plan, as the engineer
who must build from them. Sort what it reports (it marks each item as fixable from the
documents or for the owner), then hand the result to the `planner`. What the documents already settle is fixed in
the sources (a ruling in `notes/rulings.md`, one line each). What only the owner can answer
goes to the top of review.md, under `## Decisions waiting for you`, with your recommendation.
There is never a separate round of questions.

### review.md

`openspec/changes/<name>/review.md` is the one document of the plan review, in the documents
language. The `planner` **assembles it from the sources** (proposal, acceptance.md, the delta
specs, design.md, test-plan.md, plan.md, tasks.md, `notes/rulings.md`) after the builder
check. The sources stay the truth: a change goes to the source and review.md is assembled
again, never edited on its own. `trace_check.py review` (in gate-plan) fails when a source is
newer than review.md, when a section is missing or out of order, or when it holds the API
contract or the domain model (those belong to the contract and domain review, or stay in
`design.md`). The sections, in this order, with these headings:

1. `## Decisions waiting for you`: each with your recommendation and the main alternative.
   The builder check's owner questions come first, then values looser than the project
   default, the security tests question when asked, and new tools and libraries (rule 5).
   Write "none" when it is empty.
2. `## What and why`: a few lines from the proposal; the lane and the start screen's choices.
3. `## Acceptance criteria`: the criteria in plain words, the mandatory checks marked.
4. `## Test scenarios`: the scenarios in plain words (WHEN → THEN), grouped by criterion.
5. `## Stack`: in the first change, the stack as chosen (one line per slice) and "skeleton:
   green" with the log path; later, only what this change adds, or "no change".
6. `## How it is built`: the architecture as a mermaid diagram (components, layers, the calls
   between them), and what each touched profile adds. For a backend: the schema choices, one
   line each with the main alternative; the endpoint list with statuses; the `## Concurrency`
   table. For UI: the screen list with states, the **clickable prototype** to open, the token
   summary. Then observability, rollout (the flag or "no flag", and why), the design
   decisions with their ADR links, and the exceptions that `python3 -I
   .claude/gh/scripts/suppressions_diff.py added --change <name>` prints, or "no new
   exceptions".
7. `## Edge cases`: a table of case → how it is handled → the test that proves it.
8. `## Checks and thresholds`: the Quality decisions (scope, integration, coverage, mutation,
   the stages, the TDD cycle, the build mode). Mark each value looser than the project
   default (the default, the value, why). Give test counts per level, and how many prove the
   mandatory checks and how many are technical. List the required tests, and what the
   approved values will run: containers, tools to install, and the `make` targets that are
   still stubs (`gh_quality.py stubs --verify --change <name>`).
9. `## Tasks and waves`: one line per task in build order (`N.M what a person can see or
   try — blocked by … — parallel with …`), the waves, and which agent does what
   (test-writer, implementer, merger, the check agents). Ask the two `to-tickets` questions
   here as decisions only when you doubt them: is the granularity right, and are the
   blocking edges right.
10. `## Decided for you`: `acceptance.md` → `## Assumed for you` and the rulings, one line
    each, so the owner can overturn any of them.

The **bug lane** uses the short version: `## Decisions waiting for you`, `## Root cause`,
`## The fix`, `## The test`, `## Checks and thresholds`, `## Tasks`, `## Decided for you`.

### Plan review, the one main stop

Run gate-plan with review.md assembled, then show it to the owner as
`.claude/gh/owner-gate.md` says. In `terminal`: a short summary and the path, and the
decisions as `AskUserQuestion`, up to 4 per call, each with your recommendation. In
`plannotator`: an annotate session on review.md. The owner reads one document and answers
once: approve, or comments.

**After the owner's comments**, one agent applies them all: the `planner` (continue it, or
start a new one with the comments and the change name). A comment on the design or the
contract needs `python3 -I .claude/gh/scripts/gh_phase.py set design --reason "plan review
comments"` first; a comment on a criterion or a scenario needs `set shape --reason "plan
review comments"`. The agent edits the sources, then the stage goes back to `design:plan`.
Rerun gate-plan (and the builder check when the lane has it), assemble review.md again, and
tell the owner in a few lines what changed. Then build starts. There is no second approval,
unless a fix brought something new (a new library, a change of the contract, a looser
value): ask only about that.

After approval, write the final values into `## Quality decisions`, the security tests answer
into `## Security tests` (when asked), and `Status: accepted by owner, <date>, plan review`
into `## Status` of `plan.md`. **In the first change**, record them as the project defaults:
`python3 -I .claude/gh/scripts/gh_quality.py record --change <name>`. Later changes leave the
defaults alone unless the owner says "make it the default". Values equal to the lane's
starting values are left out, so a first change in the small lane does not make mutation 0
the project default.

### Contract and domain review (only when chosen at the start)

When `python3 -I .claude/gh/scripts/gh_quality.py get review.contract --change <name>` prints
`yes` (the start screen's choice; recommended when the change adds or changes a public API, or
business rules with money or access), run `python3 -I .claude/gh/scripts/gh_phase.py set
design --reason "contract and domain review"`. One agent finishes only the contract files in
`api/` (they pass `gate-contract`) and the domain model in `design.md`, and puts both in plain
words, with the files linked, into `openspec/changes/<name>/contract-review.md`. The owner
approves it or comments; comments are applied once, the same way. On approval,
`printf 'design:plan\n' > .claude/phase` and add `Status: accepted by owner, <date>, contract
review` to `## Status` of `plan.md`. Its edits left review.md older than `design.md` and
`plan.md`: assemble review.md again from the sources (it still holds no contract or domain
model section) and rerun gate-plan. The contract is written before any code on either side
(rule 7).

Then `printf 'build:scaffold\n' > .claude/phase` (refused while the contract review is on and
`contract-review.md` or its `Status` line is missing); the next command is `/gh-build`.
