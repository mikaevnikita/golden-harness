---
name: gh-shape
description: Stage shape - create a change and work out WHAT and WHY with the owner. The first run in a repository sets OpenSpec and the components up (languages, channel and models are asked by /gh-setup). Then the grill-with-docs interview (the method read from the vendored files) over a tree of the business entities and their lifecycles, with the business edge cases of every requirement (with proposed answers), a second pass over non-functional requirements, technical edge cases, the enabled packs and the profile's additions (rounds with proposed values) until no open question is left and the owner confirms - one round of up to 8 questions in lane Q, the rest assumed and listed in acceptance.md; the lane (S, Q, M, L or the team's own, each with steps, approvals, time and fit) and the main session's context window, proposal.md, acceptance.md (10-20 acceptance criteria in plain words with their checks, the owner marks the mandatory ones), delta specs whose scenarios name their criteria, openspec/glossary.md. Ends at G1; the builder check runs beside it.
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
   `printf '0\n' > .claude/fix-round`, `printf 'shape\n' > .claude/phase`,
   `python3 -I .claude/gh/scripts/suppressions_diff.py snapshot --change <name>` (the base
   the G2 and G4 cards list new suppressions against).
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

A lane with `shape_rounds` 1 (Q) asks sections 1 and 2 together in one round of at most
`shape_questions` questions (section 3).

Read `.claude/gh/PROJECT.md`, the task, `openspec/glossary.md`, `openspec/adr/`, the living specs
(`openspec list --specs`, `openspec/specs/`) and the code the change touches. Name the
components the change touches (`.claude/gh/PROJECT.md` → *Components*) and **read the profile of each**
(`.claude/gh/profiles/<profile>.md` → *Shape additions*): it adds what shape must produce for
that kind (section 2). What they already
answer is not asked: state it with where you saw it.

**Existing code is read goal-blind first.** When the change touches code that already exists
(an adopted repository, or modules a change extends), an `Explore` subagent gets only the
paths of that code, never the task or the change's goal, and describes what it does now:
behaviour, rules, limits, errors. It reports what is there, not what the goal expects. Then
read that description against the task.

**Read the method before the first question.** With the Read tool, read in full (again after
a compaction), from `.claude/gh/vendor/mattpocock/plugins/mattpocock/skills/`:
`grill-with-docs/SKILL.md` (it only joins the two below), `grilling/SKILL.md` (the interview:
a design tree worked in rounds of its frontier) and `domain-modeling/SKILL.md` (challenge
terms against the glossary, sharpen fuzzy words, concrete scenarios, check the owner's words
against the code, ADRs only on its three criteria). Read the files rather than calling the
Skill tool: the model cannot invoke `grill-with-docs` (`disable-model-invocation`), and
`grilling` and `domain-modeling` are invocable only while the vendored plugin is enabled and
loaded; the files are always there. Follow them, with these adaptations, which win where they
differ:
- **Format.** A round is not printed as `grilling`'s numbered ❓/➡️ list: it goes out as
  `AskUserQuestion` calls of up to 4 questions each, one call after another, your recommended
  answer the first option of every question (`.claude/gh/owner-gate.md` section 0). The
  frontier rule stands: a call holds only questions whose premises are already decided.
- **Facts are yours.** Look them up in the files and the code before asking; a lookup that
  needs much reading goes to an `Explore` subagent. Never ask the owner what you can find.
- **Paths.** The glossary is `openspec/glossary.md` (a term is written there as soon as it
  settles, format `domain-modeling/GLOSSARY-FORMAT.md`); decisions that come up are
  **drafts** in `openspec/changes/<name>/notes/adr-drafts.md` — they become ADRs in design
  (`domain-modeling/ADR-FORMAT.md`). Never a root `GLOSSARY.md` or `docs/adr/`.
- **Scope.** The tree holds WHAT and WHY only (below).

**The design tree.** Its roots are the business entities the change creates or changes (a
payment, a bulk payment, an order filter) and the **lifecycle** of each: the states it passes
through, what the user sees in each, who moves it on, how it ends (done, cancelled, failed,
partly done, expired). Under each root the branches: its rules and limits; who may do what;
the business edge cases (below); a partial outcome and a retry; cancelling or undoing; how it
meets the rules that already exist (when the owner's words contradict what the code does, ask
which behaviour is right — `domain-modeling`'s cross-reference, still a question about
behaviour); approval by a second person where the domain has one; and what this change
explicitly does not do. A branch is closed when its answer is decided or found in the files.

