# Shape: what and why (`/gh-shape`, gate G1)

Sources: `template/.claude/skills/gh-shape/SKILL.md`, `template/.claude/gh/WORKFLOW.md` §4,
`template/.claude/gh/owner-gate.md`, `template/.claude/gh/bootstrap.md`,
`template/.claude/gh/lanes.ini`.

```mermaid
flowchart TD
  A[/gh-shape/] --> P{stage}
  P -- init --> B[bootstrap.md: OpenSpec, components, profiles] --> I
  P -- idle --> N[name and scope, change, branch] --> I
  P -- shape --> R[resume from notes/interview.md] --> I
  P -- design / build / verify --> T15[T15: gh_phase.py set shape] --> I
  I[interview: grill-with-docs] --> S2[second pass: NFRs, technical edge cases]
  S2 --> L[lane and main context window]
  L --> W[proposal, acceptance, delta specs, glossary]
  W --> C[checks: validate, trace_check]
  C --> G1[G1 card]
  G1 -.background.-> PC[plan-checker, change name only]
  G1 -.background.-> PL[planner brief drafts]
  PC --> Q[owner questions added to the same round]
  Q --> OK{approved?}
  OK -- yes --> D[Status in acceptance.md, stage = design]
  OK -- changes --> W
```

## Input

- The task: the owner's words, or the task file named in `PROJECT.md` → *Task* (read-only).
- The stage in `.claude/phase`. The skill checks it first:
  - `init`: first run. It follows `gh/bootstrap.md` (OpenSpec, components, profiles), then starts.
  - `idle`: a new change.
  - `shape`: it resumes from `<change>/notes/interview.md`.
  - `design`, `build:*` or `verify`: going back (T15) through
    `gh_phase.py set shape --reason "<the owner's words>"`.

## Steps

All steps are done by the main session, except where an agent is named.

1. **Start (T2).** The agent proposes the scope and a name. The owner confirms. The OpenSpec CLI
   creates the change, and the change's branch is cut from the base (`WORKFLOW.md` §5).
2. **Interview** (§1). It uses `mattpocock:grill-with-docs` with `mattpocock:grilling` and
   `mattpocock:domain-modeling`. One question at a time, through `AskUserQuestion`. It asks the
   business edge cases of each requirement. After each round it writes question, answer and
   decision to `notes/interview.md`. Other notes go to `notes/task.md`, `notes/for-design.md`
   and `notes/adr-drafts.md`.
3. **Second pass** (§2). One batch of non-functional requirements and technical edge cases,
   each with a proposed value.
4. **Profile additions** (§2a). UI profiles: flows, screens, states and low-fi wireframes in
   `notes/wireframes/*.html`. Game: a short GDD in `notes/gdd.md`.
5. **Lane and window** (§3). The lane is asked first among the decisions, each option with its
   steps, approvals, time and fit, and a recommendation with the reason. The main session's
   context window (200k, 400k or 1m) is asked in the same call (`gh_models.py window main`).
6. **Write** (§4):
   - `proposal.md` with `## Ticket`, `## Lane`, `## Components`, `## Not needed`.
   - `acceptance.md`: 10–20 criteria `AC-n` grouped by what the user does, one line and an
     example each. Under each, its checks `AC-n.k`. `[x]` marks the mandatory ones. One line
     says how many technical checks the builder adds. `## Out of scope` lists what the change
     deliberately does not do, one line each, or `- none`.
   - Delta specs. Each scenario names its criterion (`Criterion: AC-n`). Each Purpose is at
     least 50 characters.
   - `openspec/glossary.md`, only when the domain has terms that needed settling.
7. **Check.** See below.
8. **G1 card.** Then, in the same message, two background agents:
   - `plan-checker` (no brief, only the change name) reads the same documents and checks
     that each criterion and its scenarios say the same thing. Not in lane Q.
   - `planner` (brief `drafts`) writes only `notes/drafts/design.md` and
     `notes/drafts/test-plan.md`. Lane Q gets the drafts too.
9. **Builder check answers.** The plan-checker's questions are sorted: answered by the
   documents, a minor one (a ruling in `notes/rulings.md`), or the owner's. The owner's go
   under `## Questions` in the same round. There is no separate round.
