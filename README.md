<p align="center">
  <img src="assets/banner.jpg" alt="golden-harness — all the best practices in one place, for Claude Code" width="100%">
</p>

<p align="center">
  <a href="https://github.com/mikaevnikita/golden-harness/releases"><img src="https://img.shields.io/github/v/release/mikaevnikita/golden-harness?color=B8862B&label=release" alt="Release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/mikaevnikita/golden-harness?color=2B2B2B" alt="License"></a>
  <a href="https://docs.claude.com/en/docs/claude-code/overview"><img src="https://img.shields.io/badge/works%20with-Claude%20Code-4FA3A5" alt="Works with Claude Code"></a>
  <a href="https://github.com/mikaevnikita/golden-harness/stargazers"><img src="https://img.shields.io/github/stars/mikaevnikita/golden-harness?style=flat&color=B8862B" alt="GitHub stars"></a>
  <a href="CONTRIBUTING.md"><img src="https://img.shields.io/badge/PRs-welcome-brightgreen" alt="PRs welcome"></a>
</p>

<p align="center">
  <b>The best practices of AI coding, mixed into one workflow for Claude Code.</b><br>
  Karpathy's principles, Matt Pocock's skills, superpowers' discipline, OpenSpec specs<br>
  and Trail of Bits security audits, held together by gates the agent cannot skip.
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#features">Features</a> ·
  <a href="#how-it-compares">Comparison</a> ·
  <a href="#faq">FAQ</a> ·
  <a href="REFERENCE.md">Docs</a> ·
  <a href="PAPER.md">Goals</a>
</p>

---

## Why

The good parts already exist, but each repository brings only one of them:

