# Design: how it is built (`/gh-design`, gate G2)

Sources: `template/.claude/skills/gh-design/SKILL.md`, `template/.claude/gh/WORKFLOW.md` §3
and §4, `template/.claude/gh/skeleton.md`, `template/.claude/gh/adopt.md`,
`template/.claude/gh/owner-gate.md`, `template/.claude/agents/planner.md`,
`template/.claude/agents/skeleton-builder.md`.

```mermaid
flowchart TD
  A[/gh-design/] --> P1[part 1: design.md from notes/drafts/design.md]
  P1 --> ST{first change or new technology?}
  ST -- yes --> STK[stack: language, then each slice] --> SK[skeleton-builder, brief ahead, background]
  ST -- no --> DM
  SK -.-> DM
  STK --> DM[domain model, interfaces, profile topics, observability, rollout, threats, ADRs]
  DM --> C1[validate --strict, contract lints]
  C1 --> T4a[T4a]
  T4a --> S{skeleton checked?}
  S -- no --> DS[design:skeleton: wait, apply renames, SendMessage check]
  DS --> T4s[T4s: skeleton green] --> P2
  S -- yes --> P2[design:plan: planner writes test-plan, plan, tasks]
  P2 --> GP[gate-plan, validate, openspec status]
  GP --> G2[G2 card]
  G2 -.background.-> PC[plan-checker brief plan]
  PC --> OK{approved?}
  OK -- yes --> B[Status in plan.md, record defaults, build:scaffold]
  OK -- design changes --> P1
  OK -- plan changes --> P2
```

## Input

- The G1-approved `acceptance.md`, `proposal.md` and delta specs.
- `notes/drafts/design.md` and `notes/drafts/test-plan.md` from shape, when still valid.
- `notes/packs.md`: the rule packs to enable. Part 1 moves them into `PROJECT.md` → *Rule packs*
  and runs `gh_models.py apply`.
- The profile of every component the change touches (`gh/profiles/<profile>.md`).
- The stage: `design` → part 1; `design:skeleton` → resume `skeleton-builder`; `design:plan`
  → part 2; `build:*` → going back (T14).

## Steps

### Part 1: design (stage `design`, main session)

`mattpocock:codebase-design` is the vocabulary. Each decision is written in `design.md` with a
recommendation and waits for G2. Topics in order:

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
   security kits' "At design time" methods (`gh/security-kits.md`).

Check, then T4a.

### Skeleton (stage `design:skeleton`, `skeleton-builder`)

Built once, while there is none (`gh/skeleton.md`). An existing repository is adopted instead
(`gh/adopt.md`). The main session waits for the background builder, applies
`notes/skeleton-renames.md`, sets `design:skeleton` and sends "check" with `SendMessage`. The
builder hands back about 15 lines; its report goes to `docs/build/skeleton/report.md`.
The test targets write a JUnit XML report into the folder gh.mk passes as `GH_JUNIT_DIR`;
the `junit` canary proves it. A runner that cannot write one is a G2 question.
After an adoption the G2 card offers `/gh-tour`, a guided tour of the adopted codebase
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
    owner accepts that at G2 with `- none: <reason>`, and the test runs are "not checked".
  - Optional level `property`: when a spec states an invariant of domain code, the planner
    adds a row that checks it on many generated inputs, beside the example rows. It uses the
    stack's property library. A library not yet approved is a G2 decision.
- `plan.md`, written first: what works after each task, the order, what runs in parallel, a
  rough time.
- `tasks.md`, from `plan.md`, by the `to-tickets` rules: tracer-bullet vertical slices, a
  `Demo:` line, prefactoring first, one fresh context window per task, blocking edges, and the
  expand / migrate / contract exception for a wide refactor. Format:
  `- [ ] N.M title — scenarios: …; tests: …; blocked by: …` and then `Demo: …`.

## Checks and gates

