# Shape: what and why (`/gh-shape`, no stop)

Sources: `template/.claude/skills/gh-shape/SKILL.md` with its on-demand part
`profile-artefacts.md`, `template/.claude/gh/workflow/stages.md`,
`template/.claude/gh/owner-gate.md`, `template/.claude/gh/bootstrap.md`,
`template/.claude/gh/lanes.ini`.

Shape has no approval. It starts with a short start screen (lane and setup), runs the
interview, asks one "is this what you mean?" question and moves on to design by itself once
the machine checks pass. What you approve comes later, at the plan review.

```mermaid
flowchart TD
  A[/gh-shape/] --> P{stage}
  P -- init --> B[bootstrap.md: OpenSpec, components, profiles] --> I
  P -- idle --> N[your few words: name and scope, change, branch]
  P -- shape --> R[resume from notes/interview.md] --> I
  P -- design / build / verify --> T15[T15: gh_phase.py set shape] --> I
  N --> L[start screen: lane, setup toggles, main context window] --> I
  I[interview: grill-with-docs method, read from vendor] --> S2[second pass: packs, NFRs, technical edge cases, profile]
  S2 --> CF{tree empty, or you said enough questions}
  CF --> W[proposal, acceptance with Assumed for you, delta specs, glossary]
  W --> U[one question: here is what I understood, right?]
  U --> C[checks: validate, trace_check, spec lint]
  C --> D[stage = design, no stop]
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

1. **Start (T2).** You say in a few words what you want. The agent proposes the scope and a
   name; you confirm. The OpenSpec CLI creates the change, and its branch is cut from the base
   (`WORKFLOW.md` §5).
2. **Start screen** (§3), before the interview:
   - **Lane.** The agent proposes `bug`, `small`, `medium` or `large` with a plain reason: which
     stops you will see and the rough size (for example "3-8 tasks").
   - **Setup.** A list you can toggle, each item with a recommendation: security check, UI
     tests through the browser, API autotests, load tests, mutation testing, parallel build (on
     by default in medium and large), and "approve the API contract and domain model
     separately?" (recommended yes when the change adds or changes a public API, or business
     rules about money or access). Thresholds are not asked here.
   - The answers go to `proposal.md` → `## Setup` (`| Key | Value | Why |`) and become the
     change's starting Quality decisions (`gh_quality.py`). You may save the choice as your own
     lane (`gh_quality.py lane define <name> from=<lane> key=value…`).
   - The main session's context window (200k, 400k or 1m) is asked in the same call
     (`gh_models.py window main`). A changed window applies from the next session; the agent
     says so (quit, then `claude --continue`).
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
   `notes/adr-drafts.md`; settled terms go to `openspec/glossary.md` at once. The proposal,
   `acceptance.md` and the delta specs are written as the interview goes.
4. **Second pass** (§2), part of the same tree. First the domain packs, LLM packs and security
   kits are proposed, so their rules become questions of this pass; then non-functional
   requirements, technical edge cases and the profile's shape additions, each with a proposed
   value, in rounds like the interview.
5. **Enough questions.** Every round, in every lane, offers "Enough questions — decide the rest
   yourself". There is no cap on rounds, questions or scenarios. When you pick it, or no open
   question is left, what is left is decided by the agent and listed in `acceptance.md` →
   `## Assumed for you`, one line each with the reason. You see these again at the plan
   review.
6. **Profile artefacts** (§2a). UI profiles: low-fi wireframes in `notes/wireframes/*.html`.
   Game: a short GDD in `notes/gdd.md`. Both are shown at the plan review.
7. **Write** (§4):
   - `proposal.md` with `## Ticket`, `## Lane`, `## Setup`, `## Components`, `## Not needed`.
   - `acceptance.md`: criteria `AC-n` (no limit; many usually mean a split, proposed to you) grouped by what the user does, one line and an
     example each. Under each, its checks `AC-n.k`. `[x]` marks the mandatory ones. One line
     says how many technical checks the builder adds. `## Out of scope` lists what the change
     deliberately does not do, one line each, or `- none`.
   - Delta specs. Each scenario names its criterion (`Criterion: AC-n`). Each Purpose is at
     least 50 characters.
   - `openspec/glossary.md`, only when the domain has terms that needed settling.
   - `notes/interview.md`: each `Decision:` gets where it landed (`AC-n`, `AC-n.k`, a
     scenario ID, or `Not needed: <reason>`).
