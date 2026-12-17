---
name: gh-shape
description: Stage shape - create a change and work out WHAT and WHY with the owner. The first run in a repository sets OpenSpec and the components up (languages, channel and models are asked by /gh-setup). Then the grill-with-docs interview with the business edge cases of every requirement (with proposed answers), a second pass over non-functional requirements and technical edge cases (one batch with proposed values) - one round in lane Q; the lane (S, Q, M, L or the team's own, each with steps, approvals, time and fit) and the main session's context window, proposal.md, acceptance.md (10-20 acceptance criteria in plain words with their checks, the owner marks the mandatory ones), delta specs whose scenarios name their criteria, openspec/glossary.md. Ends at G1; the builder check runs beside it.
argument-hint: "[optional: what to build, in any words]"
disable-model-invocation: true
---

Preconditions, by the current stage:
- `init` or no `.claude/phase` (a fresh repository): do `.claude/gh/bootstrap.md` first (OpenSpec,
  components and profiles, then `idle`; the owner settings only if `/gh-setup` left them empty), then start the change below.
- `idle`: start a new change (*Start* below). No argument is needed; anything in `$ARGUMENTS`
  is the owner's description of what to build.
- `shape` with the same change: resume where the files show you stopped — first
  `notes/interview.md` (the last round, the open questions), then the documents; never ask
  again what it already answers. The same after a compaction in the middle of the interview.
- `design`, `design:plan`, `build:*` or `verify` (**T15**, the owner says a requirement is
  wrong or ambiguous, or a criterion or check is): keep the change, `python3 -I .claude/gh/scripts/gh_phase.py set
  shape --reason "<the owner's words>"` (a hand-written move back is reverted by the guard), fix only the affected criteria, checks and delta specs, then G1 again for
  what changed. After G1 go back to design (G2 again for what the change touches).
- anything else: stop and say which stage we are in.

Talk in the chat language and write in the documents language (`owner.chat`,
`owner.documents`, printed at session start); the owner channel is `owner.channel`.

## Start (idle only)

The owner never has to name the change. Find out what it is about, then name it yourself:

1. **What to build.** Use, in this order: `$ARGUMENTS`; the task in `.claude/gh/PROJECT.md` → *Task* (and
   the file it points to) and the living specs — the first part of the task not yet covered by
   `openspec/specs/` or an archived change. If neither gives it, ask "What do we build or
   change?" with `AskUserQuestion` (options: the likely parts of the task; the owner types
   under Other).
2. **Name it.** One `AskUserQuestion`: the question names the scope in one or two lines (and
   what is left for later changes if the task is big); options are names (kebab-case, English,
   verb first: `add-wallets (Recommended)`) and, for a big task, a narrower or wider first
   slice. A large task is split here, not later: recommend a thin end-to-end slice.
3. `openspec new change <name> --schema tdd-clean`, then `printf '<name>\n' > .claude/change`,
   `printf '0\n' > .claude/fix-round`, `printf 'shape\n' > .claude/phase`.
4. **The change's branch** — one branch per change, from start to PR, named the team's way:
   `<branch>` = `python3 -I .claude/gh/scripts/gh_quality.py branch <name>` (`project.branch`,
   `feature/<name>` by default). On the base branch (`project.base`, else `main`): `git switch -c
   <branch> <base>` (uncommitted product edits move along). Already on another branch the owner
   chose: stay on it and say so in one line. Nothing to ask; the workflow's files are not in git
   (`.git/info/exclude`), so every commit on the branch holds only product files.
5. **The lane and the main session's context window** — asked now, in one `AskUserQuestion`
   call: the lane sets how deep shape goes (section 3), the window how long this change's
   session runs before it compacts (section 3, *Context window*).

## 1. Interview: business requirements and business edge cases

A lane with `shape_rounds` 1 (Q) asks sections 1 and 2 together in one round (section 3).