**Where shape notes go.** Everything you jot down in shape lives in the change's
`openspec/changes/<name>/notes/` folder: `notes/task.md` (what the task says for this change,
your summary of it), `notes/interview.md`, `notes/for-design.md`, `notes/adr-drafts.md`.
**`notes/interview.md` is the interview's running record**, so the session can resume from
files after a compaction instead of from memory: append to it **after every round**, before
the next question, one block per round — `## Round N (<section>)`, then per question
`Q:` the question, `A:` the owner's answer (or "from the task: …"), `Decision:` what it
settles `→` where it landed; end the block with `Open:` the questions still to ask (`Open:
none` when the tree has none left). **Every `Decision:` names where it landed:** a criterion
or check (`AC-3`, `AC-3.2`), a scenario ID (`<capability>/<requirement>/<scenario>`), or `Not
needed: <reason>` (also for what went to `## Not needed`, the glossary, `for-design.md` or an
ADR draft: say which). The numbers do not exist yet while you ask: write `→ ?` and fill the
target in when you write the documents (section 4); `trace_check.py interview` fails on a
decision without one. A log from before this rule (decisions without a target) keeps its
blocks: add the target to each old `Decision:` line, never rewrite the answers. Keep the
owner's answers there, not only in your head.
Notes go to the change's files, not to
`.claude/gh/PROJECT.md`: its *Task* and *Domain notes* are filled only by
`.claude/gh/bootstrap.md` on the first run, and the guard refuses that file in shape.

**Shape asks only WHAT and WHY, never HOW.** Every question is about behaviour the owner or a
user of the service can see: rules, limits, who may do what, what the user gets in each case.
Never ask about tables, columns, the DB schema, indexes, locks, endpoints and their paths,
headers, status codes, libraries, layers or the code structure: they are decided in `/gh-design`
(G2), where you propose them yourself. If such a question comes to mind, rephrase it as
behaviour ("may two people book the same seat?", not "a unique index on seat_id?"); if it
cannot be rephrased, write it to `openspec/changes/<name>/notes/for-design.md` and do not ask.
If the owner volunteers a technical detail, note it there too. Read the code to know what
already exists and to catch where the owner's words and the code disagree.

**Every question goes through `AskUserQuestion`** in both channels (`.claude/gh/owner-gate.md`
section 0): up to 4 questions per call, **only questions whose premises are decided** — a
question whose wording or answer depends on another question still open (in the same call or
not yet asked) waits for the next round; your recommended answer the first option
marked " (Recommended)", the other real alternatives after it, each option's description
saying what follows for the user. Before the first call, list in two or
three lines what the task already answers. The questions go only through the tool, not as a
numbered list in the message (`.claude/gh/owner-gate.md` section 0 says why).

