# Security kits

A kit is a vetted third-party security method that the security step applies on top of the
baseline. `/gh-shape` proposes kits whose *Propose when* matches the task (one
`AskUserQuestion`, multi-select); the owner approves each (WORKFLOW.md rule 5) and it is listed in
`.claude/gh/PROJECT.md` → *Security kits*. `make -f .claude/gh/gh.mk gate-security` requires a line
`- <id> — Ran: <result>` or `- <id> — Skipped: <reason>` in the report's scope and coverage for
`baseline` and every listed kit.

This file is the catalogue: what each kit is and when to propose it. Each step reads only its
own part, in `.claude/gh/security-kits/`:

| Part | Read by | Holds |
|---|---|---|
| `run.md` | `/gh-build` section 3 (the security step) | the rules for every kit and each kit's *Run in the security step* |
| `auditor.md` | `security-auditor` | each kit's *Auditor reads* |
| `threats.md` | `/gh-design` part 1 (threats) | the checklists *At design time* |
| `tests.md` | `/gh-design` part 2, `planner` | the opt-in security tests for LLM features |
| `release.md` | `/gh-release` | the `smart-contracts` audit package |

Paths in the kits are relative to `.claude/gh/vendor/`. Every kit is vendored at a pinned commit, read in full before
it was added (see the `NOTICE.md` of its folder), and **never enabled as a plugin**: the
workflow reads its skill and play files as a method, so their frontmatter (tool grants,
auto-trigger descriptions), agents and hooks have no effect.

## `baseline`

Always on; not listed in `.claude/gh/PROJECT.md`.
- **Source:** Trail of Bits `insecure-defaults`, `sharp-edges`, `static-analysis` (plugins enabled
  only while security is on) and the `fp-check` method (`trailofbits/plugins/fp-check/`, plugin off — its global
  Stop hooks loop).

## `web-api`

- **Source:** OWASP Secure Agent Playbook, `owasp/plugins/code-security-skills/`.
- **Propose when:** a component has profile `backend` with an HTTP API, or `web`; or the
  `backend/http-api` pack is enabled; or requirements expose anything to browsers or API clients.
- **Alternative, not vendored:** `agamm/claude-code-owasp` (OWASP Top 10 2025, ASVS 5.0);
  vet and vendor it the same way before use.

## `mobile`

- **Source:** OWASP Secure Agent Playbook, `owasp/plugins/code-security-skills/`.
- **Propose when:** a component has profile `mobile`.

## `iac`

- **Source:** OWASP Secure Agent Playbook, `owasp/plugins/code-security-skills/`.
- **Propose when:** the change adds or edits Terraform, Kubernetes manifests, Helm charts,
  CloudFormation or similar infrastructure code.

## `llm`

- **Source:** OWASP Secure Agent Playbook, `owasp/plugins/ai-security-skills/`.
- **Propose when:** requirements include an LLM feature (chat, generation, summarising,
  classification by a model), RAG, an AI agent with tools, or an MCP server or client; or an
  `llm-app/` rule pack is enabled.
- **At design time:** `multi-agentic-threat-model` for two or more agents (`.claude/gh/security-kits/threats.md`).

## `smart-contracts`

- **Source:** Trail of Bits `trailofbits/plugins/entry-point-analyzer/` and
  `trailofbits/plugins/building-secure-contracts/`.
- **Propose when:** a component has profile `smart-contract`, or a `domain/crypto` pack is
  enabled and the change touches on-chain code.

## Candidates not vendored

- `agamm/claude-code-owasp` — alternative for `web-api` (see above).
- `rico2035/security-skills` — compliance (SOC 2, ISO 27001, PCI DSS checklists); community,
  vet carefully before proposing.

Adding a kit: clone at a pinned commit, read every file (hooks, scripts, install and network
lines, hidden text), vendor it unchanged under `.claude/gh/vendor/<source>/` with a `NOTICE.md`, add a
section here (*Source*, *Propose when*) and its steps to the parts above, and get the owner's
approval for the source (WORKFLOW.md rule 5).
