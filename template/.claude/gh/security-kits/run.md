# Security kits: the security step

Part of `.claude/gh/security-kits.md` (the catalogue), read by `/gh-build` section 3 for the baseline and every kit in
`.claude/gh/PROJECT.md` → *Security kits*. Paths are relative to
`.claude/gh/vendor/`.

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
   test the workflow has is the opt-in **security tests** (`tests.md`): planned at the plan review with the owner's
   yes, written by `securitytest-writer`, run only against the app started locally — never
   improvised in the security step.
4. **Findings are candidates.** Each kit finding becomes a candidate `C-n` in
   `security-candidates-<n>.md` with its source (`Source: kit:<id>/<skill>` in the report), verified by the fp-check
   method like every other candidate. A kit's own severity or verdict is not final.
5. **Vendor stays unchanged.** Known upstream defects are worked around here, not patched.


## `baseline`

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

## `web-api`

Paths under `owasp/plugins/code-security-skills/`.

- **Run in the security step:** for HTTP APIs `skills/api-security-review/SKILL.md` with
  `plays/api-security-review.md` (OWASP API Top 10 2023); for web UIs
  `skills/web-security-review/SKILL.md` with `plays/owasp-top10-web-review.md` (OWASP Top 10).
  Static review of the change's code only (rule 3: skip their live-request, brute-force and
  scanner sections and the `ssrf-protect` install hint).

## `mobile`

Paths under `owasp/plugins/code-security-skills/`.

- **Run in the security step:** `skills/mobile-code-review/SKILL.md` with
  `plays/mobile-code-review.md` (MASVS / MASTG, source review). Its dynamic-test follow-ups
  (frida, objection, adb) go to the report as coverage gaps, not run.

## `iac`

Paths under `owasp/plugins/code-security-skills/`.

- **Run in the security step:** `skills/iac-security-review/SKILL.md` with
  `plays/iac-security-review.md` on the infrastructure files; scanners (tfsec, checkov,
  trivy, kube-linter) only if approved (rule 2).

## `llm`

Paths under `owasp/plugins/ai-security-skills/`.

- **Run in the security step:** `skills/llm-risk-assess/SKILL.md` with `plays/llm-risk-assess.md`
  (OWASP LLM Top 10 2025) — the code-review parts only (rule 3: no garak, no requests to
  endpoints, no vector-store writes, no executing model output); plus, when the change has
  agents, `skills/agentic-ai-risk-assess/` (Agentic Top 10) and `skills/agent-security-audit/`;
  when it has an MCP server or client, `skills/mcp-server-review/`; and
  `skills/ai-security-verification/` with `plays/ai-security-verification.md` (OWASP AISVS):
  the categories the change touches, statically, as a status table (met / gap / n/a, with
  `file:line`) in `kit-llm-<n>.md`; skip its training, red-team and runtime-monitoring tests.
  `prompt-injection-test` is active testing: never in the security step (rule 3); it is the
  method of the opt-in **security tests** (`tests.md`).

## `smart-contracts`

Paths under `trailofbits/plugins/`.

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