**Business edge cases belong to the requirement, inside the interview.** When a requirement is
settled, propose its exceptions of the business itself — what the rules say when the normal
case does not hold — each case one question in `AskUserQuestion`, your proposed rule as the
recommended option. Typical ones: more than allowed (refund more than paid, withdraw more
than the balance), the wrong state (cancel an order already shipped), the same party on both
sides (a transfer to oneself), zero and limits (an amount of 0, the maximum per day),
duplicates in the business sense (two orders for the same cart), who may do it. Example: the
first two questions of round 2 read differently when refunds come in parts ("more than is
left", not "more than was paid"), so they wait for the answer to [Partial]:

```
Round 1, AskUserQuestion, one call for the refund requirement:
- [Partial] "May an order be refunded in several parts?"
    Yes, while their sum ≤ the paid amount (Recommended) | No, one refund per order
- [Zero] "A refund of 0 arrives. What happens?"
    Reject as invalid (Recommended) | Accept and change nothing
- [Who] "Who may refund an order?"
    Support staff only (Recommended) | Support staff and the payer
Round 2, after "Yes, in parts":
- [Over left] "A refund asks for more than is still refundable (paid minus the refunds so
  far). What happens?"
    Reject, nothing changes (Recommended) | Refund what is left
- [Nothing left] "Nothing is left to refund and a new refund comes. What happens?"
    Reject (Recommended) | Accept and change nothing
```

Each accepted case becomes a scenario of that requirement.

**When the interview ends.** Not when you have "enough": when the tree has no open question
left — every root and branch visited (the second pass included), every fact looked up, the
last `Open:` of the log `none` — **and the owner confirms**. Put the confirmation as the last
question of the last call (or one call of its own): "[Covered] That is everything I would
build from; anything to add before I write the documents?", the 3–5 line summary of what
you will write in its context, options `Nothing, write them (Recommended)` / `One more topic`.
A lane that caps the rounds or the questions (`shape_rounds`, `shape_questions`) ends at its
cap instead: what is still open is not dropped and not decided silently — decide each item
yourself and list it in `acceptance.md` → `## Assumed for you` (section 4), and the G1
approval is the confirmation.

## 2. Second pass: non-functional requirements, technical edge cases, packs and profile (mandatory)

First the packs, because their rules become questions of this pass:
- **Domain packs**: when the task moves money or touches a chain, propose the matching packs
  from `.claude/gh/rules/domain/` (`.claude/gh/rules/README.md`) in one `AskUserQuestion`; after "yes" write their
  import lines to `notes/packs.md` (the guard keeps `.claude/gh/PROJECT.md` closed in shape; `/gh-design`
  moves them into *Rule packs* first thing and runs `gh_models.py apply`, so reviewer and
  security-auditor move to the domain model).
- **LLM packs**: when the requirements have a component call a large language model (chat,
  generation, summarising, classification by a model, retrieval, an agent with tools) and the
  task does not say so plainly, ask once: "Does <component> call a language model?". On
  "yes", propose the `.claude/gh/rules/llm-app/` packs in one `AskUserQuestion`
  (`multiSelect`, each option: the pack and what it guards; `tool-permissions` only when the
  model can call tools or act). After "yes" their import lines go to `notes/packs.md`, like
  domain packs.
- **Security kits**: read `.claude/gh/security-kits.md` and match each kit's *Propose when*
  against the requirements, the components' profiles and the domain packs. Propose the matching
  kits not yet in `.claude/gh/PROJECT.md` → *Security kits* in one `AskUserQuestion` (`multiSelect`, each
  option: the kit, what it adds, why this task needs it; nothing matches → no question). After
  "yes": one line per kit, and the kit's sources, in `notes/packs.md`; `/gh-design` moves them into
  *Security kits* and *Approved stack* (rule 5).
  A kit whose tools are not installed (e.g. Slither) names them; they are approved in design
  with the stack. Kits only add methods to the security step; they never enable a plugin or a hook.

Then the pass itself, for what the change touches, every item with a **proposed value and
why** (the task, the domain, what is typical), asked through `AskUserQuestion` in rounds like
the interview (up to 4 per call, the proposed value the recommended option, one or two
alternatives; an answer that opens a follow-up — "a dependency is down → we queue it" → what
the user sees meanwhile, how long, what when it expires — gets it in the next round). From
the second change on, the values the earlier changes settled (in `openspec/specs/`) are the
baseline: propose them unless this change gives a reason not to. The pass covers:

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
- **The rules of the enabled packs**, in business words: domain packs (rounding, refunds, the
  moment a transfer is final, what may never happen to funds); LLM packs (what the user sees
  when the model fails or is slow, which actions need the user's confirmation, which personal
  data may go to the model provider, the spending limit per day).
- **The profile's shape additions** of every touched component, as questions about what the
  user sees: UI components (`web`, `mobile`, `desktop`) — the user flows, the screen list,
  the states of every screen (normal, empty, loading, error, no access, offline) and the
  profile's non-functional items (browsers and devices, accessibility, budgets); **worker**
  and **smart-contract** — the profile's extra questions (delivery and retries as the
  business sees them; who may call what, what may never happen to funds); **game** — the core
  loop, the goal, controls, win and lose.

```
AskUserQuestion, round 1 of the non-functional pass:
- [Latency] "What response time do we promise? The task gives no numbers."
    p95 ≤ 300 ms at 100 RPS (Recommended) | p95 ≤ 1 s at 20 RPS | No promise
- [Retry] "The same refund request arrives twice (the payer's app retried). What happens?"
    The same answer, no second refund (Recommended) | The second is rejected as a duplicate
- [Concurrent] "Two refunds of one order arrive at once. What must hold?"
    Their sum never exceeds the paid amount (Recommended) | Last one wins
- [Retention] "How long are refunds kept?"
    As long as the order, no separate rule (Recommended) | Deleted after N years
```

Each item ends in one of two ways: a requirement or scenario with numbers in THEN, or a line
under `## Not needed` in `proposal.md` with the reason. Nothing stays silent.

## 2a. Profile artefacts

