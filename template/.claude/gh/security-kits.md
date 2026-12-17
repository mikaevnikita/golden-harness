# Security kits

A kit is a vetted third-party security method that the security step applies on top of the
baseline. `/gh-shape` proposes kits whose *Propose when* matches the task (one
`AskUserQuestion`, multi-select); the owner approves each (WORKFLOW.md rule 5) and it is listed in
`.claude/gh/PROJECT.md` → *Security kits*. The security step runs each listed kit's *Run in the security step*
steps; `security-auditor` reads its *Auditor reads* files; `make -f .claude/gh/gh.mk gate-security` requires a line
`- <id> — Ran: <result>` or `- <id> — Skipped: <reason>` in the report's scope and coverage for
`baseline` and every listed kit.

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
   network, web lookups (OpenCRE, MASWE, OSV.dev), secret verification calls. The one active
   test the workflow has is the opt-in **security tests** below: planned at the plan review with the owner's
   yes, written by `securitytest-writer`, run only against the app started locally — never
   improvised in the security step.
4. **Findings are candidates.** Each kit finding becomes a candidate `C-n` in
   `security-candidates-<n>.md` with its source (`Source: kit:<id>/<skill>` in the report), verified by the fp-check
   method like every other candidate. A kit's own severity or verdict is not final.
5. **Vendor stays unchanged.** Known upstream defects are worked around here, not patched.

## `baseline`

Always on; not listed in `.claude/gh/PROJECT.md`.
- **Source:** Trail of Bits `insecure-defaults`, `sharp-edges`, `static-analysis` (enabled
  plugins) and the `fp-check` method (`trailofbits/plugins/fp-check/`, plugin off — its global
  Stop hooks loop).
- **Run in the security step:** gh-build section 3, items 1–4, then these OWASP skills from
  `owasp/plugins/code-security-skills/` (each with its play in `plays/`), then the fp-check
  verification. Output: one section each in `docs/build/<change>/kit-baseline-<n>.md`, its
  findings as candidates.
  - `skills/secrets-scan/` with `plays/secrets-scan.md` — secrets in the change's files: the scanner only if approved
    (trufflehog with `--no-verification` and on the filesystem, gitleaks, detect-secrets;
    output under `docs/build/<change>/kit-baseline-<n>/`), else its manual patterns. Never
    print a secret value in a report (the first 4 characters and the location). Skip its
    preventive-controls advice that edits the repo (pre-commit hooks, CI, `.gitignore`), key
    rotation and history rewriting: they are recommendations in the report.
  - `skills/sca-audit/` with `plays/sca-audit.md` — known CVEs in the dependencies the change adds or bumps: the
    stack's dependency audit (*Approved stack* → *Dependency audit*, or osv-scanner if
    approved). A scanner that fetches an advisory database is network: it runs only when
    approved as such; otherwise a coverage gap, plus its manual *Dependency health* step
    (unmaintained, typosquatting, licence, pinning). Ignore its "ask the user to install"
    line (rule 2) and never run its upgrade commands.
  - `skills/code-review-security/` with `plays/code-review-security.md` — a static review of the diff by vulnerability class and
    framework (its *Diff-Specific Analysis*); skip its OpenCRE lookup and its "fixed code"
    part (the fix goes to the task `S-n`).
- **CodeQL in place of Semgrep** (only when CodeQL is in *Approved stack*): item 2 of gh-build
  section 3 follows `trailofbits/plugins/static-analysis/skills/codeql/SKILL.md` (run all, or
  important only) with the database and SARIF under `docs/build/<change>/kit-codeql-<n>/`
  (never its default `./static_analysis_codeql_N`). Skip its data-extension step that writes
  into the CodeQL packs, `codeql pack install` / download lines (network) and every install
  hint; a missing extractor or query pack is a coverage gap.
- **Auditor reads:** the enabled rule packs, `openspec/security-model.md`.

## At design time (`/gh-design`, threats)

Checklists for the threat-model delta of `design.md` (part 1, item 7) when security is likely
on; read, never run as code generation. Output: lines in `design.md` → threats and new `INV-n`
in `openspec/security-model.md`; each requirement it adds that a test can prove becomes a row
of the test plan.
- **Securability (FIASSE / SSEM):** `owasp/plugins/code-security-skills/skills/prd-securability-enhancement/`
  with `plays/prd-fiasse-asvs-enhancement.md` — for each feature of the change, the ASVS
  requirements it needs and testable acceptance criteria; the SSEM attributes
  (`data/fiasse/`, index in `README.md`) as the checklist of what the design must make
  analyzable, modifiable, testable, confidential, accountable, authentic, available, with
  integrity and resilient. `skills/securability-engineering-review/` is read only as the same
  checklist (no 0–10 scores); `skills/securability-engineering/` generates code and is not used.
