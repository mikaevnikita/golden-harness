# golden-harness — reference

The full manual: install, what goes into your repository, every command, the guardrails and how
to customise. The short tour is in [README.md](README.md).

## Overview

An engineering workflow, installed into any git repository, for building production-ready software with Claude Code agents: backend
services and workers, web, mobile and desktop apps, games, smart contracts, and projects made of
several of them.
Work happens in [OpenSpec](https://github.com/Fission-AI/OpenSpec) changes; each change goes
through **shape → design → build → verify → release**. Each decision is made when there is a
basis for it. At most three owner stops per change: the plan review (one document: what is built, how
and in what order), an optional contract and domain review, and acceptance (the code, once).
Between the stops, agents write code under TDD, and machine gates check every step: tests,
coverage, mutation testing, traceability from scenarios to tests, review and security.
Colleagues get a clean PR that contains no workflow files.

The core (stages, gates, TDD, specs with scenario IDs, review, traceability) is the same for
every kind of project. Everything kind-specific lives in **profiles**
(`.claude/gh/profiles/<kind>.md`, an index of one file per section in
`.claude/gh/profiles/<kind>/`: layers, stack slices, shape and design additions,
test levels, what the quality keys mean, observability, security, "Try it", release) and in
opt-in **rule packs** (`.claude/gh/rules/`: `common/`, one folder per profile, `domain/fintech`
and `domain/crypto`). A project lists its **components** in `.claude/gh/PROJECT.md` → *Components* (name,
path, profile, rule packs); the first `/gh-shape` detects them or asks.

### Profiles and packs

| Profile | For | Default packs (`common/*` = observability, feature-flags, security-baseline) |
|---|---|---|
| `backend` | HTTP services with a database | common/*, backend/http-api, backend/db-concurrency, backend/schema-migrations |
| `worker` | queue consumers, schedulers, batch jobs | common/*, common/external-integrations, backend/queues-workers, backend/db-concurrency, backend/schema-migrations (when it owns migrations) |
| `web` | browser apps (SPA, SSR) | common/*, web/a11y, web/web-security, web/performance, web/ui-states, web/visual-consistency, web/runtime-health, web/forms |
| `mobile` | iOS, Android, cross-platform apps | common/*, mobile/*, web/ui-states, web/visual-consistency, web/forms |
| `desktop` | Electron, Tauri, native desktop apps | common/*, desktop/*, web/ui-states, web/visual-consistency |
| `game` | Unity, Godot, Unreal, web games | common/observability, common/security-baseline, game/* |
| `smart-contract` | EVM and other on-chain programs | common/security-baseline, smart-contract/*, domain/crypto/chain-amounts, addresses, key-management |

Precedence when two packs disagree: **domain > profile > common**, recorded in an ADR. Every
pack lists required tests with stable IDs (`RT:<pack>/<slug>`); `make -f .claude/gh/gh.mk gate-plan` requires each
enabled one in the test plan (the plan names the test; test code never carries the ID) or
an `n/a` with a reason. Enabling a `domain/fintech` or
`domain/crypto` pack makes the security stage mandatory (`make -f .claude/gh/gh.mk gate-quality`).

For UI components the pipeline adds design validation: low-fi wireframes in shape, a design
system and a clickable prototype at the plan review, visual regression, accessibility (axe), breakpoints
and performance budgets in build, a `ui-reviewer` beside the reviewer, E2E tests that leave a
screenshot per WHEN/THEN step and fail on console or network errors, `ui-reviewer` again in
verify on that evidence, and `evidence/index.md` with key screenshots on the acceptance card.

---

## Install

Two steps: golden-harness goes onto your machine once, then into each repository you choose.

**1. On the machine** (needs git; the workflow needs Python 3.9+ and make):

```bash
curl -fsSL https://raw.githubusercontent.com/mikaevnikita/golden-harness/main/install.sh | sh
```

It clones the newest release into `~/.golden-harness`, links the global skill `/gh-setup`
into `~/.claude/skills/` and the command `golden-harness` into `~/.local/bin`. No repository
is touched. A given release: `… | sh -s -- --ref v3.4.1`. Working on golden-harness itself:
`./install.sh --dev` from a checkout uses that checkout instead.

| Command (terminal) | What it does |
|---|---|
| `golden-harness version` | the version on this machine |
| `golden-harness update [--ref vX.Y.Z]` | fetches the newest release (or the one given); repositories are not changed |
| `golden-harness uninstall` | removes the skill, the command and `~/.golden-harness`; repositories keep their copy |
| `golden-harness where` | the install folder |

**2. In a project folder** — in the root of a project (a git repository, or a folder `/gh-setup`
will `git init`), start Claude Code and run:

| Command | What it does |
|---|---|
| `/gh-setup` | copies the workflow from the machine's version: one card with what will happen and one question (install, the team's branch names), then installs and checks; nothing is committed |
| `/gh-setup update` | brings the repository to the machine's version (run `golden-harness update` first to get a newer one); your project files stay, files of the engine you changed are saved to `.claude/gh/backup/<old version>/` first. From 3.3 it also drops the fill-in prose of `PROJECT.md` (now in `.claude/gh/project-guide.md`; your data stays), and for a profile you edited it names the new `profiles/<kind>/<section>.md` file each edit belongs in. It updates only an install of 2.0 or newer (an older one: update with 2.x first); workflow files still in git are listed with the `git rm -r --cached` command, which runs only as a separate commit on your yes |
| `/gh-setup doctor` | checks the installation (files, hooks, settings, versions) |
| `/gh-remove` (in the repository) | removes the workflow and its `/gh-*` skills after showing what goes; your code, specs in `openspec/` and `CLAUDE.md` stay. Restart Claude Code afterwards |

Restart Claude Code afterwards (hooks, agents and rules load at session start) and run
`/gh-shape`. `/gh-setup` never goes to the network. Set `GOLDEN_HARNESS_DIR` to another
`…/template` folder to install from it instead. The installer itself is
`.claude/gh/scripts/gh_install.py` (`plan | apply | update | doctor | uninstall`, standard
library only) and can be run without the skill.

### Upgrading from 2.x

- A change paused in `build:security` must be moved to `build:review` before updating: 3.0
  has no separate security stage (`printf 'build:review\n' > .claude/phase`).
- 2.x set the main session's model (`"model"`, `"effortLevel"` in
  `.claude/settings.local.json`). `/gh-setup update` removes the two keys when they still hold
  what 2.x wrote, and says so; other values are yours and stay. From 3.0 the main session runs
  on your own model (`/model`), and `/gh-shape` asks its context window at the start of every
  change.

### What it changes in your repository

Nothing of yours. The root `CLAUDE.md`, your `.gitignore`, your `Makefile` or other build
files, your CI and your `.claude/settings.json` stay as they are. The workflow adds:

- `.claude/gh/` — the engine: rules (`WORKFLOW.md`), profiles, rule packs, gates (`gh.mk`),
  scripts, vendored skills, and the project files (`PROJECT.md`, `defaults.ini`, `paths.ini`,
  `commands.mk`);
- `.claude/rules/golden-harness.md` — one line that loads `.claude/gh/WORKFLOW.md` and
  `PROJECT.md` into every session, about 8k tokens (Claude Code reads `.claude/rules/` next to
  your own `CLAUDE.md`); the stages, build pipeline, state rules, gates and rule packs are
  files the skills and agents read when they need them;
- `.claude/agents/` (15 agents), `.claude/skills/gh-*` (the `/gh-*` commands),
  `.claude/hooks/`, `.claude/output-styles/owner-brief.md`;
- `openspec/schemas/tdd-clean/` — the OpenSpec schema of our changes.

Later, as work goes, OpenSpec documents appear in `openspec/` (see *What goes to the PR*).

A file of yours with the same path (say, your own `.claude/agents/reviewer.md`) stops the
install: it is never overwritten.

### Everything stays on your machine

There is one way to install. Nothing of the workflow is committed: in one marked block of
`.git/info/exclude` (a personal ignore list git never shares) it lists its files in `.claude/`
(all of `.claude/` when the project has nothing of its own there), the stage files
(`.claude/phase`, `.claude/change`, `.claude/fix-round`, `.claude/test-fix`),
`openspec/changes/`, `openspec/schemas/tdd-clean/`, `openspec/config.yaml` (unless your team
already tracks it), the reports in `docs/build/`, `docs/verify/`, `docs/release/`,
`docs/explain/` and `.scratch/`. Hooks and plugins go to `.claude/settings.local.json`. Only
code, tests and the lasting documents (living specs, ADRs, architecture, glossary) go to git.
On another computer you install it again.

### New project or existing code

The first `/gh-shape` asks which it is.

- **New project**: after the first design gate the skeleton is built (`.claude/gh/skeleton.md`):
  layout, a `Makefile`, CI, a green build.
- **Existing code** (adopt, `.claude/gh/adopt.md`): the stack and commands are read from the
  repository; `.claude/gh/commands.mk` calls your own commands (`make test`, `npm run lint`,
  ...); a baseline run must be green before the first change (red → it stops and tells you);
  quality thresholds apply to the code a change writes or touches, measured against the base
  branch (diff coverage, incremental mutation, lint and types on changed files); old code is
  not made to meet the bar. `openspec/architecture.md` records how the code is laid out now
  and where new code goes.

## What is inside

```
.claude/
├── rules/golden-harness.md   loads the workflow into every session
├── gh/
│   ├── WORKFLOW.md           rules: Karpathy principles, clean architecture, quality bar,
│   │                         owner stops, git; an index of workflow/
│   ├── workflow/             read on demand: stages.md (stages, lanes, T1–T17), build.md,
│   │                         state.md (state, guard, rulings), gates.md
│   ├── PROJECT.md            per project (data only): task, components, rule packs, approved
│   │                         stack, commands, autotests/load setup, release exclusions
│   ├── project-guide.md      how each section of PROJECT.md is filled
│   ├── commands.mk           project targets: build lint types arch test test-fast mutate
│   │                         mutate-incr autotests loadtests securitytests (may call your own build)
│   ├── gh.mk                 gates built from them: gate-fast gate-quality gate-contract
│   │                         gate-task gate-plan gate-trace gate-traces gate-verify
│   │                         gate-red gate-tamper gate-living gate-release gate-security
│   │                         gate-review gate-canary gate-verify-fast gate-guard
│   │                         gh-selftest
│   │                         (`make -f .claude/gh/gh.mk <gate>`)
│   ├── defaults.ini          languages, channel, models, project kind, quality defaults,
│   │                         your own lanes ([lane.<name>])
│   ├── lanes.ini             the built-in lanes bug, small, medium, large, chore: steps, starting
│   │                         values, verify depth, rough size
│   ├── paths.ini             writable paths of the stack (filled with the skeleton or adopt)
│   ├── suppressions.txt      lint suppressions approved by an ADR
│   ├── adr-format.md         our ADR lines on top of the vendored format: Status, Covers,
│   │                         Stale when (new ADRs only)
│   ├── profiles/             backend, worker, web, mobile, desktop, game, smart-contract:
│   │                         <kind>.md (index) + <kind>/ (one file per section)
│   ├── rules/                opt-in rule packs (README.md: format, enabling, precedence):
│   │                         common/, backend/, web/, mobile/, desktop/, game/,
│   │                         smart-contract/, domain/fintech/, domain/crypto/
│   ├── bootstrap.md          first /gh-shape; skeleton.md (new) and adopt.md (existing)
│   ├── owner-gate.md         gate protocol; security-kits.md (opt-in security methods:
│   │                         the catalogue; security-kits/ the part each step reads)
│   ├── ci/                   ci.yml (project checks, copied with the skeleton)
│   ├── scripts/              gh_install.py, gh_quality.py, gh_models.py, trace_check.py,
│   │                         security_check.py, review_check.py (finding evidence and
│   │                         outcomes), release_clean.py, product_traces.py,
│   │                         gh_phase.py (stage moves back, the amend window),
│   │                         gh_timing.py (the subagents that run now),
│   │                         evidence_index.py (UI test evidence page),
│   │                         with their tests
│   ├── vendor/               third-party skills, unchanged, with NOTICE files: trailofbits,
│   │                         mattpocock, owasp, karpathy; MANIFEST.sha256 (sums of every file);
│   │                         SOURCES.json (upstream paths and commits per vendor)
│   └── install.ini, installed.txt   what was installed (written by the installer)
├── agents/                   domain-scaffolder, test-writer, implementer, merger, reviewer, ui-reviewer,
│                             security-auditor, autotest-writer, loadtest-writer, securitytest-writer,
│                             check-acceptance, check-autotests, check-perf, plan-checker,
│                             skeleton-builder, planner (they write design:skeleton and
│                             design:plan so the main session keeps its context; the skeleton
│                             is built ahead in design once the stack is chosen)
├── skills/gh-*/              the /gh-* commands
├── hooks/                    guard_paths.py (writable paths per stage; fails closed), session_start.py,
│                             done_gate.py (no finish with untested edits); SubagentStart runs
│                             gh_timing.py hook, the done gate drops the subagent on SubagentStop
├── output-styles/owner-brief.md   the gate-card format for every message to you
├── timing.json               the subagents that run now and their transcripts (gh_timing.py)
├── done-gate.json            who changed code or tests after their last test run
├── guard-unlock.json         your open unlock of the guard (gh_guard.py; guard-log: every unlock and lock)
├── wave, wave-agents.json   the wave being built and its agents (build mode waves)
├── waiting.json             build tasks that wait for your answer (gh_wave.py wait)
├── worktrees/              a parallel wave's git worktrees, one per task (build mode waves)
└── phase, change, fix-round, amend, phase-log   workflow state (shell only, after a gate)
openspec/                     every project document: living specs, adr/, architecture.md,
                              security-model.md, glossary.md (when needed); changes/ (working
                              documents) and schemas/tdd-clean (proposal → specs → design →
                              test-plan → tasks) stay out of PRs
```

This repository holds the template in `template/`, the `/gh-setup` skill in
`skills/gh-setup/`, the `golden-harness` command in `bin/` and `install.sh`. `tools/` holds the
maintainers' scripts, never installed: `vendor_check.py` (vendor manifest and prompt scan),
`vendor_update.py` (re-vendor from upstream) and `harness_lint.py` (static checks of the
template), with their tests.

## Requirements

Claude Code, git, make, Python 3.9+ for the workflow's own hooks and scripts (standard library
only; the project itself may use any language), Docker where the profile asks for it, and
OpenSpec ≥ 2.3 (Node ≥ 22.20). The first `/gh-shape` finds OpenSpec or offers to install a pinned
version. For the `plannotator` owner channel you also need
[Plannotator](https://github.com/backnotprop/plannotator) with its Claude Code integration.

## First run

1. `/gh-setup` in the repository, then restart Claude Code and **accept the workspace trust
   dialog** (without it the hooks and the vendored marketplaces do not load). The session
   prints `Workflow stage: init`.
2. Put the task statement into the repository (for example `REQ.MD`), or describe it in chat.
3. Run `/gh-shape`. There is no separate setup stage: the first run asks new project or
   existing code, the languages, the owner channel, the models preset and the agents' context
   windows, checks or installs OpenSpec and the `tdd-clean` schema, and fills `.claude/gh/PROJECT.md` → *Components*
   (detected from the repository, or asked) with each profile's default rule packs. Then it
   proposes the scope and the name of the first change and goes straight to the requirements
   interview. Everything else is decided when it is needed:
   - the stack (new project), domain model, DB schema and contract in `/gh-design` part 1
     (the stack asked slice by slice, the rest shown at the plan review);
   - the skeleton (new project) or the adoption (existing code) right after the first design;
   - tests, thresholds, stages, the TDD cycle and the work plan in `/gh-design` part 2 (the plan review).
     The first change's values become the project defaults.
4. Check: `/plugin` lists the `trailofbits-vendored` and `mattpocock-vendored` marketplaces. Their
   plugins stay off (their descriptions would load into every session): the Trail of Bits
   security plugins are turned on by `gh_quality.py plugins` once a change runs the security
   step, then `/reload-plugins`. If the same plugins are also installed at user level,
   uninstall those copies so skill names do not clash.

### A repository that already uses OpenSpec

The workflow leaves alone your `openspec/specs/`, `changes/`, `config.yaml`, default schema
and installed OpenSpec skills. It never edits `openspec/config.yaml`: OpenSpec applies the
`rules` there to every schema, so colleagues who use OpenSpec their own way would get ours.
Our rules live inside our schema `tdd-clean` instead, and only our changes use it.

Our changes use `--schema tdd-clean` and stay valid OpenSpec changes, so a colleague without
this workflow can validate and archive them with plain OpenSpec. Our commands are `/gh-*`, so
they never clash with `/openspec-*`.

## Day-to-day

Run `/gh-status` whenever you are unsure what comes next.

| Command | Stage | You do | Result |
|---|---|---|---|
| `/gh-shape` | init (first run) → shape | first run: language and channel; then the start screen (the lane, with its stops and size, and the setup list: security, UI tests, API autotests, load, mutation, parallel build, a contract and domain review, each with a recommendation) and the main session's context window (200k, 400k or 1m); then the interview (the vendored `grill-with-docs` method: rounds of independent questions over the business entities and their lifecycles, each with a recommendation) with business edge cases, non-functional requirements, technical edge cases and the enabled packs' rules; every round offers "Enough questions — decide the rest yourself"; at the end one "here is what I understood, right?" (not an approval) | no stop: `acceptance.md` (criteria `AC-n` grouped by what the user does, each with an example and its checks in plain words, the mandatory ones proposed; `## Assumed for you` lists what was decided without asking), `proposal.md` with `## Lane` and `## Setup`, delta specs whose scenarios name their criteria, `openspec/glossary.md`; then on to design by itself |
| `/gh-design` (part 1) | design | only real trade-offs: the stack of the first change, a new library | no stop, shown at the plan review: `design.md` (first change: the stack, chosen slice by slice; domain model, interfaces, DB schema, transactions, observability, rollout and the feature flag, threats), ADRs, `api/openapi.yaml` |
| (automatic, once) | design:skeleton | nothing | layout, `make` targets, CI, green skeleton (built in the background as soon as the stack is chosen); shown at the plan review |
| `/gh-design` (part 2) | design:plan | read `review.md`, answer the decisions, comment | **Plan review**: one document, `openspec/changes/<change>/review.md` (decisions waiting for you, what and why, acceptance criteria, test scenarios, stack, how it is built, edge cases, checks and thresholds, tasks and waves, decided for you), assembled from `test-plan.md` (Quality decisions; one test per mandatory check, technical tests apart; build mode), `plan.md`, `tasks.md` (tracer-bullet vertical slices, mattpocock `to-tickets`, with a `Demo:`, `blocked by:` and `Files:` per task, and a `Wires:` line that connects each wave's work to the real program) and the design; `plan-checker` once before it (medium, large); after your comments one agent updates the sources, `gate-plan` reruns and you get "what I changed", then build starts. Optional, chosen at the start: the **contract and domain review** (`contract-review.md`) |
| `/gh-build [task]` | build | nothing; large lane: an interim demo after the first task or wave (not an approval) | scaffold once → TDD per task (or per wave) (waves: each wave built in worktrees and merged by `merger`) → review ∥ security, once every task is done, with one fix round for both → autotests ∥ load tests, each step checked by a machine gate |
| `/gh-verify` | verify | nothing | check-acceptance ∥ check-autotests ∥ check-perf in `docs/verify/<change>/round-N/` (small lane: `gate-verify-fast`); findings fixed in automatic rounds, at most 2; meanwhile the release drafts (README, CHANGELOG, `pr.md`, living-doc merges) in `docs/release/<change>/drafts/`, used by `/gh-release` on PASS |
| `/gh-fix …` | idle / verify | the short plan review, then acceptance | a bug, perf or refactor change in the bug lane (refactor: guard tests sealed by `gate-guard`, no RED), an investigation only, or a fix round after verify |
| `/gh-chore …` | idle → release | acceptance only | work no user sees (a dependency, CI, a linter or its config, config files, docs, a Docker image) in the chore lane: one or two questions, no specs, design or plan review; `gate-guard` (the existing tests, build and lint pass before the change, the tests sealed), small tasks each closed by `gate-task`, one review pass, the short acceptance card; a behaviour change moves it to bug or small |
| `/gh-release` | release | review the code once, run "Try it", the PR text | **Acceptance**: README/CHANGELOG, the change's branch checked and squashed into one commit, "Try it", the check results, review findings, "verify found N, fixed in K rounds"; the approval names the commit; then archive, push and PR |
| `/gh-explain [question]` | any | — | a plain-language explanation of how something works (context first, then Simplified Technical English in the glossary's words; re-pitched when it did not land), with `file:line` links; long ones in `docs/explain/` |
| `/gh-tour [what to tour]` | any | pick the reader (and the scope, when none given) | a guided tour of the project, a component or an area: a Mermaid layer map, a reading order from the domain outward, the main flows step by step with `file:line`, terms, where to change what, pitfalls, `/gh-explain` questions for depth; one file `docs/explain/<date>-tour-<slug>.md` with its commit, refreshed on the next run only for what changed |
| `/gh-status [cancel]` | any | — | one screen: stage, change, lane, progress, next step |
| `/gh-remove [--purge]` | any | confirm | takes the workflow out of the repository; code, `openspec/` and `CLAUDE.md` stay |

All commands are owner-only (`disable-model-invocation: true`): Claude never starts a stage on
its own. You review code **once, at acceptance**, over the full diff. During build, machine gates and
the review and security agents hold quality.

### Lanes

| Lane | When | Owner stops and size |
|---|---|---|
| bug | defect, slow query or endpoint, small fix, refactor | `/gh-fix` (it asks what is broken): the short plan review, then acceptance; 1-2 tasks; starts with no autotests or load; steps in `.claude/skills/gh-fix/SKILL.md` |
| small | a small, low-risk feature or tweak | plan review and acceptance; 1-3 tasks; no builder check; verify is `gate-verify-fast` (every scenario has a test, and the planned tests ran and passed); starts with no mutation, security, autotests or load |
| medium | new or changed behaviour in an existing system | plan review and acceptance; 3-8 tasks; full cycle; parallel waves when tasks do not overlap; verification stages as chosen in the setup (UI E2E starts on for a UI component) |
| large | new project or large feature | plan review, acceptance and an interim demo; 8 or more tasks in several waves; full cycle (a new project's first change also picks the stack and builds the skeleton); all verification stages proposed |
| chore | no user-facing behaviour: a dependency, CI, a linter or its config, config files, docs, a Docker image | `/gh-chore`: acceptance only; 1-3 tasks; no specs, design, plan review, RED, builder check or verify; the existing tests, build and lint pass before the change and the tests stay unchanged; steps in `.claude/skills/gh-chore/SKILL.md` |

`/gh-shape` proposes the lane first, with its stops and size in plain words, and the setup
list beside it; your choices go to `proposal.md` → `## Setup`. The lanes are described in
`.claude/gh/lanes.ini` (steps, starting quality values, builder check, verify depth, build
mode, rough size); `python3 -I .claude/gh/scripts/gh_quality.py lane list` prints them. A lane
of your own — `gh_quality.py lane define <name> from=small security=yes` — is saved in
`defaults.ini` and offered from then on. No lane can drop the minimum: the plan review,
acceptance, a failing test first (except a refactor), the task gate, one review pass and the
branch check before the PR (the command refuses such a lane). The chore lane keeps its own
minimum: acceptance, the guard, the task gate, one review pass and the branch check. Older changes keep working: the
letters S, Q, M and L read as bug, small, medium and large, and earlier status lines still
read.

### Bugs, slow queries and debugging

`/gh-fix "<what is wrong>"` handles a bug, a slow query or endpoint, or only a question; it
says which kind it took. Each starts with the root cause or a measurement, then the short plan
review, a test that fails now (a refactor: guard tests that pass, sealed by `gate-guard`),
the fix, review and acceptance. Details:
[guide/stages/fix.md](guide/stages/fix.md).

### What goes to the PR

The PR is one commit with code, tests and the documents that stay true: living specs, ADRs,
`openspec/architecture.md`, `openspec/security-model.md` and the glossary. The change's
working documents, reports and `.claude/` stay on your computer. No AI attribution lines.
Details: [guide/stages/release.md](guide/stages/release.md#what-goes-to-the-pr).

### Going back

T13 (verify findings, `/gh-fix`), T14 (back to design or the plan during build), T15 (back to
shape for a wrong requirement), T17 (`/gh-status cancel`). The table:
[guide/README.md](guide/README.md#going-back); all transitions: `.claude/gh/workflow/stages.md`.

### Owner channel

`/gh-setup` asks for the channel right after the install. To switch later:
`python3 .claude/gh/scripts/gh_quality.py set owner.channel terminal` (or `plannotator`).

Every question in the chat — the interview, edge cases, non-functional values, decisions of
the plan review — comes as Claude Code's interactive picker (`AskUserQuestion`, up to 4 at a time, only
questions that do not depend on each other's answers, the recommendation first, "Other" to type your own), never as a list you answer by typing.

- **plannotator**: documents open in an annotate session, the code at acceptance in a review
  session.
  Decisions appear as `:::question` blocks. Only Approve passes the stop.
- **terminal**:
  - a card in chat with file paths;
  - decisions as interactive questions (`AskUserQuestion`), the recommendation first;
  - at acceptance, `git diff --stat`, 3–7 "look here" points and "Try it" commands;
  - the last question "Approve?" → `Approve` passes the stop.

Each message in either channel is a short card:
- the conclusion first;
- at most 5 bullets;
- decisions listed in one line each, then asked interactively;
- links to files;
- about 15 lines.

Reports and logs stay in files.

### Quality decisions and project defaults

Tests, thresholds, verification stages and the TDD cycle are decided at the **plan review** of
each change (starting from the setup chosen at the start), after the requirements and the architecture are known and before any code. They live
in `test-plan.md` → `## Quality decisions` (nine keys). The first change's values become the
project defaults in `.claude/gh/defaults.ini`; later changes start from them (with the
starting values of their lane, e.g. small turns mutation off), and bug-lane fixes use them
without autotests or load. A value looser than the project default (a lower threshold, a
stage turned off) is named in the plan review as your call; `make -f .claude/gh/gh.mk gate-quality` lists it.

UI E2E tests are on by default: a change that touches a `web`, `mobile` or `desktop`
component starts with `stages.autotests = yes` (agent-written Playwright or device-driver
tests per scenario, a screenshot per step, runtime-health checks). The bug and small lanes start
with them off. Turn them off for one change in the setup or at the plan review, or for the project with
`python3 -I .claude/gh/scripts/gh_quality.py set project.ui_autotests off`.

TDD is always on. `tdd_cycle = task` (default) writes a task's tests, then its code;
`tdd_cycle = test` goes one test at a time — slower, so you turn it on at the plan review.

### Languages

`/gh-setup` asks three languages right after the install, each on its own: **chat** (messages and
cards), **documents** (proposal, specs, design, test plan, ADRs, glossary, reports) and
**commits** (commit messages, the PR text, CHANGELOG; the Conventional Commits type and scope
stay English). They are printed at every session start; change one with
`python3 -I .claude/gh/scripts/gh_quality.py set owner.commits ru`. Code, identifiers, test
names and comments are always English; README keeps the language it is written in. In Russian
specs the OpenSpec structure stays English (headings, SHALL / MUST, WHEN / THEN), and so do
the requirement and scenario names, which give the scenario IDs
(`bulk-payments/execute-bulk-payment/example-from-the-task`); the text under them is Russian.

## Guardrails

In short (details in [guide/guardrails.md](guide/guardrails.md) and
[guide/gates.md](guide/gates.md)):

- **Path guard.** Each stage, and each agent in it, writes only its own paths
  (`guard_paths.py`, `.claude/gh/paths.ini`). It refuses skip markers, suppressions, weaker
  build settings and `--no-verify`, and reverts shell writes that break these rules. It
  fails closed: an error inside it blocks with what broke and how you unlock; the hooks block
  on a crash or a timeout (`"onFailure": "block"`), and `permissions.deny` in the settings
  closes the hooks, the engine's scripts, `vendor/` and the settings files to Edit and Write.
- **Your unlock.** When you ask for it in your own words, the main session runs
  `python3 -I .claude/gh/scripts/gh_guard.py unlock --paths <globs> --reason "<your words>"`
  (`'*'` when the guard itself is broken; `lock` and `status` too). It opens the listed paths
  and lifts the deny rules they touch until the stage changes or `lock`; the session start
  prints it and the acceptance card names it. A subagent can never run it.
- **Subagents spawn no agents.** Every agent file has `disallowedTools: Agent`
  (`harness_lint.py` checks it).
- **No fake green.** RED ends with `gate-red`, which seals the tests (a refactor:
  and a chore: `gate-guard` seals its guard tests); `gate-tamper` fails on a
  weakened, skipped or changed sealed test, an ignored failure or a lowered threshold.
- **Proof, not claims.** Agents end with a status and pair each claim with its proof; small
  calls are rulings, shown in the plan review and on the acceptance card.
- **Done gate.** An agent cannot finish with code or tests changed after its last test run.
- **Traceability.** Every scenario ID has a plan row, a task and a test (`gate-plan`,
  `gate-trace`, `gate-living`); no workflow word in the product (`gate-traces`).
- **Quality bar.** Coverage, mutation, lint, types and architecture per the change's quality
  decisions.
- **Clean PR.** One branch per change; `gate-release` checks it and the branch is squashed
  into one commit you review at acceptance.
- **New dependencies** need your explicit "yes" and a row in *Approved stack*.

## Customising

Edit the template in `template/` of a golden-harness checkout and install from it
(start Claude Code with `GOLDEN_HARNESS_DIR=<checkout>` set, then `/gh-setup update`); changes made in a project's copy of an
engine file are kept as local changes and saved to the backup on update.

- Rules for every project: `.claude/gh/WORKFLOW.md` (always loaded; keep it short) and the
  on-demand parts in `.claude/gh/workflow/`. Kind-specific rules: a profile in
  `.claude/gh/profiles/`: an index `<kind>.md` (*When*, the section files, *Default rule
  packs*) and the 12 section files in `<kind>/`, named like the existing ones. Rule packs: a file in
  `.claude/gh/rules/<folder>/` with the four sections *Rules*, *Required tests* (`RT:` IDs),
  *Tooling*, *Review checklist* (`.claude/gh/rules/README.md`).
- Stage procedures: `.claude/skills/gh-*/SKILL.md`. Gate protocol: `.claude/gh/owner-gate.md`.
- Parallel checks: `gate-task` and `gate-verify` run lint, types, arch, test and mutation at
  the same time (`make -j`, with any make, the macOS 3.81 one too; each check writes its own
  log, printed whole in a fixed order when all have ended). `GH_SERIAL` in `.claude/gh/commands.mk` lists the targets that run
  alone after the rest (by default the mutation ones, until a tool that works on a copy is
  chosen); `GH_PARALLEL=no` turns it off.
- Writable paths of the stack: `.claude/gh/paths.ini` in the project. Workflow paths per stage:
  `ALLOWED` in `.claude/hooks/guard_paths.py`. Run `make -f .claude/gh/gh.mk gh-selftest`
  after changing it.
- Artifacts and their templates: `openspec/schemas/tdd-clean/`. Run
  `openspec schema validate tdd-clean` afterwards.
- Vendored skills: re-vendor from upstream and never edit them in place.
  `python3 tools/vendor_update.py <vendor> <upstream> <commit>` in the
  golden-harness repository copies the paths `vendor/SOURCES.json` names, updates the commit in
  `NOTICE.md` and `THIRD_PARTY.md`, refreshes `vendor/MANIFEST.sha256` and prints only the scan
  findings that are new (`CONTRIBUTING.md`); CI's `check` fails on any
  vendored file the manifest does not match, and on hidden content (invisible or bidi
  Unicode, `curl | sh`, long base64, `.mcp.json` or `hooks.json`) in vendored files and in
  our own agents and skills.

## Licences

The workflow files are yours. Each `.claude/gh/vendor/` folder keeps the upstream `LICENSE` and a
`NOTICE.md`; keep both when you redistribute. `.claude/gh/vendor/trailofbits/` is under CC-BY-SA-4.0.
What each vendored unit is, where the workflow uses it and under which licence:
[guide/borrowed.md](guide/borrowed.md).