Read `.claude/gh/PROJECT.md`, the task, `openspec/glossary.md`, `openspec/adr/`, the living specs
(`openspec list --specs`, `openspec/specs/`) and the code the change touches. Name the
components the change touches (`.claude/gh/PROJECT.md` → *Components*) and **read the profile of each**
(`.claude/gh/profiles/<profile>.md` → *Shape additions*): it adds what shape must produce for
that kind (section 2a below). What they already
answer is not asked: state it with where you saw it.

Run the interview as the `mattpocock:grill-with-docs` skill describes. It refers to two
skills by short name; they are `mattpocock:grilling` (one question at a time, with your
recommended answer) and `mattpocock:domain-modeling` (glossary and ADR formats). Paths in this
project: the glossary is `openspec/glossary.md`; decisions that come up are written as
**drafts** in `openspec/changes/<name>/notes/adr-drafts.md` — they become ADRs in design.

**Where shape notes go.** Everything you jot down in shape lives in the change's
`openspec/changes/<name>/notes/` folder: `notes/task.md` (what the task says for this change,
your summary of it), `notes/interview.md`, `notes/for-design.md`, `notes/adr-drafts.md`.
**`notes/interview.md` is the interview's running record**, so the session can resume from
files after a compaction instead of from memory: append to it **after every round**, before
the next question, one block per round — `## Round N (<section>)`, then per question
`Q:` the question, `A:` the owner's answer (or "from the task: …"), `Decision:` what it settles
and where it goes (a criterion, a scenario, `for-design.md`, an ADR draft); end the block with
`Open:` the questions still to ask. Keep the owner's answers there, not only in your head.
Never write notes into
`.claude/gh/PROJECT.md`: its *Task* and *Domain notes* are filled only by
`.claude/gh/bootstrap.md` on the first run, and the guard refuses that file in shape.

**Shape asks only WHAT and WHY, never HOW.** Every question is about behaviour the owner or a
user of the service can see: rules, limits, who may do what, what the user gets in each case.
Never ask about tables, columns, the DB schema, indexes, locks, endpoints and their paths,
status codes, libraries, layers or the code structure: they are decided in `/gh-design`
(G2), where you propose them yourself. If such a question comes to mind, rephrase it as
behaviour ("may two people book the same seat?", not "a unique index on seat_id?"); if it
cannot be rephrased, write it to `openspec/changes/<name>/notes/for-design.md` and do not ask.
If the owner volunteers a technical detail, note it there too. Read the code only to know
what already exists, not to ask about it.

**Every question goes through `AskUserQuestion`** in both channels (`.claude/gh/owner-gate.md`
section 0): up to 4 related questions per call, your recommended answer the first option
marked " (Recommended)", the other real alternatives after it, each option's description
saying what follows for the user. Before the first call, list in two or
three lines what the task already answers. Never print the questions as a numbered list to be
answered by typing.

**Business edge cases belong to the requirement, inside the interview.** When a requirement is
settled, propose its exceptions of the business itself — what the rules say when the normal
case does not hold — each case one question in `AskUserQuestion`, your proposed rule as the
recommended option. Typical ones: more than allowed (refund more than paid, withdraw more
than the balance), the wrong state (cancel an order already shipped), the same party on both
sides (a transfer to oneself), zero and limits (an amount of 0, the maximum per day),
duplicates in the business sense (two orders for the same cart), who may do it. Example:

```
AskUserQuestion, one call for the refund requirement:
- [Over paid] "A refund asks for more than was paid for the order. What happens?"
    Reject, nothing changes (Recommended) | Refund up to the paid amount
- [Refunded] "The order is already refunded in full and a new refund comes. What happens?"
    Reject (Recommended) | Accept and change nothing
- [Zero] "A refund of 0 arrives. What happens?"
    Reject as invalid (Recommended) | Accept and change nothing
- [Partial] "May an order be refunded in several parts?"
    Yes, while their sum ≤ the paid amount (Recommended) | No, one refund per order
```

Each accepted case becomes a scenario of that requirement.

## 2. Second pass: non-functional requirements and technical edge cases (mandatory)

