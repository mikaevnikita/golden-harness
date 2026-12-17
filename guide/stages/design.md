# Design: how it is built (`/gh-design`, the plan review)

Sources: `template/.claude/skills/gh-design/SKILL.md` with its on-demand parts `stack.md`
(choosing the stack) and `contract-review.md`, `template/.claude/gh/WORKFLOW.md` §3
and `template/.claude/gh/workflow/stages.md`, `template/.claude/gh/skeleton.md`, `template/.claude/gh/adopt.md`,
`template/.claude/gh/owner-gate.md`, `template/.claude/agents/planner.md`,
`template/.claude/agents/skeleton-builder.md`.

Design and planning run without a stop. Real trade-offs (the stack, a new library, rule 5)
are still asked as they come up. Everything else waits for one document, `review.md`, and one
stop: the **plan review**.

```mermaid
flowchart TD
  A[/gh-design/] --> P1[part 1: design.md]
  P1 --> ST{first change or new technology?}
  ST -- yes --> STK[stack: language, then each slice] --> SK[skeleton-builder, brief ahead, background]
  ST -- no --> DM
  SK -.-> DM
  STK --> DM[domain model, interfaces, profile topics, observability, rollout, threats, ADRs]
  DM --> CK[validate --strict, contract lints]
  CK --> T4a[T4a]
  T4a --> S{skeleton checked?}
  S -- no --> DS[design:skeleton: wait, apply renames, SendMessage check]
  DS --> T4s[T4s: skeleton green] --> P2
  S -- yes --> P2[design:plan: planner writes test-plan, plan, tasks]
  P2 --> PC[plan-checker once, if the lane has it]
  PC --> RV[review.md assembled from the sources]
  RV --> GP[gate-plan, validate, openspec status]
  GP --> PR[plan review]
  PR -- comments --> ED[one agent edits the sources, review.md again, gate-plan, what I changed]
  ED --> CR
  PR -- approved --> CR{contract and domain review chosen?}
  CR -- yes --> CD[agent writes only api/ and the domain model] --> CRS[contract and domain review] --> B
  CR -- no --> B[Status in plan.md, record defaults, build:scaffold]
```

## Input

- `acceptance.md`, `proposal.md` (with `## Lane` and `## Setup`) and the delta specs from shape.
- `notes/packs.md`: the rule packs to enable. Part 1 moves them into `PROJECT.md` → *Rule packs*
  and runs `gh_models.py apply`.
- The profile of every component the change touches: the section files its index
  `gh/profiles/<profile>.md` lists, only the ones the step needs.
- The stage: `design` → part 1; `design:skeleton` → resume `skeleton-builder`; `design:plan`
  → part 2; `build:*` → going back (T14).

## Steps

### Part 1: design (stage `design`, main session)

`mattpocock:codebase-design` is the vocabulary. Each decision is written in `design.md` with a
recommendation and waits for the plan review, unless it is a real trade-off asked at once. Topics in order:

1. **Stack.** Only in the first change or for a new technology (rule 5). Options in
   `notes/stack-options.md`. Round 1 is the language and runtime, then each slice of the
   profile, asked interactively. As soon as the stack is chosen, `skeleton-builder` starts in
   the background with brief `ahead` (rule 9).
2. **Domain model**, with invariants `INV-n`.
3. **Interfaces**, with signatures.
4. **Profile topics.** Backend: ER and DDL with the reason, `## Concurrency`, the contract
   `api/openapi.yaml`. UI: design system and a clickable prototype in `notes/prototype/`.
   Worker, game and smart-contract topics from their profiles. With an `llm-app` pack, an
   `## LLM` section.
5. **Observability.**
6. **Rollout and feature flags.**
7. **Threats and ADRs.** ADRs follow `ADR-FORMAT.md` plus `gh/adr-format.md` (`Status`,
   `Covers`, `Stale when`). With a fintech or crypto pack, the full threat model. The
   security kits' "At design time" methods (`gh/security-kits/threats.md`).

Check, then T4a.

### Skeleton (stage `design:skeleton`, `skeleton-builder`)

