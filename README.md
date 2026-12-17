<p align="center">
  <img src="assets/banner.jpg" alt="golden-harness: all the best practices for agentic coding" width="100%">
</p>

<p align="center">
  <a href="https://github.com/mikaevnikita/golden-harness/releases"><img src="https://img.shields.io/github/v/release/mikaevnikita/golden-harness?color=B8862B&label=release" alt="Release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/mikaevnikita/golden-harness?color=2B2B2B" alt="License"></a>
  <a href="https://docs.claude.com/en/docs/claude-code/overview"><img src="https://img.shields.io/badge/works%20with-Claude%20Code-4FA3A5" alt="Works with Claude Code"></a>
  <a href="https://github.com/mikaevnikita/golden-harness/stargazers"><img src="https://img.shields.io/github/stars/mikaevnikita/golden-harness?style=flat&color=B8862B" alt="GitHub stars"></a>
  <a href="CONTRIBUTING.md"><img src="https://img.shields.io/badge/PRs-welcome-brightgreen" alt="PRs welcome"></a>
</p>

<p align="center">
  <b>All the best practices of agentic engineering mixed in one workflow for production-grade code.</b><br>
  It combines Karpathy's principles, Matt Pocock's skills, obra/superpowers, OpenSpec, Addy Osmani's skills, Trail of Bits, OWASP and Clean architecture backed by strong TDD<br>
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