- **Multi-agent systems** (`llm` kit, an LLM feature with two or more agents that call each
  other or share tools or memory): `owasp/plugins/ai-security-skills/skills/multi-agentic-threat-model/`
  with `plays/multi-agentic-threat-model.md` — the MAESTRO layers of the design, the threats
  per layer and across layers, the mitigations; each mitigation the code must keep is an `INV-n`.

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
  when it has an MCP server or client, `skills/mcp-server-review/`; and
  `skills/ai-security-verification/` with `plays/ai-security-verification.md` (OWASP AISVS):
  the categories the change touches, statically, as a status table (met / gap / n/a, with
  `file:line`) in `kit-llm-<n>.md`; skip its training, red-team and runtime-monitoring tests.
  `prompt-injection-test` is active testing: never in the security step (rule 3); it is the
  method of the opt-in **security tests** below.
- **At design time:** `multi-agentic-threat-model` for two or more agents (*At design time*).
- **Auditor reads:** `templates/finding.md` for the fields a finding needs (skip its OpenCRE
  web lookup), and the AISVS categories of `ai-security-verification` the change touches.

## `smart-contracts`

- **Source:** Trail of Bits `trailofbits/plugins/entry-point-analyzer/` and
  `trailofbits/plugins/building-secure-contracts/`.
- **Propose when:** a component has profile `smart-contract`, or a `domain/crypto` pack is
  enabled and the change touches on-chain code.
- **Run in the security step:** first `entry-point-analyzer/skills/entry-point-analyzer/SKILL.md`
  (the attack surface: every state-changing entry point by access class); then the scanner of
  the chain in `building-secure-contracts/skills/` (`solana-vulnerability-scanner`,
  `cairo-vulnerability-scanner`, `cosmos-vulnerability-scanner`,
  `substrate-vulnerability-scanner`, `ton-vulnerability-scanner`,
  `algorand-vulnerability-scanner`); `token-integration-analyzer` when the
  change integrates or issues tokens (its on-chain queries are skipped, rule 3). EVM code
  without a matching scanner: entry points plus `guidelines-advisor`'s checks, Slither if
  approved. The cosmos scanner's subagents and output folder follow rule 1.
  With Slither approved (EVM), also steps 2–3 of
  `building-secure-contracts/skills/secure-workflow-guide/SKILL.md`: `slither-check-upgradeability`
  when the change has a proxy, `slither-check-erc` when it issues a token, and the
  `inheritance-graph`, `function-summary` and `vars-and-auth` printers; their output (graphs
  under `docs/build/<change>/kit-smart-contracts-<n>/`) and findings in the kit report. Skip its
  step 4 (setting up Echidna or Manticore edits the repo) and its install lines.
- **At release** (`/gh-release`, before mainnet): `building-secure-contracts/skills/audit-prep-assistant/SKILL.md`
  as a checklist only, the result in `docs/release/<change>/audit-package.md` for the external
  auditors: goals of the audit, scope (file list, what is out), build and test instructions,
  the frozen commit, actors and privileges, on- and off-chain assumptions, the flowcharts and
  docs that exist, the static-analysis and coverage results already in the reports, and what
  is missing (dead code, low coverage, undocumented functions) as open points. The skill only
  informs: it fixes nothing and creates no branch or tag; a needed code change goes through
  our agents (a follow-up task, or `/gh-fix`).
- **Auditor reads:** `building-secure-contracts/skills/code-maturity-assessor/SKILL.md` (as a
  checklist, no score needed).

## Security tests (opt-in, LLM features)

Not a kit and not part of the security step: tests that attack the running app on purpose.
- **Offered when:** the `llm` kit is listed or an `llm-app/` pack is enabled, in a lane with a design step.
  Off by default; asked at the start and at the plan review as its own question; no lane and no project default turns it on.
- **Recorded:** `test-plan.md` → `## Security tests`, `Decision: yes|no — <the owner's
  words>` (`gate-plan` checks it, and refuses a yes with no kit or pack on).
- **Written by:** `securitytest-writer` in build:e2e (drafts after the scaffold), only in the
  `securitytests` paths of `paths.ini` (default `securitytests/`); the guard refuses the group
  in a change without the yes.
- **Method:** `owasp/plugins/ai-security-skills/skills/prompt-injection-test/` with
  `plays/prompt-injection-testing.md` (Arcanum PI Taxonomy): every input surface (chat, files,
  RAG documents, tool and MCP outputs), the intents, techniques and evasions that apply, as
  regression tests; a defence-layer coverage table in `docs/build/<change>/securitytests-<n>.md`.
- **Runs:** `make securitytests` (*Commands*) through `make -f .claude/gh/gh.mk
  gate-securitytests`, against the app started locally in Docker — never an external, shared or
  production system; smoke in build:e2e, full in verify (`securitytests.md`).
- **Existing projects:** add `securitytests =` / `    securitytests/*` to `paths.ini` and a
  `securitytests` target to `commands.mk` when a change first turns them on.

## Candidates not vendored

- `agamm/claude-code-owasp` — alternative for `web-api` (see above).
- `rico2035/security-skills` — compliance (SOC 2, ISO 27001, PCI DSS checklists); community,
  vet carefully before proposing.

Adding a kit: clone at a pinned commit, read every file (hooks, scripts, install and network
lines, hidden text), vendor it unchanged under `.claude/gh/vendor/<source>/` with a `NOTICE.md`, add a
section here with the same fields, and get the owner's approval for the source (rule 5).