After the interview, one batch for what the change touches, every item with a **proposed
value and why** (the task, the domain, what is typical), asked through `AskUserQuestion` in
rounds of up to 4 (the proposed value the recommended option, one or two alternatives). From the second change on, the values the earlier changes settled (in
`openspec/specs/`) are the baseline: propose them unless this change gives a reason not to.

- **Non-functional:** response time and throughput (p95, requests per second, data volume);
  availability and what happens when a dependency is down; who may do what (authorisation);
  idempotency of repeated requests; concurrency (several users or instances changing the same
  data — what must hold); **observability** — what the people running the service must be able
  to see and answer in production: which business events are logged or audited, which numbers
  are watched (payments per minute, the share of rejected ones, response time), whether one
  request must be followed across services, alerts, and what must never reach the logs
  (secrets, personal data) — asked as needs, never as tools; data retention and deletion; compatibility (existing
  clients, the contract, migrations of existing data).
- **Edge cases of behaviour** (asked as what the user sees, not how it is built): concurrent operations on the same data; a repeated or retried
  request; partial failure in the middle of an operation; what the user sees for each error;
  time (time zones, the day boundary, expiry) where it matters.

```
AskUserQuestion, round 1 of the non-functional pass:
- [Latency] "What response time do we promise? The task gives no numbers."
    p95 ≤ 300 ms at 100 RPS (Recommended) | p95 ≤ 1 s at 20 RPS | No promise
- [Retry] "POST /refunds is repeated with the same Idempotency-Key. What happens?"
    The same answer, no second refund (Recommended) | Rejected as a duplicate
- [Concurrent] "Two refunds of one order arrive at once. What must hold?"
    Their sum never exceeds the paid amount (Recommended) | Last one wins
- [Retention] "How long are refunds kept?"
    As long as the order, no separate rule (Recommended) | Deleted after N years
```

Each item ends in one of two ways: a requirement or scenario with numbers in THEN, or a line
under `## Not needed` in `proposal.md` with the reason. Nothing stays silent.

## 2a. Profile shape additions

For each touched component, do its profile's *Shape additions*, still WHAT and WHY only and
every question through `AskUserQuestion`:
- **UI components** (`web`, `mobile`, `desktop`): user flows, the screen list, the states of
  every screen (normal, empty, loading, error, no access, offline) asked as what the user sees,
  and **low-fi wireframes**: one plain HTML file per screen in
  `openspec/changes/<name>/notes/wireframes/<screen>.html` (boxes, labels, real text, every
  state reachable). They are shown at G1 with the specs. A wireframe shows what is on the
  screen and what the user can do, never a visual design or a technology.
- **game**: a short game design document in `openspec/changes/<name>/notes/gdd.md` (the core
  loop, the goal, controls, what the player sees and feels, win and lose) — the first change
  writes it, later changes amend it. Game feel that needs playing is marked for the playtest
  checkpoint.
- **worker**, **smart-contract**: the profile's extra questions (delivery and retries as the
  business sees them; who may call what, what may never happen to funds).
- **Domain packs**: when the task moves money or touches a chain, propose the matching packs
  from `.claude/gh/rules/domain/` (`.claude/gh/rules/README.md`) in one `AskUserQuestion`; after "yes" write their
  import lines to `notes/packs.md` (the guard keeps `.claude/gh/PROJECT.md` closed in shape; `/gh-design`
  moves them into *Rule packs* first thing and runs `gh_models.py apply`, so reviewer and
  security-auditor move to the domain model). Their rules turn into questions of the second
  pass (for example rounding, refunds, the moment a transfer is final).
- **LLM packs**: when the requirements have a component call a large language model (chat,
  generation, summarising, classification by a model, retrieval, an agent with tools) and the
  task does not say so plainly, ask once: "Does <component> call a language model?". On
  "yes", propose the `.claude/gh/rules/llm-app/` packs in one `AskUserQuestion`
  (`multiSelect`, each option: the pack and what it guards; `tool-permissions` only when the
  model can call tools or act). After "yes" their import lines go to `notes/packs.md`, like
  domain packs. Their rules turn into questions of the second pass in business words: what
  the user sees when the model fails or is slow, which actions need the user's confirmation,
  which personal data may go to the model provider, the spending limit per day.
