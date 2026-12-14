# Security kits

A kit is a vetted third-party security method that the security step applies on top of the
baseline. `/gh-shape` proposes kits whose *Propose when* matches the task (one
`AskUserQuestion`, multi-select); the owner approves each (WORKFLOW.md rule 5) and it is listed in
`.claude/gh/PROJECT.md` → *Security kits*. The security step runs each listed kit's *Run in the security step*
steps; `security-auditor` reads its *Auditor reads* files; `make -f .claude/gh/gh.mk gate-security` requires every
listed kit to be named in the report's scope and coverage.

Paths are relative to `.claude/gh/vendor/`. Every kit is vendored at a pinned commit, read in full before
it was added (see the `NOTICE.md` of its folder), and **never enabled as a plugin**: the
workflow reads its skill and play files as a method, so their frontmatter (tool grants,
auto-trigger descriptions), agents and hooks have no effect.

## Rules for every kit

1. **Read-only on the project.** Never follow a kit step that edits the repository: applying
   fixes, removing code, creating branches or tags, writing `CLAUDE.md`, configs or test
   harnesses. A kit's output goes only to `docs/build/<change>/kit-<id>-<n>.md` (a scanner
   that wants its own folder, e.g. `.bughunt_cosmos/`, writes under
   `docs/build/<change>/kit-<id>-<n>/` instead).
2. **No installs.** A tool a kit names (Slither, tealer, caracal, osv-scanner, trufflehog, …)
   runs only if it is in *Approved stack*; otherwise record a coverage gap and do the manual
   part of the method. Never run an install line from a kit (`pip`, `cargo`, `uv tool`, `brew`).
3. **No network, no active testing.** The security step reads code. Skip every step that sends
   requests to a running system or a chain: live endpoint loops, brute force, credential
   stuffing, ZAP/Burp active scans, garak, prompt-injection runs, RPC or `try-runtime` against a
   network, web lookups (OpenCRE, MASWE). Active testing needs the owner's written
   authorization of a non-production target and is planned in design, never improvised here.
4. **Findings are candidates.** Each kit finding becomes a candidate `C-n` in
   `security-candidates-<n>.md` with its source (`kit:<id>/<skill>`), verified by the fp-check
   method like every other candidate. A kit's own severity or verdict is not final.
5. **Vendor stays unchanged.** Known upstream defects are worked around here, not patched.

## `baseline`

Always on; not listed in `.claude/gh/PROJECT.md`.
- **Source:** Trail of Bits `insecure-defaults`, `sharp-edges`, `static-analysis` (enabled
  plugins) and the `fp-check` method (`trailofbits/plugins/fp-check/`, plugin off — its global
  Stop hooks loop).
- **Run in the security step:** gh-build section 3, items 1–4, then the fp-check verification.
- **Auditor reads:** the enabled rule packs, `openspec/security-model.md`.

## `web-api`

- **Source:** OWASP Secure Agent Playbook, `owasp/plugins/code-security-skills/`.
- **Propose when:** a component has profile `backend` with an HTTP API, or `web`; or the
  `backend/http-api` pack is enabled; or requirements expose anything to browsers or API clients.
- **Run in the security step:** for HTTP APIs `skills/api-security-review/SKILL.md` with
  `plays/api-security-review.md` (OWASP API Top 10 2023); for web UIs
  `skills/web-security-review/SKILL.md` with `plays/owasp-top10-web-review.md` (OWASP Top 10).
  Static review of the change's code only (rule 3: skip their live-request, brute-force and
  scanner sections and the `ssrf-protect` install hint).
- **Auditor reads:** `skills/security-guidance/SKILL.md` (ASVS 5 index) and the
  `data/asvs/V*.md` chapters it points to for the touched features. Upstream defect: some plays
  cite ASVS 4 chapter numbers — match by chapter title.
- **Alternative, not vendored:** `agamm/claude-code-owasp` (OWASP Top 10 2025, ASVS 5.0);
  vet and vendor it the same way before use.