- **[OpenSpec](https://github.com/Fission-AI/OpenSpec)** and **[Spec Kit](https://github.com/github/spec-kit)** give you a format for specs, but checking that the code follows them is left to prompts or add-ons.
- **[Matt Pocock's skills](https://github.com/mattpocock/skills)**, **[superpowers](https://github.com/obra/superpowers)** and the **[Karpathy guidelines](https://github.com/forrestchang/andrej-karpathy-skills)** teach the agent good habits in prompts, and the agent can still skip them.
- **[Trail of Bits](https://github.com/trailofbits/skills)** and **[OWASP](https://github.com/OWASP/secure-agent-playbook)** give you excellent security skills, but you have to wire them into your process yourself.
- Hooks, gates, mutation testing, load tests, PR conventions and model choice per step: every team builds these again, by hand.

**golden-harness puts it all together as one workflow you install with one command.** The
order of work is fixed and makes sense: what and why → how → how it is checked → code. Each step
is guarded by hooks and `make` gates, not by the agent's good will. You make the decisions at the
key points and review the code once, at the end.

## Quick start

Needs Claude Code, git, make, Python 3.9+ (the workflow's own scripts use the standard library
only; your project can be in any language) and Node ≥ 22.20 for OpenSpec.

```bash
# 1. once per machine
curl -fsSL https://raw.githubusercontent.com/mikaevnikita/golden-harness/main/install.sh | sh

# 2. in any git repository (new or existing code)
cd your-repo && claude
```

```text
> /gh-setup          one card, one yes; then languages, channel, models
  (restart Claude Code and accept the workspace trust dialog)
> /gh-shape          describe the task; the first run also sets OpenSpec up
```

From there, `/gh-status` always tells you what comes next. New to an existing codebase?
`/gh-tour` gives a guided tour of it first (read-only, any stage). To take it out: `/gh-remove` in the
repository, `golden-harness uninstall` on the machine.

## How it works

Stage by stage, with every agent, gate and borrowed method: [guide/](guide/README.md).

```mermaid
flowchart LR
    T([idea or ticket]) --> S["<b>shape</b><br/>interview, edge cases,<br/>acceptance criteria<br/>and checks in plain words"]
    S -->|"you approve"| D["<b>design</b><br/>stack, architecture,<br/>contract, test plan,<br/>work plan"]
    D -->|"you approve"| B["<b>build</b><br/>TDD in parallel waves<br/>review ∥ security<br/>autotests ∥ load"]
    B --> V["<b>verify</b><br/>acceptance · autotests<br/>performance<br/>(release texts drafted meanwhile)"]
    V -->|"findings: you approve a fix plan"| B
    V --> R["<b>release</b><br/>living docs,<br/>one clean commit"]
    R -->|"you review the code"| P([pull request])
```

- **You decide, the agents do the work.** Three approvals per change: the acceptance criteria
  and their checks, then the design and the work plan on one card, then the whole diff, once. Everything in between runs on its own.
- **Agents with narrow jobs.** 15 subagents: `test-writer` writes the tests, `implementer` makes
  them pass and never touches tests, `reviewer` and `security-auditor` only write reports;
  every finding quotes the line it is about, a script checks the quote, and a must-fix without
  that evidence does not block,
  `skeleton-builder` and `planner` write the skeleton and the plans so the main session keeps
  its context for you.
- **Nothing waits that does not have to.** Tasks that share no file are built in parallel
  waves, each agent held to its own task's files. While you read a gate, agents draft the next
  stage (design and test plan, the skeleton, the release texts); the gate's checks, review and
  security, autotests and load all run side by side.
- **Hooks and gates enforce the order.** A path guard lets each stage write only its own files;
  it fails closed, and only you can unlock it (`gh_guard.py unlock`, in your own words).
  Every task ends with `make` gates: lint, types, architecture, tests, coverage, mutation, spec
  validation. "Done" means the gate is green.
- **Size-aware.** Four lanes: **S** for a bug or a slow query (`/gh-fix`, a short plan), **Q**
  for a small feature in about an hour (one round of up to 8 questions, the rest assumed and
  listed for you, at most 8 scenarios, checked
  by a script), **M** for new behaviour, **L** for a new project or a large feature (parallel
  waves, a checkpoint after the first one). Your own lanes go in `defaults.ini`; none of them
  can drop the minimum: your approvals, RED → GREEN, the gate, one review, a clean branch.

## Features

<table>
<tr>
<td width="33%" valign="top">

### 🧭 A logical lifecycle
shape → design → build → verify → release, with your approval between them and a defined
way back from every stage. Each decision is made when there is a basis for it.

</td>
<td width="33%" valign="top">

### 📜 Spec-driven, on OpenSpec
Requirements with scenarios that become acceptance tests, living specs, ADRs, a glossary.
Compatible with colleagues who use plain OpenSpec.

</td>
<td width="33%" valign="top">

### 🔴🟢 Real TDD, enforced
Separate test and code agents; every new test must fail first, then is sealed; hooks refuse
skipped tests, lint suppressions and `--no-verify`, and a gate catches weakened tests in the diff.

</td>
</tr>
<tr>
<td valign="top">

### 🚦 Machine gates
Lint, types, architecture contracts, coverage per layer and mutation testing of the domain,
run by `make` after every task, all at the same time.

</td>
<td valign="top">

### 🔗 Traceability
Every scenario has an ID. Gates check that it has a test-plan row, a task and a test, and that
no test cites an unknown scenario.

</td>
<td valign="top">

### 🛡️ Security from the best kits
Trail of Bits (Semgrep, insecure defaults, sharp edges), the OWASP playbook and kits for web,
mobile, IaC, LLM apps and smart contracts. Each finding is checked by the fp-check method.

</td>
</tr>
<tr>
<td valign="top">

### 🧪 Autotests and load tests
Black-box E2E tests and load tests (or performance budgets for UI, games and contracts) as
approved stages, checked again in verify by independent agents.

</td>
<td valign="top">

### 📦 A clean PR
One branch per change, named the team's way (`feature/<change>` by default), squashed into one
Conventional Commit before your final review, and a short description from a template (or your
team's). No workflow files, no reports, no secrets, no "Generated with" lines.

</td>
<td valign="top">

### 🧠 The right model per step
Presets `balanced`, `max` and `economy` decide which model, effort and context window each
agent uses; your main session keeps the model you pick, and `/gh-shape` asks its context
window at the start of every change. A task that fails twice escalates to
a stronger model.

</td>
</tr>
<tr>
<td valign="top">

### 🧩 Not only backend
Seven profiles (backend, worker, web, mobile, desktop, game, smart contract) and rule packs with
required tests, including fintech and crypto.

</td>
<td valign="top">

### 🏚️ Existing code welcome
Adopt mode calls your own build commands and measures quality on the code you change. The
workflow stays on your machine, invisible to your team.

</td>
<td valign="top">

### 💬 Built for the owner
Short gate cards, questions as interactive pickers with a recommendation, separate languages
for chat, documents and commits, and optional [Plannotator](https://github.com/backnotprop/plannotator) reviews.

</td>
</tr>
<tr>
<td valign="top">

### ✅ Acceptance in plain words
You approve 10–20 acceptance criteria with their checks in plain language and mark the ones
that must have tests. Gates map every check to a scenario, a test-plan row and a test.

</td>
<td valign="top">

### ⚡ Parallel by default
Tasks are grouped into waves that share no file; test-writers, then implementers, run at once.
The path guard keeps each agent to its own task, even through the shell.

</td>
</tr>
<tr>
<td colspan="3" valign="top">

### 🏆 Borrowed from the best, with credit
- **[Karpathy guidelines](https://github.com/forrestchang/andrej-karpathy-skills):** think before coding, simplicity first, surgical changes, goal-driven execution are the first four rules every agent follows.
- **[Matt Pocock's skills](https://github.com/mattpocock/skills):** `grilling` and `grill-with-docs` for the requirements interview, `tdd` for what makes a good test, `domain-modeling` for the glossary and ADRs, `codebase-design` for deep modules, `diagnosing-bugs` for bug hunts, `code-review` for the reviewer, `to-tickets` for cutting the plan into tracer-bullet tasks, `wait-what` for the style of `/gh-explain`.
- **[superpowers](https://github.com/obra/superpowers):** red flags against excuses for skipping TDD, evidence before "done", how to receive a review, a check of the plan before code, clear report statuses.
- **[OpenSpec](https://github.com/Fission-AI/OpenSpec)** for specs, **[Trail of Bits](https://github.com/trailofbits/skills)** and **[OWASP](https://github.com/OWASP/secure-agent-playbook)** for security.

</td>
</tr>
</table>

Also included: contract-first APIs (`api/openapi.yaml`), clean architecture and the Karpathy
principles as rules, feature flag and observability packs, a perf lane that measures before it
fixes (`EXPLAIN ANALYZE`, N+1), `/gh-explain` for plain-language answers about your code, `/gh-tour` for a guided tour of a
project or a component (a layer map, a reading order, the main flows with `file:line`), and
one-command update and removal.

## How it compares

|  | golden-harness | Spec Kit | OpenSpec | BMAD Method | Kiro | superpowers | gstack | Claude Code Harness | Compound Engineering | agent-skills |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| Stage order enforced by hooks and gates, not prompts | ✅ | ◐ | ◐ | — | ◐ | — | ◐ | ◐ | — | — |
| Test-first enforced: the code agent cannot edit tests | ✅ | ◐ | — | — | — | ◐ | — | ◐ | ◐ | ◐ |
| Tests sealed after RED; skipped or weakened tests caught in the diff | ✅ | — | — | — | — | — | — | ◐ | — | — |
| Each acceptance scenario traced to a test by a script | ✅ | — | ◐ | ◐ | — | — | — | ◐ | — | — |
| Coverage and mutation thresholds as gates | ✅ | — | — | — | — | — | — | — | — | ◐ |
| Security audit, each finding re-checked | ✅ | — | — | ◐ | — | — | ◐ | ◐ | ◐ | ◐ |
| Parallel agents held to their own files by a hook | ✅ | ◐ | — | — | ◐ | ◐ | ◐ | ◐ | ◐ | — |
| Owner approves plain-words acceptance, checked at the end | ✅ | ◐ | ◐ | ◐ | ◐ | ◐ | ◐ | ✅ | ◐ | ◐ |
| No workflow files in the product repo or PR | ✅ | — | — | — | — | ◐ | ◐ | ◐ | ◐ | ◐ |
| Evals of its own agents | ◐ | — | — | — | — | ◐ | ✅ | ◐ | — | ◐ |
| Coding agents other than Claude Code | — | ✅ | ✅ | ✅ | own IDE | ✅ | ✅ | ✅ | ✅ | ✅ |

✅ built in and checked by code · ◐ partly: by prompt, advisory, opt-in, a hook that only
warns, or (evals) a set with no published results · — not offered. Spec Kit is rated on its
core: its community catalog has third-party extensions for gates, TDD, traceability and
security. BMAD is rated on Core and Method; the optional Test Architect module adds test
traceability and release gates. Checked on 2026-12-14 against each project's repository and
docs:
[Spec Kit](https://github.com/github/spec-kit),
[OpenSpec](https://github.com/Fission-AI/OpenSpec),
[BMAD Method](https://github.com/bmad-code-org/BMAD-METHOD),
[Kiro](https://kiro.dev/docs/specs/),
[superpowers](https://github.com/obra/superpowers),
[gstack](https://github.com/garrytan/gstack),
[Claude Code Harness](https://github.com/Chachamaru127/claude-code-harness),
[Compound Engineering](https://github.com/EveryInc/compound-engineering-plugin),
[agent-skills](https://github.com/addyosmani/agent-skills). Corrections are welcome.

golden-harness does not replace these projects; it stands on them. OpenSpec is the document
format; Matt Pocock's skills, the Karpathy guidelines, Trail of Bits and OWASP are vendored at
pinned commits; several techniques come from superpowers (see [Credits](#credits)).

## What's new in 3.3.1

**The borrowed methods now run as the workflow says they do.** An audit of the Trail of Bits,
OWASP, Matt Pocock, OpenSpec, Karpathy and addyosmani parts found seven places where a step
was written down but not wired in; each is fixed and tested.
- `gate-security` checks the report's coverage: one line `- <id> — Ran: <result>` or
  `— Skipped: <reason>` for insecure-defaults, semgrep or codeql, sharp-edges, the baseline
  and every enabled kit. Every candidate names its `Source:`, and every proven blocking
  finding of `security-auditor` must appear as a candidate.
- `/insecure-defaults:audit` takes one path, so it runs once per changed code root, one
  coverage line each (`- insecure-defaults — Ran: src: findings`).
- `gate-plan` requires a passing full `gate-canary` run against the current `commands.mk`;
  coverage, mutate and arch canaries name the tool's message in `expect: <regex>`, so a
  canary that breaks the build for another reason no longer counts as caught.
- `gate-review` refuses a `## Pre-existing` item whose line the change itself added.
- `test-writer` preloads the `tdd` skill and maps the glossary and ADRs to `openspec/`;
  `harness_lint` checks that every skill an agent preloads exists.
- `gate-release` skips `openspec validate --all --strict` when there are no specs and no
  changes (a project before its first archive).
- The skills `openspec init` writes to `.agents/skills/` and links from `.claude/skills/` stay
  out of git and out of the PR.

### Upgrading to 3.3.1

Run `golden-harness update`, then:
- security reports written before 3.3.1 fail `gate-security` until they have the coverage
  lines and a `Source:` per candidate;
- add `expect: <regex>` to the coverage, mutate and arch canaries and run a full
  `make -f .claude/gh/gh.mk gate-canary` once, or `gate-plan` fails.

## What's new in 3.3

**Leaner prompts that say why.**
- Agents no longer re-read WORKFLOW.md, PROJECT.md and the enabled rule packs, which are
  already in their context; each reading list says what each file is read for.
- Reviewers and `security-auditor` report every finding with `Confidence: high | medium |
  low` and read the callers and guards before calling it must-fix; `gate-review` and
  fp-check do the filtering, and only a proven must-fix blocks. An auditor candidate with low
  severity and low confidence stays in the ledger without blocking.
- Rule 1 asks the owner only when the possible readings would build something different or
  touch the contract, plan, a threshold or the stack; a smaller ambiguity becomes a recorded
  ruling.
- Each ban a hook enforces is stated once per file, with its reason; "never" lines name their
  scope (a log over about 50 lines is read by its tail, not every log).
- A task is proven done by one `gate-task` run of the orchestrator: no re-reading of the diff,
  no extra checking agent.
- The reviewer, `security-auditor` and `test-writer` prompts carry one filled example of
  their report, checked by their gate's parser in `gh-selftest`.
- A reply that stops with work left undone is `BLOCKED` or `NEEDS_CONTEXT`, never `DONE`.
- The `owner-brief` style allows one sentence before long tool work; word caps apply to cards
  only, reports read as prose.

### Upgrading to 3.3

Run `golden-harness update`. The `Confidence` field is optional, so review reports written
before 3.3 still pass `gate-review`.

## What's new in 3.2

**Gates proven to bite, a project tour, deeper backend rules.**
- **Gate canaries**: the skeleton (or the adoption baseline) gets one known violation per
  configured gate in `.claude/gh/canaries/`; `make -f .claude/gh/gh.mk gate-canary` applies
  each in a temporary worktree and expects its gate to fail, and the clean tree to pass. A
  gate that stays green on its canary is a broken gate, found before it is trusted.
- **`/gh-tour [topic]`**: a guided tour of the repository in dependency order, from the domain
  outward: the layer map, business flows traced through the code, a level per reader. Notes
  go to `docs/explain/tour-<slug>/` and refresh only what changed. `/gh-explain [question]`
  stays the short answer to one question. Adoption offers the tour at G2.
- New `backend/schema-migrations` pack (default for backend): backward-compatible
  migrations, expand then contract, batched resumable backfills, online indexes, a tested
  rollback.
- Idempotency keys in `backend/http-api` (from the operation, body hash, in-flight
  duplicates, retention), caches and connection pools in `backend/db-concurrency`.
- Performance work in `/gh-fix` and `check-perf`: at least 3 runs, a gain only beyond the
  noise, dropped attempts listed.
- `security-baseline` rules 9–12: deletes inside an allowed root, trust by author, rotate a
  leaked secret first, a scanner that exits 0 on findings fails the gate. The reviewer checks
  that code sits in the right place (should).

### Upgrading to 3.2

Run `golden-harness update`. A project with a skeleton gets canaries the next time it passes
`design:skeleton`; to add them now, ask for `skeleton-builder` to write them and run
`make -f .claude/gh/gh.mk gate-canary`. The new required tests of the backend packs can be
marked `n/a` with a reason where they do not apply.

## What's new in 3.1

**Sharper interviews, a guard that fails closed, fewer ways to cheat a gate.**
- `/gh-shape` reads Matt Pocock's grilling method from `vendor/` before the first question,
  asks only independent questions per round, stops when nothing is open and every fact is
  looked up, and roots the question tree in the business entities and their lifecycles.
  Every decision of `notes/interview.md` must land in a criterion, a check, a scenario or
  `Not needed: <reason>` (`trace_check.py interview` at G1); `plan-checker` reads the log.
- Lane Q asks up to 8 questions; what it decides for you is listed in `acceptance.md` →
  `## Assumed for you`, each with its reason, and approved with G1.
- `acceptance.md` gets a required `## Out of scope` (`- none` when nothing is left out).
- **The guard fails closed**: an error inside it blocks with what broke, and the hooks block
  on a crash or a timeout. A second, static lock (`permissions.deny`) keeps Edit and Write off
  the hooks, the workflow scripts, `vendor/` and the settings. Only you lift them:
  `gh_guard.py unlock --paths … --reason "<your words>"`, printed at session start and on the
  G4 card, closed when the stage changes.
- Subagents cannot start their own agents (`disallowedTools: Agent`, checked by
  `harness_lint`).
- More suppression markers refused (`biome-ignore`, `gitleaks:allow`, `Stryker disable`, …).
- Review: a dependency upgrade is checked against its changelog and the lock diff, one
  upgrade per task; defects the base already had go to `## Pre-existing` and never block.
- New `web/visual-consistency` pack, default for web, mobile and desktop.
- Matt Pocock's skills re-vendored at `0cf239c`.

### Upgrading to 3.1

Run `golden-harness update`: it merges the new deny rules and hook settings into your
`.claude/settings.json`, keeping your own entries. The `onFailure` hook setting needs Claude Code
2.1.295 or newer. A change already past shape keeps working, but `trace_check.py criteria`
now wants `## Out of scope` in its `acceptance.md`: add the section (or `- none`).

## What's new in 3.0

**Less of what the harness already does, more of the best practices we vendor.** Goals and
non-goals are in [PAPER.md](PAPER.md); how every stage works and where each borrowed piece is
used is in [guide/](guide/README.md).
- Every vendored skill is used somewhere or left out with a reason; CI checks it
  (`tools/vendor_usage.py`). New in use: OWASP secrets scan, dependency audit and security
  code review in the baseline kit; AISVS and the multi-agent threat model for LLM apps;
  FIASSE securability as a design checklist; CodeQL when approved; Trail of Bits
  secure-workflow checks and an audit package before mainnet for smart contracts.
- **Security tests** against prompt injection (OWASP / Arcanum taxonomy) for LLM apps: their
  own folder and agent, black-box against the app started locally, off unless you say yes at G2.
- Tasks are cut as vertical slices (Matt Pocock's `to-tickets`); the G2 card asks whether the
  size and the dependencies are right.
- `/gh-explain` re-pitches in plain words (Matt Pocock's `wait-what`).
- `/gh-shape` asks the main session's context window at the start of every change; the
  agents keep their own narrow windows.
- Removed: the timing report, the main session's model in settings (your `/model` rules),
  migrations of installs before 2.0, the `build:security` stage name; maintainer scripts moved
  out of the template to `tools/`.

### Upgrading to 3.0

3.0 updates only an install of 2.0 or newer; update an older one with a 2.x release first.
Run `golden-harness update`, then `/gh-setup update`: it removes the `model` and
`effortLevel` that 2.x wrote into `.claude/settings.local.json`. A change paused in
`build:security` must be moved to `build:review` before updating.

## What's new in 2.x (upgrading from 1.x)

**2.0: local only, one branch, a clean product.**
- The workflow always stays on your machine: its files are listed in `.git/info/exclude`, its
  hooks go to `settings.local.json`, `.gitignore` is not touched. The team mode and the
  workflow's own CI file are gone. Upgrading a team install: `golden-harness update`, then
  `/gh-setup update`; if workflow files are in git it prints a `git rm -r --cached …` command
  and runs nothing without your yes.
- One branch per change, from `/gh-shape` to the PR (`feature/<change>` by default). The agent
  squashes it into one commit before your final review; push and PR come after.
- No workflow traces in the product: no `GH_*` in your `Makefile`, no `RT:` IDs in tests, ADRs
  written for colleagues; `gate-traces` checks it.

**2.1: three approvals in plain words.**
- `acceptance.md` at the first approval: criteria and their checks in plain language, the
  mandatory ones marked by you. The test plan is built from them.
- Three approvals per change: acceptance (G1), design and plan on one card (G2), the code (G4).
- One review pass; the gates check the fixes. Legal document fixes during build through
  `gh_phase.py amend`, so the agent no longer moves stages back by hand.
- Lanes in `lanes.ini` with the new quick lane Q and lanes of your own.

**2.2: parallel work.**
- Gate checks run at the same time on any `make`.
- Task waves: tasks that share no file run in parallel; the guard holds each agent to its task.
- Review and security side by side with one fix round; drafts written while you read a gate;
  the skeleton built as soon as the stack is chosen; release texts drafted during verify.
- `skeleton-builder` and `planner` keep the main session small; the interview is saved to a file.
- Every stage and agent run is timed.

**2.3: harder to fake, easier to check.**
- Tests are sealed when RED ends (`gate-red`); `gate-tamper` catches skipped, deleted or
  weakened tests, `|| true` in build files, lowered thresholds and new ignores in the diff.
- An agent that edited code or tests after its last test run cannot finish until it reruns
  them (the done gate).
- Every review finding quotes its line; a script checks the quote, an unproven must-fix does
  not block, and the G4 card starts with the facts (gates, tests, a review ledger).
- UI end-to-end tests are on by default for web, mobile and desktop components (Playwright,
  Maestro), with a screenshot per step and console and network checks; `ui-reviewer` reads
  the evidence in verify.
- `gate-living` warns when living specs or ADRs drift from the code; rule packs for apps that
  call a language model (`rules/llm-app/`).
- Vendored skills are pinned in `MANIFEST.sha256` and scanned for hidden content in CI.

## FAQ

<details>
<summary><b>Will my team see it?</b></summary>

No. Everything of the workflow stays on your machine: its files are listed in
`.git/info/exclude`, its hooks go to `settings.local.json`, and colleagues get only code, tests,
living specs, ADRs and clean PRs. On another computer you install it again.
</details>

<details>
<summary><b>We already have a Makefile, CI and conventions. Will it change them?</b></summary>

No. Adopt mode reads the stack from the repository and calls your own commands (`make test`,
`npm run lint`, …). Your `CLAUDE.md`, build files and CI stay as they are. Before the first
change your current tests must pass; after that, quality is measured on the code a change
writes or touches, not on the old code. If your repository has a PR template, it is used.
</details>

<details>
<summary><b>Which languages does it support?</b></summary>

Any. The workflow's own scripts are Python, but the gates only call your build, test and lint
commands, and the writable paths are globs you set once. The guards know the skip markers and
lint suppressions of Python, JavaScript/TypeScript, Go, Java/Kotlin, Ruby, C#/.NET, PHP, Rust,
Swift, Dart and Solidity tests, as well as the ignore comments of common security scanners
(Semgrep, CodeQL, gitleaks, TruffleHog, detect-secrets) and mutation tools. The profiles
suggest test, mutation and architecture tools for each ecosystem.
</details>

<details>
<summary><b>Isn't this too heavy for a small fix?</b></summary>

Every change gets a lane by size. A bug or a slow query goes through `/gh-fix`: a short plan,
a test that fails on the current code, the fix, review. A small feature takes lane Q, about an
hour. The full cycle is for new behaviour.
</details>

<details>
<summary><b>Does Claude decide things for me?</b></summary>

No. Every `/gh-*` command is started by you, and every gate needs your explicit approval.
Small calls the agent makes on its own are listed as rulings on the gate cards, so you can
overturn them. New libraries and tools need your "yes" first.
</details>

<details>
<summary><b>How much does it cost in tokens?</b></summary>

More than chatting with one agent, since review, security and verification are separate agents.
Parallel waves save time, not tokens: each agent reads its own context.
The `economy` preset puts Sonnet and Haiku on most steps and keeps context windows small
(main session 200k, agents 100k); `max` uses the strongest models.
Security, autotests and load tests are switched on per change, when you approve its test plan.
</details>

<details>
<summary><b>Do I need OpenSpec?</b></summary>

Yes, OpenSpec ≥ 2.3; the first `/gh-shape` finds it or offers to install a pinned version. If
your team already uses OpenSpec, nothing of theirs changes: our rules live in our own schema
`tdd-clean`, and `openspec/config.yaml` is never edited.
</details>

<details>
<summary><b>Does it work with Cursor, Codex or other agents?</b></summary>

No. golden-harness relies on Claude Code's hooks, subagents, skills and output styles.
</details>

<details>
<summary><b>How do I remove it?</b></summary>

`/gh-remove` in the repository (your code, `openspec/` and `CLAUDE.md` stay), then
`golden-harness uninstall` on the machine.
</details>

## Docs

- [guide/](guide/README.md): how it works, stage by stage; agents, gates, guardrails and what
  we borrowed.
- [REFERENCE.md](REFERENCE.md): install options, what is added to a repository, every command,
  lanes, the guardrails, customising.
- [`WORKFLOW.md`](template/.claude/gh/WORKFLOW.md): the rules the agents follow, with stages,
  transitions and the quality bar.
- [Profiles](template/.claude/gh/profiles/), [rule packs](template/.claude/gh/rules/) and
  [security kits](template/.claude/gh/security-kits.md).

## Contributing

Issues and PRs are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md). Before a PR, run
`make -f .claude/gh/gh.mk gh-selftest` in `template/`.

## Credits

golden-harness is built on the work of others, each kept under its own licence:

- [OpenSpec](https://github.com/Fission-AI/OpenSpec): the spec format and CLI.
- [mattpocock/skills](https://github.com/mattpocock/skills): the grilling interview, TDD, domain modelling, task slicing, plain explanations (vendored, MIT).
- [Karpathy guidelines](https://github.com/forrestchang/andrej-karpathy-skills): the four coding principles (vendored, MIT).
- [Trail of Bits skills](https://github.com/trailofbits/skills): security audit and the fp-check method (vendored, CC-BY-SA-4.0).
- [OWASP Secure Agent Playbook](https://github.com/OWASP/secure-agent-playbook): security kits (vendored, CC-BY-4.0; bundled data under its own licences).
- [obra/superpowers](https://github.com/obra/superpowers) and [Probity](https://github.com/nizos/probity): techniques adapted with attribution ([THIRD_PARTY.md](template/.claude/THIRD_PARTY.md)).
- [Understand Anything](https://github.com/KnowifyLab/Understand-Anything): the method of the `/gh-tour` project tour, adapted, not vendored (MIT).

## License

golden-harness's own code and documents: see [LICENSE](LICENSE). Each folder in
`template/.claude/gh/vendor/` keeps its upstream licence and a `NOTICE.md`; keep both when you
redistribute.