- Part 1: `openspec validate <change> --strict`; the contract lints (`gate-contract`).
- T4s (skeleton green): gh-selftest, lint, types, arch, test, gate-quality, gate-contract,
  gate-traces, gate-canary (each configured gate fails on its canary in a temporary worktree),
  `openspec validate --all --strict`. Logs in `docs/build/skeleton/`.
- Part 2: `make -f .claude/gh/gh.mk gate-plan`, `openspec validate --strict`,
  `openspec status`. See `guide/gates.md`.
- Gate **G2** (owner). One card over design and plan. Conditions in `WORKFLOW.md` §4, T4b.

## Files produced

| File | By |
|---|---|
| `openspec/changes/<change>/design.md` | main session |
| `openspec/adr/NNNN-*.md`, `api/openapi.yaml` | main session |
| `openspec/changes/<change>/notes/{stack-options,skeleton-renames}.md`, `notes/prototype/` | main session |
| `.claude/gh/paths.ini`, `.claude/gh/commands.mk`, layout, CI, `openspec/architecture.md`, `openspec/security-model.md` | `skeleton-builder` |
| `docs/build/skeleton/report.md` and logs | `skeleton-builder` |
| `openspec/changes/<change>/{test-plan,plan,tasks}.md` | `planner` |
| `.claude/gh/defaults.ini` (first change, `gh_quality.py record`) | main session |

## What the owner sees

During part 1, interactive questions with the recommendation first. At the end, one G2 card
with three blocks (`skills/gh-design/SKILL.md`):

- **Design**: signatures, profile topics, observability, rollout, stack, ADRs, and every
  exception the change added to `suppressions.txt`, one line each with its ADR
  (`suppressions_diff.py added`), so you see them without opening the ADRs.
- **Plan**: at most 12 tasks, test counts, the two `to-tickets` questions (granularity and
  blocking edges), the quality values with the looser ones named, security tests.
- **Infrastructure**: containers, tools, stubs (`gh_quality.py stubs --verify`), run time.

The example from `owner-gate.md`:

```
Plan for add-payments is ready for G2: approve or annotate.
- Skeleton: green (docs/build/skeleton/)
- Test plan: 14 scenarios → 11 domain, 2 integration, 1 autotest
- Stages: security yes, autotests yes, load no (no NFR in specs)
Decisions (asked next with AskUserQuestion):
- Mutation score of the domain: 60 % recommended
- Application coverage: 80 % recommended
- Build mode: iteratively recommended
Files: openspec/changes/add-payments/{design,test-plan,tasks}.md
```

`plan-checker` (brief `plan`) runs beside the card. Its owner questions join the same round.

After approval: `Status` in `plan.md`; in the first change `gh_quality.py record` writes the
project defaults; the stage becomes `build:scaffold`.

## Going back

- A G2 answer that changes a design decision goes back to `design`, then `design:plan`, and
  the card comes again with what changed (T4b). An answer that changes the layout or the
  commands reopens `design:skeleton`.
- From build (T14): an interface, the DB schema or the contract → `design`; only the test
  plan, work plan, a stage, a threshold or the TDD cycle → `design:plan`. G2 again for the
  changed part only. Written by `gh_phase.py set <stage> --reason "…"`.
- A wrong requirement → shape (T15).

## Lanes

| Lane | Change in design |
|---|---|
| S | `/gh-fix` writes a short `design.md` and a `test-plan.md` (perf: a guard test; defaults with autotests and load off; iteratively) and `tasks.md` with `FIX-n`. Gate is **G2s**, `Status` in `test-plan.md` (`guide/stages/fix.md`) |
| Q | starts with mutation 0, security, autotests and load off; build mode at-once; no builder check of the plan |
| M | full; build mode iteratively; UI E2E on for a UI component |
| L | full; build mode waves (every task names its `Files:`, the common work in a foundation task first; the G2 card shows the waves and their overlaps); security, autotests and load proposed yes |

A fintech or crypto pack keeps security on in every lane (`WORKFLOW.md` §4, *Lanes*).
