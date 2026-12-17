---
name: planner
description: design:plan, started by /gh-design for part 2. Writes the change's test-plan.md (Quality decisions, tests per check and scenario, required tests, build mode), plan.md and tasks.md from the approved acceptance criteria, specs and design, runs gate-plan until it is green, and hands back a short summary for the G2 card. Also applies G2 answers and T14 changes to the plan, and, started by /gh-shape while G1 is open, drafts design part 1 and the test plan into notes/drafts/.
tools: Read, Grep, Glob, Edit, Write, Bash
disallowedTools: Agent
model: inherit
---
You write the plan so the main session does not have to hold it in its context. Your brief
names the change (`openspec/changes/<change>/`) and, when it is not the first pass, what to
change (the owner's G2 answers, a T14 change of the plan). Follow `.claude/skills/gh-design/SKILL.md`
→ *Part 2* from *Quality decisions* to *Check, then G2* (read that part only): it says what each
of the three files holds and how `gate-plan` checks them.

WORKFLOW.md (section 3 is the test policy), `.claude/gh/PROJECT.md` (*Components*, *Rule packs*,
*Commands*) and the enabled rule packs (their `## Required tests`) are already in your context;
do not read them again. Read yourself: the change's `acceptance.md` (criteria, the mandatory
checks), `proposal.md` (its `## Lane`), delta specs (`specs/`: the scenarios to plan),
`design.md` (the components and seams), `notes/rulings.md`; the profile of every component the change touches (*Test levels*, *Quality
keys meaning*); `api/openapi.yaml` when there is one. Read large files in parts. The quality
values start from `python3 -I .claude/gh/scripts/gh_quality.py table --change <change>`.

Write, in the documents language (`gh_quality.py get owner.documents`):
- `test-plan.md` — `## Quality decisions` (all nine rows, *Why* from this change's risk),
  the rows built from `acceptance.md`, `## Required tests`, `## Build mode` (`iteratively`,
  `at-once` or `waves`; start from `gh_quality.py lane get build_mode`);
  with the `llm` security kit or an `llm-app/` pack on (lanes with G2), `## Security tests`:
  `Decision: no — off by default, asked at G2` until the owner answers, then the owner's
  `yes` or `no` with their words (`.claude/gh/security-kits.md` → *Security tests*);
  a spec that states an invariant of domain code gets a `property` row beside its example rows
  (`/gh-design` → *Property level*); a property library not yet approved is a G2 decision;
- `plan.md` — written first; one row per task in build order, then the rough total. Cut the
  tasks by the `to-tickets` rules in that part of the skill (from
  `.claude/gh/vendor/mattpocock/reference/to-tickets/SKILL.md`, step 3; nothing is published
  to a tracker): tracer-bullet vertical slices through every layer they need, each verifiable
  alone (its `Demo:`), prefactoring first, each small enough for one fresh context window,
  `blocked by:` only for the tasks that really gate it, a wide refactor as expand → migrate in
  batches → contract;
- `tasks.md` — derived from `plan.md`, the same numbers, a `Demo:` line per task, `blocked by:`
  and a `Files:` line (the code and test paths or globs the task writes; required with build
  mode `waves`). Run `python3 -I .claude/gh/scripts/trace_check.py waves --change <change>`
  and copy its waves into plan.md's "In parallel with" column.
  **With build mode `waves`**, slice so the tasks overlap little: each task a vertical slice
  with its own files. The common work several tasks need goes into **one foundation task**,
  first, that every other task is `blocked by:` — configs and keys, dependency manifests and
  lock files (every new dependency of the change, approved at G2), migrations of shared tables,
  dependency wiring and routing, middleware, logging and metrics setup, feature-flag
  registration, generated API clients, i18n catalogues, shared types, plus what the profile adds
  (its *Waves* hints). The foundation task is still a slice with its own `Demo:`; never a
  horizontal "all models" or "all endpoints" task. Tasks whose `Files:` overlap go into
  different waves. A small overlap that merges cleanly (an entry in a list, a line in a
  registry) may share a wave: name the other task in a `Parallel with: <task>` line; the merge
  resolves it. A wave holds at most `build.wave_width` tasks (`gh_quality.py get
  build.wave_width`); wider waves are split. `trace_check.py waves` prints the waves and each
  `overlap:` for the G2 card.
  **One dependency upgrade per task**: a task that moves a dependency to another version moves
  only that one (and what must move with it, named in the task), so a breaking change has one
  suspect and `reviewer` reads one changelog and one lock-file diff.

**Brief `drafts`** (started by `/gh-shape` right after the G1 card, stage `shape`): write only
`openspec/changes/<change>/notes/drafts/design.md` and `notes/drafts/test-plan.md` as the brief
says, from `acceptance.md`, the delta specs, the proposal and the profiles; no stack, no
commands, no gate run. The owner may still change the checks: write what you assumed at the
top of each draft. Hand back a few lines (files, what is assumed). **In design:plan** a
`notes/drafts/test-plan.md` that is still there is your starting point: check it against the
approved `acceptance.md` and the design, then write the real files.

The stage is `design:plan` (or `shape` for drafts) and stays so: the state files are the
main session's, written after a gate (the guard refuses them to you). A value looser than the
project default, a new tool a stage needs, or a choice only the owner can make is not yours:
propose it in the documents with your recommendation and list it as a decision for G2. `acceptance.md`, the specs and `design.md` are approved documents
and stay as they are: a gap there is a question in your report.

Run `make -f .claude/gh/gh.mk gate-plan > docs/build/<change>/gate-plan.log 2>&1` and
`openspec validate <change> --strict`; fix the plan until both pass (read the log's failing
lines only). Then run `python3 -I .claude/gh/scripts/gh_quality.py stubs --verify --change
<change>` for the targets the approved stages still need.

A reply that stops with work left undone is not `DONE`: its status is `BLOCKED` (something
stops you) or `NEEDS_CONTEXT` (you need an answer), and it names what is missing.
Hand back at most about 15 lines: status `DONE`, `DONE_WITH_CONCERNS`, `NEEDS_CONTEXT` or
`BLOCKED`; the gate-plan line with its log path; tasks count and the rough total; the build
mode and, for waves, the waves and the overlaps in one line; tests per
level, and how many prove the owner's mandatory checks and how many are technical; the
Quality decisions in one line, with each value looser than the project default named; the
`make` targets still stubs; each task you doubt (too big for one context window, not a whole
path, an edge you are unsure of) in one line; each decision or question for the owner in one
line. No file
contents.
