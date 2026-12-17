# Shape: what and why (`/gh-shape`, gate G1)

Sources: `template/.claude/skills/gh-shape/SKILL.md`, `template/.claude/gh/WORKFLOW.md` §4,
`template/.claude/gh/owner-gate.md`, `template/.claude/gh/bootstrap.md`,
`template/.claude/gh/lanes.ini`.

```mermaid
flowchart TD
  A[/gh-shape/] --> P{stage}
  P -- init --> B[bootstrap.md: OpenSpec, components, profiles] --> I
  P -- idle --> N[name and scope, change, branch]
  P -- shape --> R[resume from notes/interview.md] --> I
  P -- design / build / verify --> T15[T15: gh_phase.py set shape] --> I
  N --> L[lane and main context window] --> I
  I[interview: grill-with-docs method, read from vendor] --> S2[second pass: packs, NFRs, technical edge cases, profile]
  S2 --> CF{tree empty and owner confirms, or lane cap}
  CF --> W[proposal, acceptance with Assumed for you, delta specs, glossary]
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
2. **Lane and window** (Start step 5, §3), before the interview, because the lane sets how
   deep shape goes. Each lane option comes with its steps, approvals, time and fit, and a
   recommendation with the reason. The main session's context window (200k, 400k or 1m) is
   asked in the same call (`gh_models.py window main`).
3. **Interview** (§1). Before the first question the agent reads the vendored method with the
   Read tool: `grill-with-docs`, `grilling` and `domain-modeling` under
   `.claude/gh/vendor/mattpocock/plugins/mattpocock/skills/` (Read, not the Skill tool:
   `grill-with-docs` cannot be invoked by the model, and the plugin may not be loaded). It
   works a design tree whose roots are the business entities and their lifecycles, in rounds:
   each round is the questions whose premises are decided, sent as `AskUserQuestion` calls of
   up to 4 with a recommendation each (instead of `grilling`'s numbered list); follow-ups wait
   for the next call. Facts are looked up, not asked. Existing code the change touches is first
   described by an `Explore` subagent that is given only its paths, not the goal, so it reports
   what is there rather than what the goal expects. It asks the business edge cases of each
   requirement. After each round it writes question, answer, decision and `Open:` to
   `notes/interview.md`. Other notes go to `notes/task.md`, `notes/for-design.md` and
   `notes/adr-drafts.md`; settled terms go to `openspec/glossary.md` at once.
4. **Second pass** (§2), part of the same tree. First the domain packs, LLM packs and security
   kits are proposed, so their rules become questions of this pass; then non-functional
   requirements, technical edge cases and the profile's shape additions, each with a proposed
   value, in rounds like the interview.
5. **End of the interview.** When no open question is left (last `Open: none`) and the owner
   confirms in one last question that nothing is missing. A lane cap (`shape_rounds`,
   `shape_questions`) ends it earlier: what is left is decided by the agent and listed in
   `acceptance.md` → `## Assumed for you`, one line each with the reason.
6. **Profile artefacts** (§2a). UI profiles: low-fi wireframes in `notes/wireframes/*.html`.
   Game: a short GDD in `notes/gdd.md`.
7. **Write** (§4):
   - `proposal.md` with `## Ticket`, `## Lane`, `## Components`, `## Not needed`.
   - `acceptance.md`: 10–20 criteria `AC-n` grouped by what the user does, one line and an
     example each. Under each, its checks `AC-n.k`. `[x]` marks the mandatory ones. One line
     says how many technical checks the builder adds. `## Out of scope` lists what the change
     deliberately does not do, one line each, or `- none`.
   - Delta specs. Each scenario names its criterion (`Criterion: AC-n`). Each Purpose is at
     least 50 characters.
   - `openspec/glossary.md`, only when the domain has terms that needed settling.
   - `notes/interview.md`: each `Decision:` gets where it landed (`AC-n`, `AC-n.k`, a
     scenario ID, or `Not needed: <reason>`).
8. **Check.** See below.
9. **G1 card.** Then, in the same message, two background agents:
   - `plan-checker` (no brief, only the change name) reads the same documents and checks
     that each criterion and its scenarios say the same thing, and that every interview
     answer reached its target unchanged (no number, prohibition or order softened). Not in
     lane Q.
   - `planner` (brief `drafts`) writes only `notes/drafts/design.md` and
     `notes/drafts/test-plan.md`. Lane Q gets the drafts too.
10. **Builder check answers.** The plan-checker's questions are sorted: answered by the
   documents, a minor one (a ruling in `notes/rulings.md`), or the owner's. The owner's go
   under `## Questions` in the same round. There is no separate round.
11. **After approval.** `Status: accepted by owner, <date>, G1` in `acceptance.md`, then
    `printf 'design\n' > .claude/phase` (T3). Drafts are discarded if the answer changed
    what they rest on.

## Checks and gates

- `openspec validate <change> --strict`.
- `trace_check.py ids` and `trace_check.py criteria`: no scenario without a criterion, no
  criterion without a scenario, a filled `## Out of scope`, no more scenarios than the lane's
  `scenario_budget`.
- `trace_check.py interview`: every `Decision:` of `notes/interview.md` names an existing
  criterion, check or scenario, or `Not needed: <reason>`; the last `Open:` is none; every
  `## Assumed for you` line has its reason. Run at G1 only, not in `gate-plan`, so changes
  already past shape are not rechecked; an older log gets its targets added in place.
- `spec_lint.py` (advisory, never blocks): vague words in requirements and scenarios ("fast",
  "user-friendly", "etc.", "быстро"; the lists are in `.claude/gh/spec-lint/`, one file per
  language) and scenarios of one requirement with the same GIVEN/WHEN but another THEN. The
  G1 card shows its count and log path when it warns.
- No technology in specs.
- Every second-pass item is in the specs or in `## Not needed`.
- Every requirement has a scenario. No open questions.
- Gate **G1** (owner). Conditions in `WORKFLOW.md` §4, T3.

## Files produced

| File | Notes |
|---|---|
| `openspec/changes/<change>/proposal.md` | lane, components, not needed |
| `openspec/changes/<change>/acceptance.md` | criteria and checks; G1 `Status`; `## Assumed for you` when something was not asked |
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
rulings, the number of assumptions with a link to `acceptance.md#assumed-for-you` (approving
G1 accepts them), the line "UI E2E tests: on/off", the spec lint line when it warns
(`spec lint: 2 warnings (log: …)`), and the decision on the mandatory marks.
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
| Q | `shape_rounds = 1`, `shape_questions = 8` (one round of up to 8 questions in two `AskUserQuestion` calls; the rest in `## Assumed for you`), `scenario_budget = 8`, `plan_checker = off` (no builder check). The drafts are still written |
| M | full interview until the tree is empty and you confirm, builder check on |
| L | full interview until the tree is empty and you confirm, builder check on; all verification stages proposed later |