8. **"Right?"** One last question: "here is what I understood (3–5 lines), right?". It is not
   an approval. A "no" goes back to the interview.
9. **Check.** See below. When the checks pass, the stage moves to `design` (T3) without a
   stop.

## Checks and gates

- `openspec validate <change> --strict`.
- `trace_check.py ids` and `trace_check.py criteria`: no scenario without a criterion, no
  criterion without a scenario, a filled `## Out of scope`. There is no scenario budget.
- `trace_check.py interview`: every `Decision:` of `notes/interview.md` names an existing
  criterion, check or scenario, or `Not needed: <reason>`; the last `Open:` is none; every
  `## Assumed for you` line has its reason. Run at the end of shape only, not in `gate-plan`, so changes
  already past shape are not rechecked; an older log gets its targets added in place.
- `spec_lint.py` (advisory, never blocks): vague words in requirements and scenarios ("fast",
  "user-friendly", "etc.", "быстро"; the lists are in `.claude/gh/spec-lint/`, one file per
  language) and scenarios of one requirement with the same GIVEN/WHEN but another THEN. The plan
  review shows its count and log path when it warns.
- No technology in specs.
- Every second-pass item is in the specs or in `## Not needed`.
- Every requirement has a scenario. No open questions.
- No owner gate. Conditions of the move to design in `workflow/stages.md`, T3.

## Files produced

| File | Notes |
|---|---|
| `openspec/changes/<change>/proposal.md` | lane, setup, components, not needed |
| `openspec/changes/<change>/acceptance.md` | criteria and checks; `## Assumed for you` when something was not asked |
| `openspec/changes/<change>/specs/<capability>/spec.md` | delta specs |
| `openspec/glossary.md` | only when needed |
| `openspec/changes/<change>/notes/{task,interview,for-design,adr-drafts}.md` | working notes |
| `openspec/changes/<change>/notes/wireframes/*.html`, `notes/gdd.md` | profile additions |
| `openspec/changes/<change>/notes/rulings.md` | small calls |

All of these stay on this computer (`.git/info/exclude`), except `openspec/glossary.md`.

## What the owner sees

Three things, none of them an approval:

- The start screen: the proposed lane with its stops and size, and the setup list with a
  recommendation per item (`owner-gate.md` §0, §3).
- The interview rounds through `AskUserQuestion`, each with "Enough questions — decide the
  rest yourself".
- The closing question, for example:

```
Here is what I understood for add-refunds:
- a payer can refund a paid order, in full or in part, up to what is left
- refunds above what is left are refused and change nothing
- refunds are listed in the order history; one currency only
- 3 points I decided myself are in acceptance.md#assumed-for-you
Right?
```

With channel `plannotator` the documents can be opened in an annotate session (§2).

The criteria look like this (`skills/gh-shape/SKILL.md` §4):

```
## Refund a payment
- **AC-3** The payer gets the money back for a paid order. Example: paid 100.00, refund 40.00 → 60.00 still refundable.
  - [x] AC-3.1 a refund of the full amount returns everything
  - [x] AC-3.2 a refund above what is left is refused, nothing changes
  - [ ] AC-3.3 a refund of 0 is refused as invalid
  - 4 more technical checks for coverage, no decision needed.
```

## Going back

- From design, build or verify, a wrong or ambiguous requirement, criterion or check comes
  back here (T15): `gh_phase.py set shape --reason "…"`, fix `acceptance.md` and the delta
  specs; the change shows in the next plan review (`workflow/stages.md`).
- A bug lane fix that shows a spec gap moves the change to the medium lane through T15.
- To drop the change: `/gh-status cancel` (T17).

## Lanes

| Lane | Change in shape |
|---|---|
| bug | no shape stage. `/gh-fix` writes `proposal.md` with `Lane: bug` (`guide/stages/fix.md`) |
| small | the same interview; "Enough questions" is offered every round as in every lane; plan-checker off later |
| medium | full interview until the tree is empty or you say enough; plan-checker on later |
| large | as medium; security, autotests and load recommended on at the start |
