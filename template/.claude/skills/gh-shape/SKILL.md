---
name: gh-shape
description: Stage shape - create a change and work out WHAT and WHY with the owner. The first run in a repository sets OpenSpec and the components up (languages, channel and models are asked by /gh-setup). Then the grill-with-docs interview with the business edge cases of every requirement (with proposed answers), a second pass over non-functional requirements and technical edge cases (one batch with proposed values), the lane, proposal.md and delta specs whose scenarios are the acceptance criteria, openspec/glossary.md, and a builder check. Ends at G1.
argument-hint: "[optional: what to build, in any words]"
disable-model-invocation: true
---

Preconditions, by the current stage:
- `init` or no `.claude/phase` (a fresh repository): do `.claude/gh/bootstrap.md` first (OpenSpec,
  components and profiles, then `idle`; the owner settings only if `/gh-setup` left them empty), then start the change below.
- `idle`: start a new change (*Start* below). No argument is needed; anything in `$ARGUMENTS`
  is the owner's description of what to build.
- `shape` with the same change: resume where the files show you stopped.
- `design`, `design:plan`, `build:*` or `verify` (**T15**, the owner says a requirement is
  wrong or ambiguous): keep the change, `printf 'shape\n' > .claude/phase`, fix only the
  affected delta specs, then G1 again for what changed. After G1 go back to design (G2a and
  G2b again for what the spec change touches).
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

## 1. Interview: business requirements and business edge cases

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
your summary of it), `notes/interview.md` (questions, answers, what the task already
answered), `notes/for-design.md`, `notes/adr-drafts.md`. Never write notes into
`.claude/gh/PROJECT.md`: its *Task* and *Domain notes* are filled only by
`.claude/gh/bootstrap.md` on the first run, and the guard refuses that file in shape.

**Shape asks only WHAT and WHY, never HOW.** Every question is about behaviour the owner or a
user of the service can see: rules, limits, who may do what, what the user gets in each case.
Never ask about tables, columns, the DB schema, indexes, locks, endpoints and their paths,
status codes, libraries, layers or the code structure: they are decided in `/gh-design`
(G2a), where you propose them yourself. If such a question comes to mind, rephrase it as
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
- **Security kits**: read `.claude/gh/security-kits.md` and match each kit's *Propose when*
  against the requirements, the components' profiles and the domain packs. Propose the matching
  kits not yet in `.claude/gh/PROJECT.md` → *Security kits* in one `AskUserQuestion` (`multiSelect`, each
  option: the kit, what it adds, why this task needs it; nothing matches → no question). After
  "yes": one line per kit, and the kit's sources, in `notes/packs.md`; `/gh-design` moves them into
  *Security kits* and *Approved stack* (rule 5).
  A kit whose tools are not installed (e.g. Slither) names them; they are approved in design
  with the stack. Kits only add methods to build:security; they never enable a plugin or a hook.

## 3. Lane

One `AskUserQuestion` (your proposal first, marked recommended): S (defect or refactor without behaviour change — then stop and
suggest `/gh-fix` instead), M (feature in an existing system), L (new project or
large feature).

## 4. Write

For each artifact, get its instructions and template with
`openspec instructions <artifact> --change <name> --json` and follow them (context and rules
are constraints, not text to copy). In the documents language:

- `proposal.md` — why (with a `Ticket:` line when the owner named an issue link; ask once if
  the request reads like a ticket), what changes, capabilities (new and modified), **Lane**,
  impact, `## Not needed`.
- `specs/<capability>/spec.md` — a new capability starts with `## Purpose`; then delta
  sections; every requirement SHALL/MUST with its scenarios WHEN/THEN. **The scenarios are the
  acceptance criteria**: the normal case, every accepted business edge case, every
  non-functional limit with its number; each gets an ID, a test and an acceptance check later.
  MODIFIED copies the whole requirement from `openspec/specs/` and edits it; no technology
  names. In a Russian spec the headings, SHALL / MUST and **WHEN** / **THEN** / **AND** stay
  English ("Система SHALL …"); the capability directory is English kebab-case; requirement and
  scenario names are short English phrases (they give the IDs); the text under them is in the documents language.
- `openspec/glossary.md` — only when the interview settled a domain term that is ambiguous or
  means something special here (created with the first such term); ordinary words stay out.

## 5. Builder check

Before G1, start the `plan-checker` agent with the change name, in the background, and tell the
owner in plain words what happens, for example: "I gave the requirements to a second agent that
reads them as a developer who has to build from them and cannot ask us anything. It looks for
places where a wrong guess would change the result. Nothing to answer meanwhile; then I bring
the few questions only you can answer and show the requirements for approval." Sort its
questions into three piles:
- **already answered** by the interview or the project → write the answer into the spec (or
  the proposal);
- **minor** — a sensible builder could settle it without changing what gets built → settle it
  yourself, write it in, and add it to `notes/rulings.md` (see `/gh-build`, *Rulings*);
- **the owner's** — only the owner can answer, and the answer changes what gets built.
Ask the owner's pile with `AskUserQuestion` (up to 4 per call, most important first, your
recommendation the first option), write the answers in, then go to the checks. This is the only
round the check produces; `nothing important left` → straight on.

## Check, then G1

- `openspec validate <name> --strict` passes; `python3 -I .claude/gh/scripts/trace_check.py ids --change
  <name>` lists the scenario IDs (each requirement has one or more) and reports no name
  without an ID.
- Every new capability has a `## Purpose` of at least 50 characters (strict validation of
  the living spec rejects a missing or shorter one after archive).
- No open questions remain; no technology names in the specs.
- Every profile shape addition of the touched components exists (UI: flows, screen list,
  states, wireframes in `notes/wireframes/`; game: `notes/gdd.md`).
- Every item of the second pass is either in the specs or under `## Not needed`.

**G1** — card: lane, capabilities, requirements with their number of scenarios (acceptance
criteria), the business edge cases per requirement (one line each), the non-functional
requirements with their numbers and the ones marked not needed, open risks, the calls you made
after the builder check (the rulings, so the owner can check them while reading). Open
`proposal.md`, the delta specs, `openspec/glossary.md` and, for UI components, the wireframes
(`notes/wireframes/*.html`; in `terminal` the card lists them with `open <path>`) per
`.claude/gh/owner-gate.md`. After
approval: `Status: accepted by owner, <date>` at the end of `proposal.md`,
`printf 'design\n' > .claude/phase`, next command `/gh-design`.