- [OpenSpec](https://github.com/Fission-AI/OpenSpec) and [Spec Kit](https://github.com/github/spec-kit) give you a format for specs. Checking that the code follows them is left to prompts or add-ons.
- [Matt Pocock's skills](https://github.com/mattpocock/skills), [superpowers](https://github.com/obra/superpowers) and the [Karpathy guidelines](https://github.com/forrestchang/andrej-karpathy-skills) teach the agent good habits in prompts, and the agent can still skip them.
- [Trail of Bits](https://github.com/trailofbits/skills) and [OWASP](https://github.com/OWASP/secure-agent-playbook) give you strong security skills, but you wire them into your process yourself.
- Hooks, gates, mutation testing, load tests, PR conventions and model choice per step: every team builds these again by hand.

golden-harness combines them into one workflow that you install with one command. The order of
work is fixed: what and why, then how, then how it is checked, then code. Hooks and `make` gates
enforce each step, so the order does not depend on the agent following a prompt. You make the
decisions at the key points and review the code once, at the end.

## Quick start

You need Claude Code, git, make, Python 3.9+ and Node ≥ 22.20 for OpenSpec. The workflow's own
scripts use only the Python standard library, and your project can be in any language.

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

After that, `/gh-status` tells you what comes next. In a codebase you don't know yet, start with
`/gh-tour`, a read-only guided tour that works at any stage. To take the workflow out, run
`/gh-remove` in the repository and `golden-harness uninstall` on the machine.

## How it works

The [guide/](guide/README.md) covers each stage with its agents, gates and borrowed methods.

```mermaid
flowchart LR
    T([idea or ticket]) --> S["<b>shape</b><br/>interview, edge cases,<br/>acceptance criteria<br/>and checks in plain words"]
    S -->|"right?"| D["<b>design</b><br/>stack, architecture,<br/>contract, test plan,<br/>work plan"]
    D -->|"you: plan review"| B["<b>build</b><br/>TDD in parallel waves<br/>review ∥ security<br/>autotests ∥ load"]
    B --> V["<b>verify</b><br/>acceptance · autotests<br/>performance<br/>(release texts drafted meanwhile)"]
    V -->|"findings: fixed automatically,<br/>at most 2 rounds"| B
    V --> R["<b>release</b><br/>living docs,<br/>one clean commit"]
    R -->|"you: acceptance"| P([pull request])
```

- You decide and the agents do the work. Each change stops for you at most three times. The
  plan review is one document: decisions waiting for you, the criteria and test scenarios,
  the stack, how it is built, edge cases, checks, tasks and waves. A separate contract and
  domain review is optional. Acceptance shows the whole diff once, with "Try it" and the
  results. Everything in between runs on its own, verify findings included.
- Each of the 15 subagents has a narrow job. `test-writer` writes the tests, and `implementer`
  makes them pass without touching tests. `reviewer` and `security-auditor` only write reports.
  Every finding quotes the line it is about and a script checks the quote, so a must-fix without
  that evidence does not block. `skeleton-builder` and `planner` write the skeleton and the
  plans, which leaves the main session's context for you.
- Work runs in parallel where it can. Tasks that share no file are built in parallel waves, and
  each agent is held to its own task's files. While you answer questions, agents draft ahead:
  the design and test plan, the skeleton, the release texts. The gate's checks run side by side:
  review with security, autotests with load.
- Hooks and gates enforce the order. A path guard lets each stage write only its own files. It
  fails closed, and only you can unlock it, with `gh_guard.py unlock` and a reason in your own
  words. Every task ends with `make` gates: lint, types, architecture, tests, coverage, mutation,
  spec validation. "Done" means the gate is green.
- The process scales with the change. Each change runs in one of five lanes, described
  below. The interview offers "Enough questions — decide the rest yourself" in every round.

### Lanes

A lane sets how much process a change gets: which steps run, where you stop and which checks
start on. In the diagram, gold hexagons are your stops and grey boxes run on their own. A
dashed hexagon is optional. A dashed box shows work in progress and approves nothing.

```mermaid
flowchart LR
    C0["<b>chore</b><br/>/gh-chore"] --> C1["one or two<br/>questions"] --> C2["existing tests,<br/>build and lint<br/>green before"] --> C3["build<br/>small tasks"] --> C4["review"] --> C5{{"acceptance"}}

    B0["<b>bug</b><br/>/gh-fix"] --> B1["diagnose:<br/>reproduce or measure"] --> B2{{"short<br/>plan review"}} --> B3["failing test first,<br/>then the fix<br/>refactor: guard tests"] --> B4["review"] --> B5["verify"] --> B6{{"acceptance"}}

    S0["<b>small</b><br/>/gh-shape"] --> S1["interview"] --> S2["design<br/>and plan"] --> S3{{"plan review"}} --> S4["build<br/>all at once"] --> S5["review"] --> S6["fast verify"] --> S7{{"acceptance"}}

    M0["<b>medium</b><br/>/gh-shape"] --> M1["interview"] --> M2["design, plan<br/>and plan check"] --> M3{{"plan review"}} --> M5["build in<br/>parallel waves"] --> M6["review"] --> M7["full verify"] --> M8{{"acceptance"}}
    M3 -.->|"if chosen"| M4{{"contract and<br/>domain review"}} -.-> M5

    L0["<b>large</b><br/>/gh-shape"] --> L1["interview"] --> L2["design, plan<br/>and plan check"] --> L3{{"plan review"}} --> L5["build in<br/>parallel waves"] --> L9["interim demo<br/>after the first wave"] --> L6["review"] --> L7["full verify,<br/>every check"] --> L8{{"acceptance"}}
    L3 -.->|"if chosen"| L4{{"contract and<br/>domain review"}} -.-> L5

    classDef lane fill:#2B2B2B,color:#fff,stroke:#2B2B2B
    classDef owner fill:#B8862B,color:#fff,stroke:#7A5A1C
    classDef optional fill:#fff,color:#7A5A1C,stroke:#B8862B,stroke-dasharray:5 4
    classDef demo fill:#fff,color:#222,stroke:#999,stroke-dasharray:5 4
    classDef step fill:#F2F2F2,color:#222,stroke:#BBB
    class C0,B0,S0,M0,L0 lane
    class C5,B2,B6,S3,S7,M3,M8,L3,L8 owner
    class M4,L4 optional
    class L9 demo
    class C1,C2,C3,C4,B1,B3,B4,B5,S1,S2,S4,S5,S6,M1,M2,M5,M6,M7,L1,L2,L5,L6,L7 step
```

| Lane | Fits | Your stops | Size | On by default | Moves to another lane when |
|---|---|---|---|---|---|
| chore | Work no user sees: a dependency update, a CI fix, a linter or its config, moved config files, docs or the README, a Docker image. Started with `/gh-chore`. | Acceptance only. | 1-3 tasks | The existing tests, build and lint pass before the change and after it. The tests stay unchanged. One review pass. There are no specs, design, plan review, failing test first or verify. | The work turns out to change behaviour. The agent stops and proposes bug or small. |
| bug | A defect, a slow query or endpoint, a small fix, or a refactor that keeps behaviour. Started with `/gh-fix`. | A short plan review and acceptance. | One fix, 1-2 tasks | A test that fails on the current code comes first. A slow thing is measured before and after. A refactor has no failing test: the tests that cover the code pass before it and stay unchanged. Full verify. No plan check, parallel waves, UI tests or load tests. | The bug shows a gap in the specs, or the refactor would change behaviour. The agent proposes medium. |
| small | A small, low-risk feature or tweak with no money or access rules. | Plan review and acceptance. | 1-3 tasks | A fast verify: every scenario has a test, and the planned tests ran and passed. Tasks are built at once. Plan check, parallel waves, mutation testing, security check, UI tests and load tests start off. | The change touches money, access or personal data. The agent proposes medium. |
| medium | New or changed behaviour in an existing system. | Plan review and acceptance. | 3-8 tasks | Plan check, parallel waves for tasks that share no file, full verify. UI tests through the browser when a web, mobile or desktop component is touched. API autotests are recommended for a backend with an API. Other checks follow the project defaults. | — |
| large | A new project or a large feature. | Plan review and acceptance. An interim demo after the first wave shows progress and approves nothing. | 8 or more tasks in several waves | Plan check, parallel waves, full verify, security check, autotests and load tests. | — |

The plan check is an agent that reads the finished plan once, right before your plan review.
It looks for criteria and test scenarios that disagree and checks that can't be tested
where the plan puts them. In small, medium and large you can add a separate contract and
domain review after the plan review. It is recommended when the change adds or changes a
public API, or business rules about money or access.

The start screen of `/gh-shape` proposes a lane and the checks for it, each with a
recommendation. You can turn any check on or off, or save your choice as your own lane
(`gh_quality.py lane define`). No lane can drop the minimum: the plan review, acceptance, a
failing test first, the gate after each task, one review and a clean branch. A chore keeps
acceptance, the green checks before the change, the gate, one review and a clean branch.

## Features

<table>
<tr>
<td width="33%" valign="top">

### Lifecycle
shape → design → build → verify → release, with a plan review before the code, acceptance at
the end and a defined way back from each stage. Each decision is made once there is a basis for it.

</td>
<td width="33%" valign="top">

### Spec-driven, on OpenSpec
Requirements with scenarios that become acceptance tests, plus living specs, ADRs and a
glossary. It stays compatible with colleagues who use plain OpenSpec.

</td>
<td width="33%" valign="top">

### Enforced TDD
Separate agents write the tests and the code. Every new test must fail first and is then sealed.
Hooks refuse skipped tests, lint suppressions and `--no-verify`, and a gate catches weakened
tests in the diff.

</td>
</tr>
<tr>
<td valign="top">

### Machine gates
After every task, `make` runs lint, types, architecture contracts, coverage per layer and
mutation testing of the domain, all at the same time.

</td>
<td valign="top">

### Traceability
Every scenario has an ID. Gates check that it has a test-plan row, a task and a test, and that
no test cites an unknown scenario.

</td>
<td valign="top">

### Security kits
Trail of Bits (Semgrep, insecure defaults, sharp edges), the OWASP playbook and kits for web,
mobile, IaC, LLM apps and smart contracts. Each finding is checked by the fp-check method.

</td>
</tr>
<tr>
<td valign="top">

### Autotests and load tests
Black-box E2E tests and load tests are approved stages, and independent agents check them again
in verify. UI, games and contracts get performance budgets in place of load tests.

</td>
<td valign="top">

### A clean PR
One branch per change, named the team's way (`feature/<change>` by default). Before your final
review it is squashed into one Conventional Commit with a short description from a template,
or from your team's. No workflow files, no reports, no secrets, no "Generated with" lines.

</td>
<td valign="top">

### A model per step
The presets `balanced`, `max` and `economy` set the model, effort and context window of each
agent. Your main session keeps the model you pick, and `/gh-shape` asks for its context window
at the start of every change. A task that fails twice escalates to a stronger model.

</td>
</tr>
<tr>
<td valign="top">

### Not only backend
Seven profiles (backend, worker, web, mobile, desktop, game, smart contract) and rule packs with
required tests, including fintech and crypto.

</td>
<td valign="top">

### Existing code
Adopt mode calls your own build commands and measures quality on the code you change. The
workflow stays on your machine, invisible to your team.

</td>
<td valign="top">

### Built for the owner
Short cards, questions as interactive pickers with a recommendation, separate languages
for chat, documents and commits, and optional [Plannotator](https://github.com/backnotprop/plannotator) reviews.

</td>
</tr>
<tr>
<td valign="top">

### Acceptance in plain words
You review the acceptance criteria with their checks in plain language and mark the ones
that must have tests. Gates map every check to a scenario, a test-plan row and a test.

</td>
<td valign="top">

### Parallel by default
Tasks are grouped into waves that share no file. The test-writers run at once, then the
implementers. The path guard keeps each agent to its own task, even through the shell.

</td>
</tr>
<tr>
<td colspan="3" valign="top">

### Borrowed work, with credit
- [Karpathy guidelines](https://github.com/forrestchang/andrej-karpathy-skills): think before coding, simplicity first, surgical changes and goal-driven execution are the first four rules every agent follows.
- [Matt Pocock's skills](https://github.com/mattpocock/skills): `grilling` and `grill-with-docs` for the requirements interview, `tdd` for what makes a good test, `domain-modeling` for the glossary and ADRs, `codebase-design` for deep modules, `diagnosing-bugs` for bug hunts, `code-review` for the reviewer, `to-tickets` for cutting the plan into tracer-bullet tasks, `wait-what` for the style of `/gh-explain`.
- [superpowers](https://github.com/obra/superpowers): red flags against excuses for skipping TDD, evidence before "done", how to receive a review, a check of the plan before code, clear report statuses.
- [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills): dependency upgrades read against their changelog, defects of the base listed apart from the change's findings, the required out-of-scope list, idempotency keys, the schema-migrations pack, perf measured over several runs, gate canaries.
- [OpenSpec](https://github.com/Fission-AI/OpenSpec) for specs, [Trail of Bits](https://github.com/trailofbits/skills) and [OWASP](https://github.com/OWASP/secure-agent-playbook) for security.

</td>
</tr>
</table>

Also included: contract-first APIs (`api/openapi.yaml`), clean architecture and the Karpathy
principles as rules, feature flag and observability packs, and a perf lane that measures before
it fixes (`EXPLAIN ANALYZE`, N+1). `/gh-explain` answers questions about your code in plain
language. `/gh-tour` gives a guided tour of a project or a component: a layer map, a reading
order and the main flows with `file:line`. Update and removal take one command each.

## How it compares

golden-harness does not compete with the projects below. It takes the parts that work from
each of them, puts them in one workflow, and adds the hooks and gates that check them in code.

### What one install gives you

| From | What golden-harness takes | How |
|---|---|---|
| [OpenSpec](https://github.com/Fission-AI/OpenSpec) | the spec format and CLI: delta specs, strict validation, specs that stay current after each change | required tool, pinned version |
| [Matt Pocock's skills](https://github.com/mattpocock/skills) | the interview that continues until every question is answered, TDD at agreed seams, glossary and ADRs, vertical task slices, plain explanations | vendored at a pinned commit |
| [Karpathy guidelines](https://github.com/forrestchang/andrej-karpathy-skills) | think before coding, simplicity first, surgical changes, goal-driven work: rules 1–4 that every agent reads | vendored at a pinned commit |
| TDD | test first as a gate: a separate agent writes the tests, the tests are sealed after RED, the code agent cannot edit them, and the gate checks that every planned test ran | built in |
| [Trail of Bits](https://github.com/trailofbits/skills) | security audit (insecure defaults, sharp edges, static analysis), the fp-check method that re-checks each finding, the smart-contract kit | vendored at pinned commits |
| [OWASP Secure Agent Playbook](https://github.com/OWASP/secure-agent-playbook) | security kits for the OWASP Top 10 for web and APIs, the LLM Top 10, ASVS, MASVS and AISVS | vendored at a pinned commit |
| [superpowers](https://github.com/obra/superpowers) | TDD red flags, evidence before "done", handling review feedback, the rulings journal | adapted, with attribution |
| [Addy Osmani's agent-skills](https://github.com/addyosmani/agent-skills) | gate canaries, a required out-of-scope list, dependency upgrade checks, idempotency and migration rules | ideas, in our own words |
| [BMAD Method](https://github.com/bmad-code-org/BMAD-METHOD) | a lint for vague words and contradictory scenarios at the end of shape; existing code read before the agent knows the goal | ideas, our own code |

Every vendored file is pinned and hashed; [What we borrowed](guide/borrowed.md) lists each one,
where it is used and its licence.

### Side by side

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
warns, or (evals) a set with no published results · — not offered.

Spec Kit is rated on its core. Its community catalog has third-party extensions for gates, TDD,
traceability and security. BMAD is rated on Core and Method, and its optional Test Architect
module adds test traceability and release gates. Checked on 2026-12-14 against each project's
repository and docs:
[Spec Kit](https://github.com/github/spec-kit),
[OpenSpec](https://github.com/Fission-AI/OpenSpec),
[BMAD Method](https://github.com/bmad-code-org/BMAD-METHOD),
[Kiro](https://kiro.dev/docs/specs/),
[superpowers](https://github.com/obra/superpowers),
[gstack](https://github.com/garrytan/gstack),
[Claude Code Harness](https://github.com/Chachamaru127/claude-code-harness),
[Compound Engineering](https://github.com/EveryInc/compound-engineering-plugin),
[agent-skills](https://github.com/addyosmani/agent-skills). Corrections are welcome.


## What's new in 3.4.0

- At most three stops for you per change: the plan review, an optional contract and domain
  review, and acceptance. The interview writes the documents as it goes, and design and
  planning run on their own. You get one plan review document: what and why, acceptance
  criteria and test scenarios in plain words, stack, architecture diagrams, edge cases and how
  each is handled, and the tasks with who builds what. Fix rounds after verify run on their
  own too. You are asked only when a fix would change what you approved.
- Lanes have names: `chore`, `bug`, `small`, `medium`, `large`. The start screen of
  `/gh-shape` proposes a lane and the checks (security, UI tests, API tests, load, mutation,
  parallel build, contract review), each with a recommendation you can switch. Every round of
  questions has "Enough questions", and nothing caps how many you answer. See
  [Lanes](#lanes).
- New `chore` lane for dependency bumps, CI, configs and docs: one or two questions, the
  existing tests are sealed and must stay green, and acceptance is the only stop. The `bug`
  lane gains a refactor kind that needs no failing test.
- Parallel build in `medium` and `large`: each task of a wave works in its own git worktree,
  and a merger agent resolves conflicts. Work that every task needs goes first as a foundation
  task.
- Tests are proven to have run. Every test plan row names its test (`<path>::<test name>`),
  `gate-trace` checks that the test exists, and verify reads the JUnit reports to check it ran
  and passed, in every lane.
- Agents start with about 8k tokens of rules instead of about 26k. The long parts of the
  workflow, the rule packs, profile sections and security kits are read when needed.
  Third-party plugins are on only while security checks run.
- Acceptance is bound to the commit you approved, the cards list new lint suppressions, and
  `spec_lint` flags vague words in specs before you read them.

### Upgrading to 3.4.0

Run `golden-harness update`. Then:
- Add the `Test` column (`<path>::<test name>`) to the test plan of any change in progress.
  Older plans fail `gate-trace` without it.
- Run a full `make -f .claude/gh/gh.mk gate-canary`: it now has JUnit and merge canaries.
- Changes in progress keep working. Old lane letters map to the new names, and the update
  rewrites the rule pack lines in `PROJECT.md`.
- When a change turns security on, type `/reload-plugins` when asked, so the security plugins
  load.
- Locally edited profiles are saved to a backup. The update card names the new section file
  for each edit.

Coming from 3.3.0 or 3.3.1, also follow the [3.3.2 upgrade steps](https://github.com/mikaevnikita/golden-harness/releases/tag/v3.3.2). Earlier versions: [release notes](https://github.com/mikaevnikita/golden-harness/releases).

## FAQ

<details>
<summary><b>Will my team see it?</b></summary>

No. The workflow stays on your machine. Its files are listed in `.git/info/exclude` and its
hooks go to `settings.local.json`. Colleagues get only code, tests, living specs, ADRs and
clean PRs. On another computer you install it again.
</details>

<details>
<summary><b>We already have a Makefile, CI and conventions. Will it change them?</b></summary>

No. Adopt mode reads the stack from the repository and calls your own commands (`make test`,
`npm run lint`, …). Your `CLAUDE.md`, build files and CI stay as they are. Before the first
change your current tests must pass. After that, quality is measured on the code a change
writes or touches, not on the old code. If your repository has a PR template, it is used.
</details>

<details>
<summary><b>Which languages does it support?</b></summary>

Any. The workflow's own scripts are Python, but the gates only call your build, test and lint
commands, and the writable paths are globs you set once. The guards know the skip markers and
lint suppressions of Python, JavaScript/TypeScript, Go, Java/Kotlin, Ruby, C#/.NET, PHP, Rust,
Swift, Dart and Solidity tests. They also know the ignore comments of common security scanners
(Semgrep, CodeQL, gitleaks, TruffleHog, detect-secrets) and mutation tools. The profiles
suggest test, mutation and architecture tools for each ecosystem.
</details>

<details>
<summary><b>Isn't this too heavy for a small fix?</b></summary>

Every change gets a lane by size. A bug or a slow query goes through `/gh-fix`: a short plan,
a test that fails on the current code, the fix, review. A small feature takes the small lane,
1-3 tasks. A dependency bump or a CI fix takes `/gh-chore`: no plan, the existing checks
green before and after, and one stop at acceptance. The full cycle is for new behaviour.
</details>

<details>
<summary><b>Does Claude decide things for me?</b></summary>

No. You start every `/gh-*` command, and the plan review and acceptance need your explicit
approval. Small calls the agent makes on its own are listed under "Decided for you" in the plan
review and on the acceptance card, so you can overturn them.
New libraries and tools need your "yes" first.
</details>

<details>
<summary><b>How much does it cost in tokens?</b></summary>

More than chatting with one agent, since review, security and verification are separate agents.
Parallel waves save time, not tokens, because each agent reads its own context. The `economy`
preset puts Sonnet and Haiku on most steps and keeps context windows small (main session 200k,
agents 100k). `max` uses the strongest models. Security, autotests and load tests are switched
on per change, in the setup at the start or at the plan review.
</details>

<details>
<summary><b>Do I need OpenSpec?</b></summary>

Yes, OpenSpec ≥ 2.3. The first `/gh-shape` finds it or offers to install a pinned version. If
your team already uses OpenSpec, nothing of theirs changes: our rules live in our own schema
`tdd-clean`, and `openspec/config.yaml` is never edited.
</details>

<details>
<summary><b>Does it work with Cursor, Codex or other agents?</b></summary>

No. golden-harness relies on Claude Code's hooks, subagents, skills and output styles.
</details>

<details>
<summary><b>How do I remove it?</b></summary>

Run `/gh-remove` in the repository, then `golden-harness uninstall` on the machine. Your code,
`openspec/` and `CLAUDE.md` stay.
</details>

## Docs

- [guide/](guide/README.md): how it works, stage by stage, with the agents, gates, guardrails
  and what we borrowed.
- [REFERENCE.md](REFERENCE.md): install options, what is added to a repository, every command,
  lanes, the guardrails, customising.
- [`WORKFLOW.md`](template/.claude/gh/WORKFLOW.md): the rules the agents follow and the quality
  bar; stages, transitions and gates in [`workflow/`](template/.claude/gh/workflow/).
- [Profiles](template/.claude/gh/profiles/), [rule packs](template/.claude/gh/rules/) and
  [security kits](template/.claude/gh/security-kits.md).

## Contributing

Issues and PRs are welcome, see [CONTRIBUTING.md](CONTRIBUTING.md). Before a PR, run
`make -f .claude/gh/gh.mk gh-selftest` in `template/`.

## Credits

golden-harness is built on the work of others, each kept under its own licence:

- [OpenSpec](https://github.com/Fission-AI/OpenSpec): the spec format and CLI.
- [mattpocock/skills](https://github.com/mattpocock/skills): the grilling interview, TDD, domain modelling, task slicing, plain explanations (vendored, MIT).
- [Karpathy guidelines](https://github.com/forrestchang/andrej-karpathy-skills): the four coding principles (vendored, MIT).
- [Trail of Bits skills](https://github.com/trailofbits/skills): security audit and the fp-check method (vendored, CC-BY-SA-4.0).
- [OWASP Secure Agent Playbook](https://github.com/OWASP/secure-agent-playbook): security kits (vendored, CC-BY-4.0, bundled data under its own licences).
- [obra/superpowers](https://github.com/obra/superpowers) and [Probity](https://github.com/nizos/probity): techniques adapted with attribution ([THIRD_PARTY.md](template/.claude/THIRD_PARTY.md)).
- [Addy Osmani's agent-skills](https://github.com/addyosmani/agent-skills) and [BMAD Method](https://github.com/bmad-code-org/BMAD-METHOD): rule and method ideas, written in our own words and code (MIT).
- [Understand Anything](https://github.com/KnowifyLab/Understand-Anything): the method of the `/gh-tour` project tour, adapted, not vendored (MIT).

## License

golden-harness's own code and documents: see [LICENSE](LICENSE). Each folder in
`template/.claude/gh/vendor/` keeps its upstream licence and a `NOTICE.md`. Keep both when you
redistribute.