Built once, while there is none (`gh/skeleton.md`). An existing repository is adopted instead
(`gh/adopt.md`). The main session waits for the background builder, applies
`notes/skeleton-renames.md`, sets `design:skeleton` and sends "check" with `SendMessage`. The
builder hands back about 15 lines; its report goes to `docs/build/skeleton/report.md`.
The test targets write a JUnit XML report into the folder gh.mk passes as `GH_JUNIT_DIR`;
the `junit` canary proves it. A runner that cannot write one is a plan review decision.
After an adoption the plan review offers `/gh-tour`, a guided tour of the adopted codebase
(`stages/other-commands.md`).

### Part 2: plan (stage `design:plan`, `planner`)

`planner` writes the three files and hands back about 15 lines. The main session asks the
decisions.

- `test-plan.md`:
  - `## Quality decisions`, nine keys: `tests.scope`, `tests.integration`,
    `tests.coverage_domain`, `tests.coverage_other`, `tests.mutation`, `stages.security`,
    `stages.autotests`, `stages.load`, `process.tdd_cycle`.
  - With fintech or crypto, security is yes. With fintech, mutation 80 is recommended. With
    `llm-app`, security yes and the `llm` kit are recommended.
  - `## Security tests`: a separate question, only with the `llm` kit or an `llm-app/` pack:
    `Decision: yes|no — <owner's words>`.
  - One row per test, from `acceptance.md`: the check (`AC-n.k` or `tech`), the scenario, the
    test (`<path>::<test name>`), the level. `RT:` required tests of the enabled packs, each
    naming its test. The build mode.
  - `## Test results`: empty, unless the stack's runner cannot write a JUnit report. Then the
    owner accepts that at the plan review with `- none: <reason>`, and the test runs are "not checked".
  - Optional level `property`: when a spec states an invariant of domain code, the planner
    adds a row that checks it on many generated inputs, beside the example rows. It uses the
    stack's property library. A library not yet approved is asked as a trade-off.
- `plan.md`, written first: what works after each task, the order, what runs in parallel, a
  rough size in tasks.
- `tasks.md`, from `plan.md`, by the `to-tickets` rules: tracer-bullet vertical slices, a
  `Demo:` line, prefactoring first, one fresh context window per task, blocking edges, and the
  expand / migrate / contract exception for a wide refactor. Format:
  `- [ ] N.M title — scenarios: …; tests: …; blocked by: …` and then `Demo: …`.
- Every test-plan row names its test as `<path>::<test name>` in the `Test` column
  (`gate-trace` reads it).
- In medium and large the planner proposes waves when tasks do not overlap (build mode
  `waves`, every task names its `Files:`, the common work in a foundation task first).

### Builder check (`plan-checker`, once)

In medium and large (`plan_checker = on`) `plan-checker` runs once, right before the plan
review, over the whole set of documents. What the documents can settle, the agent fixes.
What needs you goes to the top of `review.md`, under *Decisions waiting for you*.

### review.md

One document, `openspec/changes/<change>/review.md`, assembled from the sources. The sources
stay the truth: an edit goes to them and `review.md` is assembled again. Sections, in order:

1. Decisions waiting for you (each with a recommendation)
2. What and why
3. Acceptance criteria, in plain words
4. Test scenarios, in plain words
5. Stack
6. How it is built (architecture, a mermaid diagram)
7. Edge cases → handling → test
8. Checks and thresholds
9. Tasks and waves, and which agent does what
10. Decided for you (`## Assumed for you`, rulings)

The API contract and the domain model are not in it. `trace_check.py review` (inside
`gate-plan`) checks the order, that no contract or domain section is there, and that no
source is newer than `review.md`.

## Checks and gates

- Part 1: `openspec validate <change> --strict`; the contract lints (`gate-contract`).
- T4s (skeleton green): gh-selftest, lint, types, arch, test, gate-quality, gate-contract,
  gate-traces, gate-canary (each configured gate fails on its canary in a temporary worktree),
  `openspec validate --all --strict`. Logs in `docs/build/skeleton/`.
- Part 2: `make -f .claude/gh/gh.mk gate-plan`, `openspec validate --strict`,
  `openspec status`. See `guide/gates.md`.