- **Security kits**: read `.claude/gh/security-kits.md` and match each kit's *Propose when*
  against the requirements, the components' profiles and the domain packs. Propose the matching
  kits not yet in `.claude/gh/PROJECT.md` → *Security kits* in one `AskUserQuestion` (`multiSelect`, each
  option: the kit, what it adds, why this task needs it; nothing matches → no question). After
  "yes": one line per kit, and the kit's sources, in `notes/packs.md`; `/gh-design` moves them into
  *Security kits* and *Approved stack* (rule 5).
  A kit whose tools are not installed (e.g. Slither) names them; they are approved in design
  with the stack. Kits only add methods to the security step; they never enable a plugin or a hook.

## 3. Lane

Asked in *Start*, step 5, before the interview: the lane decides how many rounds of questions
shape has and how many scenarios the specs may hold. `python3 -I .claude/gh/scripts/gh_quality.py
lane list` prints every lane — the built-in S, Q, M, L from `.claude/gh/lanes.ini` and the
team's own from `defaults.ini` — with its steps, approvals, rough time and when it fits.

One `AskUserQuestion`, one option per lane (S only when the request may be a bug), your
recommendation first and marked " (Recommended)". Each option's description says, in plain
words, what the owner gets: the steps in one line, the number of approvals, the rough time,
when it fits, and what is lighter (Q: one round of questions, at most 8 scenarios, no builder
check, verify only checks every scenario has a test; no mutation, security, UI E2E or load
tests to start with; S also starts without UI E2E). When the change touches a UI component,
the M and L options say "UI E2E tests on: a test per scenario that clicks through the app and
keeps a screenshot of every step". The question itself names the **reason for the recommendation from the task**:
- a time budget in the task or the request ("in an hour", "by tonight", "quick") → **Q**,
  unless the change touches money, access or personal data (then M, and say why Q does not fit);
- a defect or a refactor without behaviour change → **S**: stop and suggest `/gh-fix` instead;
- new or changed behaviour in an existing system → **M**;
- a new project or a large feature → **L**;
- a team lane whose *fits* matches the task better → that lane.