From the answers of the second pass, for each touched component, still WHAT and WHY only:
- **UI components** (`web`, `mobile`, `desktop`): **low-fi wireframes**, one plain HTML file
  per screen in
  `openspec/changes/<name>/notes/wireframes/<screen>.html` (boxes, labels, real text, every
  state reachable). They are shown at G1 with the specs. A wireframe shows what is on the
  screen and what the user can do, never a visual design or a technology.
- **game**: a short game design document in `openspec/changes/<name>/notes/gdd.md` (the core
  loop, the goal, controls, what the player sees and feels, win and lose) — the first change
  writes it, later changes amend it. Game feel that needs playing is marked for the playtest
  checkpoint.

## 3. Lane

Asked in *Start*, step 5, before the interview: the lane decides how many rounds of questions
shape has and how many scenarios the specs may hold. `python3 -I .claude/gh/scripts/gh_quality.py
lane list` prints every lane — the built-in S, Q, M, L from `.claude/gh/lanes.ini` and the
team's own from `defaults.ini` — with its steps, approvals, rough time and when it fits.

One `AskUserQuestion`, one option per lane (S only when the request may be a bug), your
recommendation first and marked " (Recommended)". Each option's description says, in plain
words, what the owner gets: the steps in one line, the number of approvals, the rough time,
when it fits, and what is lighter (Q: one round of up to 8 questions, the rest assumed
for you and listed for G1, at most 8 scenarios, no builder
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
on: `lane get shape_rounds` (0 = the full interview and second pass, until the tree is
empty; 1 = the business questions, the business edge cases and the non-functional values
together in **one** round) and `lane get shape_questions` (0 = no limit; Q: 8, sent as two
`AskUserQuestion` calls of up to 4 — the first with the roots that decide the most, the
second with what their answers opened, the edge cases and the non-functional values that
matter most; every question still independent within its call). What the capped round leaves
unasked is decided by you, never silently: each item a line in `acceptance.md` → `## Assumed
for you` (section 4), counted on the G1 card; G1 approval covers them, and the owner may
overturn any. And `lane get scenario_budget` (0 = no limit; else at most that many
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
- `## Assumed for you` in `acceptance.md` (last section, after `## Status`) — what you
  decided without asking, because a lane's cap ended the interview or the owner left it to
  you ("you decide"): one line each, `- <the assumption, in behaviour words> — <why: the task,
  the domain, what is typical>`, e.g. `- A refund of 0 is refused as invalid — nothing to pay
  back; usual for payment systems`. Each assumption that sets behaviour still becomes a
  criterion or scenario like any answer; the section only says it was not asked. No `AC-n`
  is defined in it. Leave the section out when nothing was assumed.
- `notes/interview.md` — replace each `→ ?` with where the decision landed (`AC-n`,
  `AC-n.k`, a scenario ID, or `Not needed: <reason>`).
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
- `python3 -I .claude/gh/scripts/trace_check.py interview --change <name>` passes: every
  `Decision:` of `notes/interview.md` names an existing criterion, check or scenario, or
  `Not needed: <reason>`; the last `Open:` is `none`; every `## Assumed for you` line gives
  its reason.
- No open questions remain; no technology names in the specs.
- Every profile shape addition of the touched components exists (UI: flows, screen list,
  states, wireframes in `notes/wireframes/`; game: `notes/gdd.md`).
- Every item of the second pass is either in the specs or under `## Not needed`.
- `python3 -I .claude/gh/scripts/spec_lint.py --change <name>` — advisory, never blocks:
  vague words in requirements and scenarios (lists in `.claude/gh/spec-lint/`, one per
  language) and scenarios of one requirement with the same GIVEN/WHEN but another THEN. Fix
  what you can; its summary line (`spec lint: N warnings (log: …)`) goes on the card.

**G1** — the owner approves the criteria and their checks. The main document is
`acceptance.md`; `proposal.md`, the delta specs, `openspec/glossary.md` and, for UI
components, the wireframes (`notes/wireframes/*.html`; in `terminal` the card lists them with
`open <path>`) are behind it. Card: lane, the number of criteria and of mandatory checks per
user action, what is out of scope (the lines of `## Out of scope`, or "nothing left out"), the non-functional requirements with their numbers and the ones marked not
needed, open risks, the rulings made so far, the assumptions as one line with a link
("Assumed for you: 5, see acceptance.md#assumed-for-you — approving G1 accepts them; say which
to change"; no line when there are none); the `spec lint` summary line with its log path
(only when it warns); for a change touching a UI component one line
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
and `interview` after any edit.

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
