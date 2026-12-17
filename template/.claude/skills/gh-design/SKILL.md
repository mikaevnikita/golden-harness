---
name: gh-design
description: Stage design - HOW the change is built, HOW it is checked and in what order. Part 1, architecture (the stack per component in the first change, domain model, interfaces with signatures, the topics of each touched component's profile - e.g. database schema, transactions and the OpenAPI contract for backend, design system and a clickable prototype for UI - observability, rollout, threats and ADRs), no gate of its own. Then, once per repository, the green skeleton. Part 2, the plan (the quality decisions - required tests, thresholds, mutation, security / autotests / load stages, TDD cycle - the test plan built from the approved checks, plan.md with order, parallel work and time, tasks derived from it, build mode). One approval for both, G2; the first change's decisions become the project defaults.
disable-model-invocation: true
---

Preconditions, by the current stage:
- `design` with an active change whose `acceptance.md` is accepted (G1): part 1.
- `design:skeleton`: the skeleton is being built or checked — start `skeleton-builder` again
  with the brief "resume" (*Skeleton* below; it reads what is already built).
- `design:plan`: part 2.
- `build:*` (**T14**, the owner agreed to a change of the design):
  - an interface, the database schema or the contract must change → `python3 -I
    .claude/gh/scripts/gh_phase.py set design --reason "<the owner's words>"`, change only what is needed, then `design:plan` for what it touches, G2
    for the changed part, then back to `build:scaffold`;
  - only the test plan, the work plan, a stage, a threshold or the TDD cycle → `python3 -I
    .claude/gh/scripts/gh_phase.py set design:plan --reason "<the owner's words>"`, G2 for the changed part, then back to `build:red`.
  Uncheck the tasks the change reopens.
- anything else: stop and say which stage we are in.

**Drafts from shape.** `/gh-shape` started a draft of part 1 and of the test plan while the
owner read G1 (`notes/drafts/design.md`, `notes/drafts/test-plan.md`; session start names
them). Start part 1 from the design draft: check every line against the approved
`acceptance.md` and specs, keep what holds, and write `design.md` yourself; the test-plan
draft goes to the `planner` in part 2. A draft whose basis G1 changed was already discarded;
if one still disagrees with the approved checks, delete it rather than patch it.

**First, in part 1:** if shape left `notes/packs.md`, move its lines into `.claude/gh/PROJECT.md`
(*Rule packs* import lines, *Security kits*, kit sources in *Approved stack*) and run
`python3 -I .claude/gh/scripts/gh_models.py apply`.

Read `WORKFLOW.md`, `.claude/gh/PROJECT.md`, **the profile of every component the change touches**
(`.claude/gh/profiles/<profile>.md`), the enabled rule packs, the accepted proposal and delta
specs and `acceptance.md` (the criteria and the owner's mandatory checks), `notes/wireframes/` and `notes/gdd.md` when shape wrote them, `openspec/glossary.md`,
`notes/adr-drafts.md`, `notes/for-design.md` (technical points parked in shape — settle each one here), `openspec/architecture.md`, `openspec/security-model.md`,
`openspec/adr/`, `api/openapi.yaml`, the code the change touches, and the settings printed at
session start (owner, project defaults, skeleton). Use `mattpocock:codebase-design` as the
vocabulary for modules, interfaces, depth and seams (a reference, not a session). Write in the
documents language; code names, the contract and scenario IDs stay English. Get each
artifact's instructions with `openspec instructions <artifact> --change <name> --json`.

## Part 1 — architecture (no gate of its own; its decisions go to G2)

The stack (topic 1) is chosen **first, with the owner, interactively**: everything after it is
written in the chosen language. Every other topic you work out yourself, with a
recommendation and the main alternative; skip what the change does not touch. Ask the owner
during the other topics only when a choice blocks the rest and you have no confident
recommendation (a new technology always counts). Everything else goes to the G2 card.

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
     are the owner's approval, and the skeleton is built from them before G2. Tools only some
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
   each on the G2 card.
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
   agent, gate (G1, G2, ...), rule pack, `RT:` ID, ruling, `suppressions.txt`, `.claude/`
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

The design's decisions are asked at G2, with the plan (*G2* below). A G2 answer that changes
the design → `printf 'design\n' > .claude/phase`, change only that part (and its ADR), back
to `design:plan`, adjust the plan, then the card again with only what changed; an answer that
changes the layout or the commands reopens `design:skeleton` for that part.

## Part 2 — how it is checked, and the plan (ends at G2)

**Written by the `planner` subagent**, so the main session keeps its context for the gate.
Start it with the change name (paths, not content; name `notes/drafts/test-plan.md` when
shape left one, its starting point); it follows this section from *Quality
decisions* to *Check, then G2*, writes `test-plan.md`, `plan.md` and `tasks.md`, runs
`gate-plan` and hands back about 15 lines (gate line, counts, the quality values with the
looser ones named, the decisions for the owner). Build the G2 card from that summary and
`plan.md`; read `test-plan.md` only in parts, for what the card needs. The main session writes
the plan itself only when the subagent cannot run (the guard allows both).

### Quality decisions

All decisions about checking are made here, before any code. **First change** (the session
start says `built-in defaults`): propose each value from the project and its risk; the
values the lane starts with (the rows `table --change <name>` marks `lane <X> starting value`)
stay unless the risk says otherwise.
**Later changes**: propose the project defaults (`python3 -I .claude/gh/scripts/gh_quality.py table
--change <name>`: the lane's starting values replace them, e.g. lane Q starts with mutation 0
and no security, autotests or load; a fintech or crypto pack keeps security on; a change that
touches a `web`, `mobile` or `desktop` component starts with `stages.autotests = yes`, marked
`UI E2E`, unless its lane sets it or the owner turned it off with `project.ui_autotests`)
and change a value only for a reason this change gives. Write them into `test-plan.md` →
`## Quality decisions`, all nine rows, the reason in *Why*. The keys are the same for every
profile; **what each one means for a component is in its profile** (*Quality keys meaning*):
e.g. `stages.autotests` is E2E through the UI for `web`, `stages.load` is the performance
budgets for UI, game and smart-contract components. When the change touches several
components, *Why* names what the value means for each. When the stack's runner cannot write
a JUnit report (skeleton or adoption said so), G2 asks the owner to accept that: the yes is
`- none: <reason>` under `## Test results`, and the cards say "not checked" for test runs.

| Key | Values | What it decides |
|---|---|---|
| `tests.scope` | domain / all | unit tests required for the domain (business rules) only, other code covered by integration and autotests; or unit tests for every module |
| `tests.integration` | yes / no | integration tests of adapters (database, queues, HTTP clients) against the real dependency in Docker; yes when there is a database |
| `tests.coverage_domain` | % | line + branch coverage of the domain |
| `tests.coverage_other` | % | line coverage of the rest; 0 = not enforced (80 is usual with scope `all`) |
| `tests.mutation` | % | mutation score of the domain; finds tests that run code without checking it, costs minutes per run; 0 = off |
| `stages.security` | yes / no | the security review in build; yes for money, auth, personal data, input from outside — say which requirement or threat makes it yes |
| `stages.autotests` | yes / no | black-box tests of the running service through its API, or E2E through the UI for a UI component (on by default there: a test per scenario with a screenshot per step and runtime-health checks; a `no` is a note on the G2 card); no for a library or CLI |
| `stages.load` | yes / no | load tests against several instances; yes only when an NFR has numbers to check |
| `process.tdd_cycle` | task / test | tests are always written first; **task**: all tests of a task, then the code; **test**: one test, then its code, then the next — strictest, catches code nobody asked for early, noticeably slower; the guard enforces it |

A value looser than the project default (lower threshold, a stage turned off, `test` → `task`)
is the owner's decision at G2: say it plainly on the card. `make -f .claude/gh/gh.mk gate-quality` prints
such values as notes. Stricter values need no special mention.

Recommendations that follow from the enabled packs:
- a `domain/fintech` or `domain/crypto` pack is enabled → `stages.security = yes`, always
  (`make -f .claude/gh/gh.mk gate-quality` fails otherwise);
- a `domain/fintech` pack → recommend `tests.mutation` 80 (money rules are where a surviving
  mutant costs most); a lower value is the owner's call, named on the card;
- an `llm-app/` pack → recommend `stages.security = yes` (untrusted text reaches the model)
  and, if not listed yet, the `llm` security kit; `no` is the owner's call, named on the card.
  No stage is forced;
- the `llm` kit or an `llm-app/` pack is on (and the lane has G2) → ask the owner **separately**
  whether this change gets **security tests** (prompt-injection regression tests against the
  app started locally, `securitytest-writer`, `.claude/gh/security-kits.md` → *Security
  tests*). Off by default and never a lane's or the project's value: recommend yes only for a
  reason the change gives (a new input surface that reaches the model, a tool the model can
  call). Before G2 the plan says `Decision: no — off by default, asked at G2`; the answer goes to `test-plan.md` → `## Security tests` as `Decision: yes — <the
  owner's words>` or `Decision: no — <the owner's words>`; `gate-plan` fails while it is
  missing, has no words, or says yes with no kit or pack on. Without the yes the guard refuses
  `securitytests/`;
- the property-based and invariant tests the domain packs require are planned like any other
  required test (below).

When a stage is turned on that needs a tool the stack does not have yet (a mutation tool, an
autotest runner, a load tool), propose it here (WORKFLOW.md rule 5) and add its `make` target
and *Approved stack* row after G2.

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
  `api/openapi.yaml`), `## Quality decisions` (above), and `## Build mode` (recommend
  iteratively — always for a lane whose steps have `C1` (`lane get steps`; lane L), which then gets checkpoint C1 after the first task (in waves: after the first wave); at-once
  suits a small change with stable interfaces; waves suits many tasks that touch different
  files — lane L starts with it, `lane get build_mode` — and needs a `Files:` line on every
  task; `trace_check.py waves` prints the waves for `plan.md`). Observability gets rows too: every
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
  *Approved stack* is a G2 decision (WORKFLOW.md rule 5); without the owner's yes the row
  stays an example-based test.
- `plan.md` — **the work plan the owner approves at G2**, in the documents language and plain
  words: one row per task in build order — the task number, what starts working after it
  (what a person can see or try), the tasks it waits for, what can run in parallel with it, a
  rough time — then the rough total. Write it first; `tasks.md` is derived from it.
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

### Check, then G2

- `make -f .claude/gh/gh.mk gate-plan` passes (criteria and scenarios match both ways; every
  mandatory check has a test-plan row with its scenario; every scenario has a test-plan row
  and a task; no unknown IDs or checks; `plan.md` and `tasks.md` list the same tasks; every
  task has a `Demo:` line; the Quality decisions table is complete and valid; the security
  tests decision is recorded when the `llm` kit or an `llm-app/` pack is on; every required
  test of the enabled packs is planned or `n/a` with a reason; the contract lints).
- `openspec validate <name> --strict` passes; `openspec status --change <name> --json` shows
  every planning artifact done.

**G2** — one card over design and plan, in separate blocks, the decisions asked per
`.claude/gh/owner-gate.md` (`AskUserQuestion` in `terminal`, up to 4 per call; `:::question`
blocks in `plan.md` and `design.md` in `plannotator`), each with your recommendation:

1. **Design**: the signatures of the domain interfaces; what each touched profile adds
   (*Design topics*: `backend` — the ER diagram with one line per schema choice (chosen, the
   main alternative, why), the endpoint list with method, path, success and error statuses,
   and the `## Concurrency` table (one line per operation: locks in order, implicit locks, the
   pairs checked); UI — the screen list with states, the **clickable prototype** to open or
   annotate (in `plannotator` an annotate session on the prototype or the running localhost
   app; in `terminal` the start command and the URL), the token summary; …); observability
   (log fields, metrics, spans — one line each); rollout (the flag or "no flag", why); in the
   first change the stack as chosen (one line per slice) and "skeleton: green" with the log
   paths; the design decisions, one line each (the recommendation, the ADR link); the
   **exceptions**: every line `python3 -I .claude/gh/scripts/suppressions_diff.py added
   --change <name>` prints (a lint, type, coverage, mutation or scanner exception the change
   added to `.claude/gh/suppressions.txt`), one line each with its ADR, or "no new exceptions".
2. **Plan**: `plan.md` as a short list, one line per task in build order, in plain words
   (`N.M what it delivers, what a person can see or try — blocked by … — parallel with … —
   ~time`; more than 12 tasks → the first 12 and "+K more in `plan.md`"), the total time;
   test counts per level, and how many tests prove the owner's mandatory checks and how many
   are technical; the decisions: the two questions of `to-tickets` — **is the granularity
   right?** (right / too coarse: split … / too fine: merge … / move a task out of this
   change) and **are the blocking edges right?** (each task waits only for the tasks that
   really gate it: right / change …) — any answer but "right": the `planner` fixes `plan.md`
   and `tasks.md` and reruns `gate-plan`; show the list again; required tests (scope, integration), thresholds (coverage, mutation), the stages
   (security, autotests, load — each yes/no with the reason from the requirements), the TDD
   cycle, the build mode; with the `llm` kit or an `llm-app/` pack on, **security tests**
   (yes/no) as its own question, never folded into the stages; every value looser than the project default marked as such (what
   the default says, what you propose, why), and with a fintech or crypto pack every value
   below the built-in default (the `note:` lines of `gate-quality`); new tools for the stages.
3. **Infrastructure**: everything the approved values will run, so nothing surprises the
   owner in build: containers and images (database, broker, the service for autotests, the
   load topology), tools to install (mutation, autotest runner, load tool, browsers,
   emulators), each `make` target still a stub that a stage needs (`gh_quality.py stubs
   --verify --change <name>`) and who fills it, rough run time of the heavy checks (mutation,
   load).

The main document is `plan.md`; `design.md`, the new ADRs, the contract files, the prototype
and `test-plan.md` are behind it (`tasks.md` follows from `plan.md`). Send the card and the
documents first.

**Builder check of the plan, beside G2** (unless the change's lane turns it off: `python3 -I
.claude/gh/scripts/gh_quality.py lane get plan_checker` prints `off`): right after
the card is sent, start `plan-checker` in the background with the brief `plan` and the change
name. It reads design, test plan and plan as the builder and checks that every mandatory check
can be tested where the plan puts it (a function, an endpoint, a screen state at the planned
level). Sort its questions as in `/gh-shape` (answered, a ruling, the owner's); the owner's
join the same G2 round as decisions of the gate (`## Questions` in `plan.md`, or the
`AskUserQuestion` of the approval in `terminal`), never a separate round.

After approval: write the answers in (continue the `planner` with them, or a new one with
the answers and the change name), the final values into `## Quality decisions`, the security
tests answer into `## Security tests` (when asked),
`Status: accepted by owner, <date>, G2` in `## Status` of `plan.md`; **in the first change**
record them as the project defaults:
`python3 -I .claude/gh/scripts/gh_quality.py record --change <name>` (later changes leave the defaults
alone unless the owner says "make it the default"; values equal to the lane's starting values
are left out, so a first change in lane Q does not make mutation 0 the project default). Then `printf 'build:scaffold\n' >
.claude/phase`, next command `/gh-build`.