10. **After approval.** `Status: accepted by owner, <date>, G1` in `acceptance.md`, then
    `printf 'design\n' > .claude/phase` (T3). Drafts are discarded if the answer changed
    what they rest on.

## Checks and gates

- `openspec validate <change> --strict`.
- `trace_check.py ids` and `trace_check.py criteria`: no scenario without a criterion, no
  criterion without a scenario, a filled `## Out of scope`, no more scenarios than the lane's
  `scenario_budget`.
- No technology in specs.
- Every second-pass item is in the specs or in `## Not needed`.
- Every requirement has a scenario. No open questions.
- Gate **G1** (owner). Conditions in `WORKFLOW.md` §4, T3.

## Files produced

| File | Notes |
|---|---|
| `openspec/changes/<change>/proposal.md` | lane, components, not needed |
| `openspec/changes/<change>/acceptance.md` | criteria and checks; G1 `Status` |
| `openspec/changes/<change>/specs/<capability>/spec.md` | delta specs |
| `openspec/glossary.md` | only when needed |
| `openspec/changes/<change>/notes/{task,interview,for-design,adr-drafts}.md` | working notes |
| `openspec/changes/<change>/notes/wireframes/*.html`, `notes/gdd.md` | profile additions |
| `openspec/changes/<change>/notes/drafts/{design,test-plan}.md` | by `planner` |
| `openspec/changes/<change>/notes/rulings.md` | small calls |

All of these stay on this computer (`.git/info/exclude`), except `openspec/glossary.md`.

## What the owner sees

A card in the `owner-brief` style: the conclusion first, at most 5 bullets, about 15 lines
(`owner-gate.md` §1). It names the lane, the counts per user action, the NFRs, the risks, the
rulings, the line "UI E2E tests: on/off", and the decision on the mandatory marks.
Then the decisions come through `AskUserQuestion`, and the last question is
"Approve G1?" (`owner-gate.md` §0, §3). With channel `plannotator` the documents open in an
annotate session and decisions are `:::question` blocks (§2).

The criteria look like this (`skills/gh-shape/SKILL.md` §4):

```
## Refund a payment
- **AC-3** The payer gets the money back for a paid order. Example: paid 100.00, refund 40.00 → 60.00 still refundable.
  - [x] AC-3.1 a refund of the full amount returns everything
  - [x] AC-3.2 a refund above what is left is refused, nothing changes
  - [ ] AC-3.3 a refund of 0 is refused as invalid
  - 4 more technical checks for coverage, no decision needed.
```

An example card (illustrative, in the shape `owner-gate.md` §1 asks for):

```
Acceptance for add-refunds is ready for G1: approve or annotate.
- Lane M: full cycle, half a day to a day
- 12 criteria, 31 checks (18 mandatory): refund 5, history 4, limits 3
- Out of scope: refunds in a second currency (a later change)
- NFRs: refund visible within 2 s; amounts in minor units
- Rulings: 2 (notes/rulings.md)
- UI E2E tests: off (no UI component)
Decisions (asked next with AskUserQuestion):
- Mandatory marks: as proposed (recommended)
Builder check runs in the background; its questions join this round.
Files: openspec/changes/add-refunds/{acceptance,proposal}.md, specs/
```

## Going back

- From design, build or verify, a wrong or ambiguous requirement, criterion or check comes
  back here (T15): `gh_phase.py set shape --reason "…"`, fix `acceptance.md` and the delta
  specs, G1 again (`WORKFLOW.md` §4).
- A lane S bug that shows a spec gap moves the change to lane M through T15.
- To drop the change: `/gh-status cancel` (T17).

## Lanes

| Lane | Change in shape |
|---|---|
| S | no shape stage. `/gh-fix` writes `proposal.md` with `Lane: S` and goes to design (`guide/stages/fix.md`) |
| Q | `shape_rounds = 1` (one round of questions), `scenario_budget = 8`, `plan_checker = off` (no builder check). The drafts are still written |
| M | full interview, builder check on |
| L | full interview, builder check on; all verification stages proposed later |
