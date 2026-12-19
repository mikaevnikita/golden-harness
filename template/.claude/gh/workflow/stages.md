# Stages, lanes and transitions

Part of `.claude/gh/WORKFLOW.md`, read on demand. The `/gh-*` skills that move a change (`/gh-shape`, `/gh-design`, `/gh-build`, `/gh-verify`, `/gh-release`, `/gh-fix`, `/gh-chore`, `/gh-status`) read it at their start; a subagent reads it only when its brief says so. The transitions T1–T17 cited across the workflow are in *Transitions* below. Rules named by number (rule 5) and sections (§5) are those of `.claude/gh/WORKFLOW.md`, which is always loaded.

## Commands and owner stops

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

## Lanes (ceremony by size, chosen in shape, by `/gh-fix` or by `/gh-chore`)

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

## Transitions

"Owner stop" = an explicit approval or answer in the owner channel; "auto" = the orchestrator
checked the condition.

| # | From → to | Trigger | Condition |
|---|---|---|---|
| T1 | init → idle | first `/gh-shape` | languages, channel, the models preset and the agents' context windows in `defaults.ini` (asked by `/gh-setup`); OpenSpec >= 2.3 found or installed; `tdd-clean` schema valid (`openspec/config.yaml` is never changed) |
| T2 | idle → shape | `/gh-shape` (no arguments needed) | the owner says what they want; the agent proposes the scope, the name, the lane and the setup list, the owner confirms or toggles; change created by the OpenSpec CLI; its branch cut from the base (§5); `## Lane` and `## Setup` in `proposal.md`; the main session's context window asked in the same call (`gh_models.py window main`) |
| T3 | shape → design | auto, after the owner says the summary is right (not an approval) | `openspec validate <change> --strict`; `trace_check.py criteria` (no scenario without a criterion, no criterion without a scenario, a filled `## Out of scope`); `trace_check.py interview` (every decision of `notes/interview.md` names its criterion, check, scenario or `Not needed`, no question left open, every assumption with its reason); `spec_lint.py` (advisory); every requirement has a scenario; no technology in specs. A failed check is fixed in shape first |
| T4a | design → design:skeleton / design:plan | auto | `design.md` complete (first change: the stack chosen with the owner, rule 5); `openspec validate <change> --strict`; the contract lints. To `design:skeleton` while the skeleton is not checked green (none yet, or built ahead in `design` by `skeleton-builder`) |
| T4s | design:skeleton → design:plan | auto | skeleton green: gh-selftest (red = a workflow defect, `.claude/gh/skeleton.md` step 5), lint, types, arch, test, gate-quality, gate-contract, gate-traces, gate-canary (every configured gate catches its canary; `gate-plan` checks that the last full run passed against the current `commands.mk`), `openspec validate --all --strict`; logs in `docs/build/skeleton/` |
| T4b | design:plan → build:scaffold | **Plan review**: `review.md` (decisions waiting first, then what and why, criteria, scenarios, stack, how it is built, edge cases, checks and thresholds, tasks and waves, what the agent decided), looser-than-default values named | `make -f .claude/gh/gh.mk gate-plan` (with `trace_check.py review`); `plan-checker` ran once before it (unless the lane turns it off); `Status: accepted by owner, <date>, plan review` in `plan.md`; first change: `gh_quality.py record` writes the project defaults. The owner's comments: one agent updates the sources (back to `design` or `shape` through `gh_phase.py set`), gate-plan again, `review.md` again, a short "what I changed", then build; asked again only when the fix brings something new (a new library, a contract change) |
| T4c | design:plan → design → build:scaffold | **Contract and domain review**, when chosen in the setup | after the plan review: `gh_phase.py set design --reason "contract and domain review"`; one agent writes only the contract (`api/…`) and the domain model and sums them up in `contract-review.md`; the contract lints; `Status: accepted by owner, <date>, contract review` in `plan.md` (the guard refuses `build:scaffold` without it or without `contract-review.md`); `review.md` assembled again and gate-plan rerun; then `build:scaffold` |
| T5 | inside build:code | auto | scaffold once; RED: tests collect and fail on an assertion or the stub (refactor: `gate-guard`, the guard tests pass and are sealed); GREEN: gate-task green; waves: each wave merged in `build:merge`, then one gate-task on the merged result; `large` lane: the interim demo after the first task or wave |
| T6 | build:code → build:review | auto | all tasks `[x]`, gate-task green (waves: the last wave merged); `reviewer` (+ `ui-reviewer`) and security (if approved) start together |
| T7 | build:review → build:code | auto | review findings → tasks `R-n` and confirmed security findings → tasks `S-n`, in one fix round (one pass: the gates check the fixes, no second review; fintech/crypto pack: one `fix-check` of the `S-n` diff by `security-auditor`) |
| T8 | build:review → build:e2e / verify | auto | review and security closed (`gate-review` passed; each finding's outcome in the ledger): no proven must-fix left, or the `R-n` / `S-n` tasks `[x]` with a green gate, and `gate-security` passed; next = first approved of e2e, verify |
| T11 | build:e2e → verify | auto | approved writers done; autotests, load scenarios and security tests (if on) build and run |
| T12 | verify → release | auto | every check that ran is PASS; the release drafts in `docs/release/<change>/drafts/` (if written) go on to `/gh-release` |
| T13 | verify → build:code | auto, on findings | findings → `FIX-n` in a fix plan; fix round + 1; the fixes are checked by the gates (no second review); **at most 2 rounds**; the owner is asked only when a fix would change something approved (a criterion, the contract, a threshold) or 2 rounds did not fix it; the acceptance card shows "verify found N, fixed in K rounds" |
| T14 | build → design / design:plan | owner, on the agent's request | while the owner has not answered, only the task the question is about and the tasks behind it wait (`gh_wave.py wait`); the stage stays in build and the rest is built; after the answer, at a safe point (no wave running, the current task done): an interface, the DB schema or the contract → `design`, then `design:plan`; only the test plan, the work plan, a stage, a threshold or the TDD cycle → `design:plan`. When the edit does exactly what the owner chose on the card, the planner's edit, gate-plan and the plan-checker pass run without a second card, and the next owner card lists the change; a short plan review of the changed part only when the result differs from the choice (another behaviour, scope, contract or threshold) |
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

**One question, one answer.** When the owner has picked an option on a card, the work that
carries out exactly that option needs no second approval: a T14 replan, the plan-checker pass
and gate-plan run on, and the next owner card (the interim demo or acceptance) lists what
changed. A new card is shown only when the result differs from what the owner chose: another
behaviour, scope, contract or threshold.