**Context window**, the second question of the same call: "Context window of the main
session". Read the current one first (`python3 -I .claude/gh/scripts/gh_models.py show`, line
`window main = <v>`). Options **200k**, **400k**, **1m** in this order (the current value,
when it is none of them, as a fourth option); the current one marked " (current)" in its
label (no "Recommended" here: it is the owner's call). The question says in one line why it matters: a bigger window
means fewer compactions, but the model's attention spreads and every turn costs more. Another
value comes through "Other" (100k to 1m). When the answer differs from the current one:
`python3 -I .claude/gh/scripts/gh_models.py window main <v>` (it writes `autoCompactWindow`
into `.claude/settings.local.json`; Claude Code reloads it, no restart; agents above it run at
it). The agents' windows are not asked here (`/gh-setup`, `gh_models.py window`).

After the answer: `python3 -I .claude/gh/scripts/gh_quality.py lane set <lane> "<one line why>"`
once `proposal.md` exists (write it with that line otherwise). The lane's shape depth from now
on: `lane get shape_rounds` (0 = the full interview and second pass; 1 = the business
questions, the business edge cases and the non-functional values together in **one**
`AskUserQuestion` round of up to 4 questions — what is left gets your proposed value, listed
on the G1 card) and `lane get scenario_budget` (0 = no limit; else at most that many
scenarios in the delta specs: merge or move the rest under `## Not needed` with the reason;
`trace_check.py criteria` fails over the budget — cut scenarios, or propose lane M to the
owner and `lane set M` after the answer). Q still writes `acceptance.md` and passes
`trace_check.py criteria`.

**Own lane.** When the owner asks for a lane of their own ("like Q but with security"),
`python3 -I .claude/gh/scripts/gh_quality.py lane define <name> from=<S|Q|M|L> key=value…`
saves it in `defaults.ini` and it is offered from then on. It never drops the irremovable
minimum (G1, G4, a failing test first, gate-task, one review pass, the branch check before
the PR): the command refuses and says which step; tell the owner in one line why it stays.
If the interview shows the lane is wrong (a Q task turns out to move money), propose the
right one with the reason and `lane set` it after the answer.

## 4. Write

For each artifact, get its instructions and template with
`openspec instructions <artifact> --change <name> --json` and follow them (context and rules
are constraints, not text to copy). In the documents language:

- `proposal.md` — why (with a `Ticket:` line when the owner named an issue link; ask once if
  the request reads like a ticket), what changes, capabilities (new and modified), **Lane**,
  **Components** (the names from `.claude/gh/PROJECT.md` → *Components* the change touches, one
  line each; a `web`, `mobile` or `desktop` one starts the change with UI E2E tests on),
  impact, `## Not needed`.
- `acceptance.md` — **what the owner approves at G1**, for a reader who does not read specs:
  10–20 criteria `AC-n`, numbered across the change and grouped under one heading per thing
  the user does ("Pay an invoice", "See the history"); each criterion one line and an example
  with real values. Under each, its checks `AC-n.k` in plain words as checkboxes: the normal
  case, the edge cases, the errors (what the user sees, what stays unchanged). Mark `[x]` the
  checks you recommend as mandatory (a planned test must prove each; the business edge cases
  the owner settled in the interview, money, access and data loss always), `[ ]` the rest;
  the owner changes the marks at G1. Close each criterion with one line "<N> more technical
  checks for coverage, no decision needed" in the documents language. Fewer than 10 criteria
  is fine for a small change; more than 20 means the change should be split (step 2 of
  *Start*). Example:

  ```
  ## Refund a payment

  - **AC-3** The payer gets the money back for a paid order. Example: paid 100.00, refund 40.00 → 60.00 still refundable.
    - [x] AC-3.1 a refund of the full amount returns everything
    - [x] AC-3.2 a refund above what is left is refused, nothing changes
    - [ ] AC-3.3 a refund of 0 is refused as invalid
    - 4 more technical checks for coverage, no decision needed.
  ```

  Then **`## Out of scope`, always**: what this change deliberately does not do, one line
  each with why or where it goes ("- Refunds in a second currency: a later change"), from the
  interview's "not now" answers and the obvious neighbours of the change the owner might
  assume are in; `- none` when nothing near it is left out. The owner sees the edge of the
  change at G1, and a later "but I thought it also…" has a line to point at.
- `specs/<capability>/spec.md` — a new capability starts with `## Purpose`; then delta
  sections; every requirement SHALL/MUST with its scenarios WHEN/THEN. **The scenarios make
  the criteria exact**: the normal case, every accepted business edge case, every
  non-functional limit with its number; each gets an ID and a test later. Every scenario ends
  with a line `Criterion: AC-n` (several: `Criterion: AC-2, AC-5`), and every criterion of
  `acceptance.md` is named by at least one scenario.
  MODIFIED copies the whole requirement from `openspec/specs/` and edits it; no technology
  names. In a Russian spec the headings, SHALL / MUST and **WHEN** / **THEN** / **AND** stay
  English ("Система SHALL …"); the capability directory is English kebab-case; requirement and
  scenario names are short English phrases (they give the IDs); the text under them is in the documents language.
- `openspec/glossary.md` — only when the interview settled a domain term that is ambiguous or
  means something special here (created with the first such term); ordinary words stay out.

## Check, then G1

- `openspec validate <name> --strict` passes; `python3 -I .claude/gh/scripts/trace_check.py ids --change
  <name>` lists the scenario IDs (each requirement has one or more) and reports no name
  without an ID.
- `python3 -I .claude/gh/scripts/trace_check.py criteria --change <name>` passes: every
  scenario names a criterion, every criterion has a scenario and at least one check,
  `## Out of scope` is filled (lines, or `- none`), and the scenarios fit the lane's
  `scenario_budget`.
- Every new capability has a `## Purpose` of at least 50 characters (strict validation of
  the living spec rejects a missing or shorter one after archive).
- No open questions remain; no technology names in the specs.
- Every profile shape addition of the touched components exists (UI: flows, screen list,
  states, wireframes in `notes/wireframes/`; game: `notes/gdd.md`).
- Every item of the second pass is either in the specs or under `## Not needed`.

**G1** — the owner approves the criteria and their checks. The main document is
`acceptance.md`; `proposal.md`, the delta specs, `openspec/glossary.md` and, for UI
components, the wireframes (`notes/wireframes/*.html`; in `terminal` the card lists them with
`open <path>`) are behind it. Card: lane, the number of criteria and of mandatory checks per
user action, what is out of scope (the lines of `## Out of scope`, or "nothing left out"), the
non-functional requirements with their numbers and the ones marked not needed, open risks, the rulings made so far; for a change touching a UI component one line
"UI E2E tests: on" (or "off: lane S / Q" or "off: turned off for the project"; settled at G2);
the decision "the mandatory checks as marked / change the marks". Send the card and the documents per `.claude/gh/owner-gate.md`
**before** the builder check, so the owner reads while it runs.

**Builder check, beside G1** (unless the change's lane turns it off: `python3 -I
.claude/gh/scripts/gh_quality.py lane get plan_checker` prints `off`; then the card says
nothing about it). Right after the card is
sent, start the `plan-checker` agent in the background with the change name, and say in plain
words on the card what runs, for example: "A second agent reads the same documents as a
developer who has to build from them and cannot ask us anything, and checks that every
criterion and its scenarios say the same thing. Its few questions for you join this approval
in a minute or two; nothing to answer before." When it returns, sort its questions:
- **already answered** by the interview or the project → write the answer into the spec,
  `acceptance.md` or the proposal;
- **minor** — a sensible builder could settle it without changing what gets built → settle it
  yourself, write it in, and add it to `notes/rulings.md` (see `/gh-build`, *Rulings*);
- **the owner's** — only the owner can answer, and the answer changes what gets built.
The owner's pile joins **the same G1 round**: append it to `acceptance.md` under `## Questions`
(`:::question` blocks in `plannotator`), and ask it in the gate's own call — the
`AskUserQuestion` of the approval in `terminal` (the questions first, "Approve G1?" last), the
gate session of `acceptance.md` in `plannotator` (open it once the check is back). There is no
separate round of questions; `nothing important left` → the approval alone. Rerun `criteria`
after any edit.

**Drafts while the owner reads** (WORKFLOW.md rule 9). In the same message as `plan-checker`,
start the `planner` agent with `run_in_background`, brief `drafts`: the change name, and that
it writes **only** `openspec/changes/<name>/notes/drafts/` (the stage is still `shape`, so
`design.md` and `test-plan.md` stay closed): `design.md` — part 1 of `/gh-design` as far as it
does not need the stack (domain model, interfaces in plain terms, the profile topics that do
not depend on a technology, observability, rollout, threats), with the decisions marked as
recommendations; `test-plan.md` — one row per check of `acceptance.md` (mandatory and the
technical ones the criteria count), its scenario and the level, without commands. Lane Q
(`plan_checker = off`) still gets the drafts. Say it on the card in one plain line ("Meanwhile
an agent drafts the design and the test plan from these checks; a change you make here
updates or discards them"). It hands back a few lines; do not read the drafts now.

After approval: write the answers in (and remove `## Questions`), the final check marks,
`Status: accepted by owner, <date>, G1` in `## Status` of `acceptance.md`,
`printf 'design\n' > .claude/phase`, next command `/gh-design`. If the owner's answers
changed what the drafts rest on (a criterion or a mandatory check added, removed or changed;
the scope or the lane), delete `notes/drafts/` or the affected draft and say so on the
closing card ("the design draft was discarded: the scope changed"); otherwise the card says
they are kept for `/gh-design`.