## `mobile`

- **Source:** OWASP Secure Agent Playbook, `owasp/plugins/code-security-skills/`.
- **Propose when:** a component has profile `mobile`.
- **Run in the security step:** `skills/mobile-code-review/SKILL.md` with
  `plays/mobile-code-review.md` (MASVS / MASTG, source review). Its dynamic-test follow-ups
  (frida, objection, adb) go to the report as coverage gaps, not run.
- **Auditor reads:** `data/masvs/MASVS-*.md` for the touched areas (storage, crypto, auth,
  network, platform, privacy).

## `iac`

- **Source:** OWASP Secure Agent Playbook, `owasp/plugins/code-security-skills/`.
- **Propose when:** the change adds or edits Terraform, Kubernetes manifests, Helm charts,
  CloudFormation or similar infrastructure code.
- **Run in the security step:** `skills/iac-security-review/SKILL.md` with
  `plays/iac-security-review.md` on the infrastructure files; scanners (tfsec, checkov,
  trivy, kube-linter) only if approved (rule 2).
- **Auditor reads:** `data/secure-code-prompts/{terraform,kubernetes,cloudformation}.md` for
  the kinds present.

## `llm`

- **Source:** OWASP Secure Agent Playbook, `owasp/plugins/ai-security-skills/`.
- **Propose when:** requirements include an LLM feature (chat, generation, summarising,
  classification by a model), RAG, an AI agent with tools, or an MCP server or client; or an
  `llm-app/` rule pack is enabled.
- **Run in the security step:** `skills/llm-risk-assess/SKILL.md` with `plays/llm-risk-assess.md`
  (OWASP LLM Top 10 2025) — the code-review parts only (rule 3: no garak, no requests to
  endpoints, no vector-store writes, no executing model output); plus, when the change has
  agents, `skills/agentic-ai-risk-assess/` (Agentic Top 10) and `skills/agent-security-audit/`;
  when it has an MCP server or client, `skills/mcp-server-review/`. `prompt-injection-test` is
  active testing: never in the security step (rule 3).
- **Auditor reads:** `templates/finding.md` for the fields a finding needs (skip its OpenCRE
  web lookup).

## `smart-contracts`

- **Source:** Trail of Bits `trailofbits/plugins/entry-point-analyzer/` and
  `trailofbits/plugins/building-secure-contracts/`.
- **Propose when:** a component has profile `smart-contract`, or a `domain/crypto` pack is
  enabled and the change touches on-chain code.
- **Run in the security step:** first `entry-point-analyzer/skills/entry-point-analyzer/SKILL.md`
  (the attack surface: every state-changing entry point by access class); then the scanner of
  the chain in `building-secure-contracts/skills/` (`solana-`, `cairo-`, `cosmos-`,
  `substrate-`, `ton-`, `algorand-vulnerability-scanner`); `token-integration-analyzer` when the
  change integrates or issues tokens (its on-chain queries are skipped, rule 3). EVM code
  without a matching scanner: entry points plus `guidelines-advisor`'s checks, Slither if
  approved. The cosmos scanner's subagents and output folder follow rule 1.
- **Auditor reads:** `building-secure-contracts/skills/code-maturity-assessor/SKILL.md` (as a
  checklist, no score needed). Not used: `audit-prep-assistant` and `secure-workflow-guide`
  edit the repository (rule 1); they may inform design, not the security step.

## Candidates not vendored

- `agamm/claude-code-owasp` — alternative for `web-api` (see above).
- `rico2035/security-skills` — compliance (SOC 2, ISO 27001, PCI DSS checklists); community,
  vet carefully before proposing.

Adding a kit: clone at a pinned commit, read every file (hooks, scripts, install and network
lines, hidden text), vendor it unchanged under `.claude/gh/vendor/<source>/` with a `NOTICE.md`, add a
section here with the same fields, and get the owner's approval for the source (rule 5).