- `trace_check.py review` inside `gate-plan`: `review.md` in order and up to date.
- The **plan review** (owner). Conditions in `workflow/stages.md`, T4b.

## Files produced

| File | By |
|---|---|
| `openspec/changes/<change>/design.md` | main session |
| `openspec/adr/NNNN-*.md`, `api/openapi.yaml` | main session |
| `openspec/changes/<change>/notes/{stack-options,skeleton-renames}.md`, `notes/prototype/` | main session |
| `.claude/gh/paths.ini`, `.claude/gh/commands.mk`, layout, CI, `openspec/architecture.md`, `openspec/security-model.md` | `skeleton-builder` |
| `docs/build/skeleton/report.md` and logs | `skeleton-builder` |
| `openspec/changes/<change>/{test-plan,plan,tasks}.md` | `planner` |
| `openspec/changes/<change>/review.md` | assembled from the sources |
| `openspec/changes/<change>/contract-review.md` | only when the contract and domain review was chosen |
| `.claude/gh/defaults.ini` (first change, `gh_quality.py record`) | main session |

## What the owner sees

During part 1, only the real trade-offs, with the recommendation first. Then one stop, the
**plan review**: `review.md` with a short chat card that points to it. The card names the
decisions waiting for you, the exceptions the change added to `suppressions.txt` (one line
each with its ADR, `suppressions_diff.py added`), the looser-than-default values, and the
infrastructure (containers, tools, stubs from `gh_quality.py stubs --verify`).

```
Plan review for add-payments: openspec/changes/add-payments/review.md
- 14 scenarios, 6 tasks in 2 waves; skeleton green
- Checks: security yes, autotests yes, load no (no NFR in specs)
Decisions waiting for you (top of review.md):
- Mutation score of the domain: 60 % recommended
- Refund window: 30 days recommended
Comment on any section, or approve.
```

After your comments **one agent** updates the sources and the plan, `review.md` is assembled
again, `gate-plan` reruns (and plan-checker when the lane has it), and the chat gets a short
"what I changed". Build starts then. There is no second approval, unless the fix brings
something new (a new library, a contract change).

On approval: `Status: accepted by owner, <date>, plan review` in `plan.md`; in the first
change `gh_quality.py record` writes the project defaults.

**Contract and domain review** (only when chosen at the start; `review.contract = yes` in
`## Setup`). After the plan review the stage goes back to `design`
(`gh_phase.py set design --reason "contract and domain review"`). An agent writes only the
API contract (`api/…`) and the domain model and puts them in `contract-review.md`. On
approval `Status: accepted by owner, <date>, contract review` goes in `plan.md`, `review.md`
is assembled again (the edits made it older than its sources) and `gate-plan` reruns, then
build starts with `build:scaffold`. `gh_phase.py` and the guard refuse `build:scaffold` while
`contract-review.md` or its `Status` line is missing. Rule 7 (contract first) holds.

## Going back

- A plan review comment that changes a design decision goes back to `design`
  (`gh_phase.py set design --reason "plan review comments"`), then `design:plan` (T4b). A
  comment that changes the layout or the commands reopens `design:skeleton`.
- From build (T14): an interface, the DB schema or the contract → `design`; only the test
  plan, work plan, a stage, a threshold or the TDD cycle → `design:plan`. The plan review again
  for the changed part only. Written by `gh_phase.py set <stage> --reason "…"`.
- A wrong requirement → shape (T15).

## Lanes

| Lane | Change in design |
|---|---|
| bug | `/gh-fix` writes a short `design.md`, a `test-plan.md` (perf: a guard test; refactor: the guard tests; autotests and load off; iteratively) and `tasks.md` with `FIX-n`. The plan review is the short version; `Status` in `test-plan.md` (`guide/stages/fix.md`) |
| small | starts with mutation 0, security, autotests and load off; build mode at-once; no plan-checker |
| medium | full; build mode waves when tasks do not overlap; plan-checker once; UI E2E on for a UI component |
| large | full; build mode waves (the plan review shows the waves and their overlaps); security, autotests and load proposed yes |

A fintech or crypto pack keeps security on in every lane (`workflow/stages.md`, *Lanes*).
