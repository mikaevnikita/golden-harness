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
  <a href="REFERENCE.md">Docs</a>
</p>

---

## Why

The good parts already exist, but each repository brings only one of them:

- **[OpenSpec](https://github.com/Fission-AI/OpenSpec)** and **[Spec Kit](https://github.com/github/spec-kit)** give you a format for specs, but nothing checks that the code follows them.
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

From there, `/gh-status` always tells you what comes next. To take it out: `/gh-remove` in the
repository, `golden-harness uninstall` on the machine.

## How it works

```mermaid
flowchart LR
    T([idea or ticket]) --> S["<b>shape</b><br/>interview, edge cases,<br/>acceptance criteria and checks"]
    S -->|"you approve"| D["<b>design</b><br/>stack, architecture,<br/>contract, test plan,<br/>work plan"]
    D -->|"you approve"| B["<b>build</b><br/>TDD per task · review<br/>security · autotests · load"]
    B --> V["<b>verify</b><br/>acceptance · autotests<br/>performance"]
    V -->|"findings: you approve a fix plan"| B
    V --> R["<b>release</b><br/>living docs,<br/>one clean commit"]
    R -->|"you review the code"| P([pull request])
```

- **You decide, the agents do the work.** Three approvals per change: the acceptance criteria
  and their checks, then the design and the work plan on one card, then the whole diff, once. Everything in between runs on its own.
- **Agents with narrow jobs.** 12 subagents: `test-writer` writes the tests, `implementer` makes
  them pass and never touches tests, `reviewer` and `security-auditor` only write reports.
- **Nothing waits that does not have to.** While you read a gate, agents draft the next stage
  (design and test plan, the skeleton, the release texts); review and security run side by side.
- **Hooks and gates enforce the order.** A path guard lets each stage write only its own files.
  Every task ends with `make` gates: lint, types, architecture, tests, coverage, mutation, spec
  validation. "Done" means the gate is green.
- **Size-aware.** A small fix does not get the full ceremony: `/gh-fix` takes a bug or a slow
  query through a short lane with its own small plan, and lane Q builds a small feature in
  about an hour; your own lanes go in `defaults.ini`.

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
Separate test and code agents; every new test must fail first; hooks refuse skipped tests,
lint suppressions and `--no-verify`.

</td>
</tr>
<tr>
<td valign="top">

### 🚦 Machine gates
Lint, types, architecture contracts, coverage per layer and mutation testing of the domain,
run by `make` after every task.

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
agent uses. A task that fails twice escalates to a stronger model.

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
<td colspan="3" valign="top">

### 🏆 Borrowed from the best, with credit
- **[Karpathy guidelines](https://github.com/forrestchang/andrej-karpathy-skills):** think before coding, simplicity first, surgical changes, goal-driven execution are the first four rules every agent follows.
- **[Matt Pocock's skills](https://github.com/mattpocock/skills):** `grilling` and `grill-with-docs` for the requirements interview, `tdd` for what makes a good test, `domain-modeling` for the glossary and ADRs, `codebase-design` for deep modules, `diagnosing-bugs` for bug hunts, `code-review` for the reviewer.
- **[superpowers](https://github.com/obra/superpowers):** red flags against excuses for skipping TDD, evidence before "done", how to receive a review, a check of the plan before code, clear report statuses.
- **[OpenSpec](https://github.com/Fission-AI/OpenSpec)** for specs, **[Trail of Bits](https://github.com/trailofbits/skills)** and **[OWASP](https://github.com/OWASP/secure-agent-playbook)** for security.

</td>
</tr>
</table>

Also included: contract-first APIs (`api/openapi.yaml`), clean architecture and the Karpathy
principles as rules, feature flag and observability packs, a perf lane that measures before it
fixes (`EXPLAIN ANALYZE`, N+1), `/gh-explain` for plain-language answers about your code, and
one-command update and removal.

## How it compares

|  | golden-harness | OpenSpec | Spec Kit | BMAD Method | superpowers | Matt Pocock skills | Karpathy guidelines |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| Specs with acceptance scenarios | ✅ | ✅ | ✅ | ✅ | ◐ | ◐ | — |
| Whole path from idea to PR | ✅ | ◐ | ◐ | ◐ | ✅ | — | — |
| Order enforced by hooks and gates, not prompts | ✅ | ◐ | — | — | — | — | — |
| TDD with separate test and code agents | ✅ | — | — | — | ◐ | ◐ | — |
| Coverage and mutation thresholds | ✅ | — | — | — | — | — | — |
| Scenario → test traceability check | ✅ | — | — | — | — | — | — |
| Security audit with verified findings | ✅ | — | — | — | — | — | — |
| Autotests and load tests as stages | ✅ | — | — | ◐ | — | — | — |
| Clean PR without workflow files | ✅ | — | — | — | — | — | — |
| Model chosen per step | ✅ | — | — | — | ◐ | — | — |
| Profiles beyond backend, domain rule packs | ✅ | — | — | — | — | — | — |
| Coding agents other than Claude Code | — | ✅ | ✅ | ✅ | ✅ | ◐ | ◐ |

✅ built in · ◐ partly, or by prompt only · — not offered. Based on each project's public docs,
December 2026; corrections are welcome.

golden-harness does not replace these projects; it stands on them. OpenSpec is the document
format; Matt Pocock's skills, the Karpathy guidelines, Trail of Bits and OWASP are vendored at
pinned commits; several techniques come from superpowers (see [Credits](#credits)).

## What's new in 2.0 (upgrading from 1.x)

- **One way to install.** The workflow always stays on your machine: its files are listed in
  `.git/info/exclude`, its hooks go to `settings.local.json`, and `.gitignore` is not touched.
  The "for the whole team" mode and the workflow's own CI file are gone.
- **Upgrading a team install.** Run `golden-harness update`, then `/gh-setup update` in the
  repository. It moves the install to the local one; if workflow files are already in git, it
  prints a `git rm -r --cached …` command. Nothing leaves git unless you agree; that runs as a
  commit of its own.
- **One branch per change**, from `/gh-shape` to the PR, named the team's way
  (`feature/<change>` by default). No separate working branch or clean copy.
- **Squash before the final approval.** `/gh-release` squashes the branch into one commit, and
  you review that commit at G4. Push and PR come after.
- **No workflow traces in the product.** No `GH_*` variables in your `Makefile`, no `RT:` IDs
  in tests (the test plan maps them), ADRs written for colleagues; `gate-traces` checks it.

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
Swift, Dart and Solidity tests, and the profiles suggest test, mutation and architecture tools
for each ecosystem.
</details>

<details>
<summary><b>Isn't this too heavy for a small fix?</b></summary>

Every change gets a lane by size. A bug or a slow query goes through `/gh-fix`: a short plan,
a test that fails on the current code, the fix, review. The full cycle is for new behaviour.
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
- [mattpocock/skills](https://github.com/mattpocock/skills): the grilling interview, TDD, domain modelling (vendored, MIT).
- [Karpathy guidelines](https://github.com/forrestchang/andrej-karpathy-skills): the four coding principles (vendored, MIT).
- [Trail of Bits skills](https://github.com/trailofbits/skills): security audit and the fp-check method (vendored, CC-BY-SA-4.0).
- [OWASP Secure Agent Playbook](https://github.com/OWASP/secure-agent-playbook): security kits (vendored, CC-BY-4.0; bundled data under its own licences).
- [obra/superpowers](https://github.com/obra/superpowers) and [Probity](https://github.com/nizos/probity): techniques adapted with attribution ([THIRD_PARTY.md](template/.claude/THIRD_PARTY.md)).

## License

golden-harness's own code and documents: see [LICENSE](LICENSE). Each folder in
`template/.claude/gh/vendor/` keeps its upstream licence and a `NOTICE.md`; keep both when you
redistribute.
