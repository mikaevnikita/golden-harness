# What we borrowed

This page lists every outside method the workflow uses.
It says what we took, where it is used, whether we changed it, and its licence.
It is built only from these files:

- `template/.claude/THIRD_PARTY.md`
- `template/.claude/gh/vendor/*/NOTICE.md` and `template/.claude/gh/vendor/SOURCES.json`
- `template/.claude/gh/security-kits.md` (the catalogue) and its per-step parts in
  `template/.claude/gh/security-kits/`
- the skills in `template/.claude/skills/` and the agents in `template/.claude/agents/`

Paths in the tables are relative to `template/.claude/gh/vendor/`, unless they start with
`template/`.
"Unchanged" means the file is a byte copy of the pinned upstream commit.
`template/.claude/gh/vendor/MANIFEST.sha256` holds the hash of every vendored file.
CI checks that hash list (`tools/vendor_check.py check`).
CI also checks that each unit below is used by a workflow file or explained, and is listed on
this page (`tools/vendor_usage.py`).

How the workflow uses a vendored unit:

- **Enabled plugin**: Claude Code loads the plugin. The workflow calls its command or skill.
  An enabled plugin puts its descriptions into every session, so only the security plugins
  below are ever on, and only while a security step can run (`gh_quality.py plugins`).
- **Read as a method**: the plugin is not enabled. A skill or agent reads the file and follows
  its steps. Frontmatter, tool grants, agents and hooks in it have no effect
  (`security-kits.md`, top).
- **Adapted**: we wrote our own text from the idea. `THIRD_PARTY.md` names the source (and,
  for superpowers and Probity, a comment in some agent files: see *Adapted, not vendored*).

## Matt Pocock skills

Source: https://github.com/mattpocock/skills, commit `0cf239c83ccd814b53e8d526dd7bef0e9a49aca3`.
Licence: MIT (`mattpocock/LICENSE`).
Folder: `mattpocock/`. The skill files are unchanged. Only the packaging
(`.claude-plugin/marketplace.json`, `plugins/mattpocock/.claude-plugin/plugin.json`) and
`NOTICE.md` are ours (`mattpocock/NOTICE.md`).
The plugin is registered as `mattpocock@mattpocock-vendored` but off
(`template/.claude/settings.json`): every skill reads these files by path.

| Unit | What we take | Where it is used | As-is or adapted | Licence |
|---|---|---|---|---|
| `mattpocock/skills/grilling` | the design tree worked in rounds of its frontier (only questions whose premises are decided), a recommended answer each, facts looked up not asked, done when the frontier is empty and the owner confirms | shape interview: `skills/gh-shape` §1 reads the file with Read; `gh/owner-gate.md` §0 | adapted: the numbered ❓/➡️ round becomes `AskUserQuestion` calls of up to 4; a lane may cap the rounds, the rest goes to `acceptance.md` → `## Assumed for you` | MIT |
| `mattpocock/skills/grill-with-docs` | the interview that checks answers against the docs (joins `grilling` and `domain-modeling`) | shape interview: `skills/gh-shape` §1 reads it with Read (it has `disable-model-invocation`), `gh/workflow/stages.md` table | as-is (read, not invoked) | MIT |
| `mattpocock/skills/domain-modeling` | glossary format (`GLOSSARY-FORMAT.md`) and ADR format (`ADR-FORMAT.md`) | shape (glossary), design part 1 item 7 (ADRs): `skills/gh-shape`, `skills/gh-design`, `gh/WORKFLOW.md` intro, `gh/adr-format.md` | as-is; `gh/adr-format.md` adds our `Status`, `Covers`, `Stale when` lines | MIT |
| `mattpocock/skills/diagnosing-bugs` | reproduce, then find the root cause | bug lane diagnosis and the verify triage: `skills/gh-fix` A.2 and B.1 read it with Read | as-is (read, not invoked) | MIT |
| `mattpocock/skills/tdd` | what makes a good test; test at agreed seams | build:red: `agents/test-writer.md` reads `tests.md` (and `mocking.md` when a test needs a fake); `gh/WORKFLOW.md` §3 is the policy | as-is (read, not invoked) | MIT |
| `mattpocock/skills/codebase-design` | vocabulary for modules, interfaces, depth, seams | design part 1: `skills/gh-design` (intro) reads it with Read; `gh/WORKFLOW.md` §2 code rules | as-is, used as a reference, not a session | MIT |
| `mattpocock/reference/code-review` | the review approach | build:review: `agents/reviewer.md` reads `reference/code-review/SKILL.md` | adapted: not enabled, because upstream needs an issue tracker | MIT |
| `mattpocock/reference/to-tickets` | step 3: tracer-bullet vertical slices, blocking edges, the two questions (granularity, blocking edges) | design part 2: `skills/gh-design`, `agents/planner.md`, the `tdd-clean` schema; asked at the plan review | adapted: not enabled; its tracker publishing is not used, `tasks.md` is the list | MIT |
| `mattpocock/reference/wait-what` | context first, then Simplified Technical English; the re-pitch when an answer did not land | `/gh-explain` §3 and §4 (`skills/gh-explain`) | adapted: not enabled | MIT |

## Karpathy guidelines

Source: https://github.com/forrestchang/andrej-karpathy-skills (now shown as
`multica-ai/andrej-karpathy-skills`), commit `2c606141936f1eeef17fa3043a72095b4765b9c2`.
Licence: MIT, as declared in the upstream `README.md` and `plugin.json`. The upstream has no
LICENSE file at this commit (`karpathy/NOTICE.md`).

| Unit | What we take | Where it is used | As-is or adapted | Licence |
|---|---|---|---|---|
| `karpathy/` (`SKILL.md`, `README.md`) | four principles: think before coding, simplicity first, surgical changes, goal-driven execution | rules 1–4 of `gh/WORKFLOW.md` §1, read by every stage and agent | adapted: not enabled; the copy is kept as the source of the text (a comment in `gh/WORKFLOW.md` names it) | MIT (declared) |

## Trail of Bits

Source: https://github.com/trailofbits/skills.
Commit `149d7b21f4067765b82e67029730b42d228ef4b4`: insecure-defaults 2.0.3, sharp-edges 1.1.3,
static-analysis 1.5.1, fp-check 1.0.5.
Commit `c8b882174a4a67ef0ff56ea9eb1f02fd62e764e5`: building-secure-contracts 1.2.2,
entry-point-analyzer 2.0.0.
Licence: CC-BY-SA-4.0 (`trailofbits/LICENSE`). Copyright Trail of Bits and the authors in each
`plugin.json`.
The files are unchanged, except that the upstream `tests/` folders are left out. Only
`trailofbits/.claude-plugin/marketplace.json` is ours (`trailofbits/NOTICE.md`).

### Enabled plugins: insecure-defaults, sharp-edges, static-analysis

These run in build:review, in the security step, when `stages.security = yes`
(`skills/gh-build` §3). They are off in `template/.claude/settings.json`;
`gh_quality.py plugins` turns them on when the change, the recorded project default or a
fintech or crypto pack says `stages.security = yes` (run by the installer, after the plan
review and before the security step); the security step runs the auditor and the kits
first, then ends its turn asking the owner to type `/reload-plugins`, and runs these after it. They are the baseline kit (`security-kits.md` → `baseline`).

| Unit | What we take | Where it is used | As-is or adapted | Licence |
|---|---|---|---|---|
| `insecure-defaults/commands/audit.md` | the `/insecure-defaults:audit` command | security step item 1, scope given as paths (`skills/gh-build` §3) | as-is (plugin on only while security runs, `gh_quality.py plugins`) | CC-BY-SA-4.0 |
| `insecure-defaults/workflows/audit.js` | the audit workflow behind the command | the same call as above | as-is | CC-BY-SA-4.0 |
| `insecure-defaults/references` | the audit's own reference files | read by the plugin's audit, not by our files | as-is | CC-BY-SA-4.0 |
| `sharp-edges/skills/sharp-edges` | the sharp-edges review of dangerous APIs | security step item 3 (`skills/gh-build` §3); `gh/rules/common/security-baseline.md` *Tooling* | as-is (plugin on only while security runs, `gh_quality.py plugins`) | CC-BY-SA-4.0 |
| `sharp-edges/agents/sharp-edges-analyzer.md` | the plugin's analyzer agent | loaded with the plugin; our files name only the skill | as-is | CC-BY-SA-4.0 |
| `static-analysis/workflows/semgrep-scan.js` | `/static-analysis:semgrep-scan`, mode `important-only` | security step item 2 (`skills/gh-build` §3); `gh/rules/backend/http-api.md` *Tooling* | as-is (plugin on only while security runs, `gh_quality.py plugins`) | CC-BY-SA-4.0 |
| `static-analysis/skills/semgrep` | the Semgrep skill the scan workflow reads | used by the workflow above | as-is | CC-BY-SA-4.0 |
| `static-analysis/skills/codeql` | the CodeQL method | in place of Semgrep, only when CodeQL is in *Approved stack* (`security-kits/run.md` → `baseline`) | read as a method; its pack-install, download and data-extension steps are skipped | CC-BY-SA-4.0 |
| `static-analysis/workflows/codeql-build.js` | the plugin's CodeQL workflow | loaded with the plugin; when approved, CodeQL follows `skills/codeql/SKILL.md` instead | as-is, not called | CC-BY-SA-4.0 |
| `static-analysis/skills/sarif-parsing` | SARIF parsing | loaded with the plugin; our files do not call it | as-is, not called | CC-BY-SA-4.0 |

### fp-check (plugin off, read as a method)

The plugin is off because its global Stop and SubagentStop prompt hooks loop
(`trailofbits/NOTICE.md`). Every security candidate is verified with its method
(`skills/gh-build` §3). `make -f .claude/gh/gh.mk gate-security` checks the report has the
method's parts (`gh/scripts/security_check.py`).

| Unit | What we take | Where it is used | As-is or adapted | Licence |
|---|---|---|---|---|
| `fp-check/skills/fp-check` | `SKILL.md` and `references/` (standard and deep verification, gate reviews, false-positive patterns, bug-class verification, evidence templates) | security step, every candidate; deep route with a `domain/fintech` or `domain/crypto` pack (`skills/gh-build` §3) | read as a method | CC-BY-SA-4.0 |
| `fp-check/agents/data-flow-analyzer.md` | phase 1 brief | deep route: given to a `general-purpose` agent (`skills/gh-build` §3) | read as a brief | CC-BY-SA-4.0 |
| `fp-check/agents/exploitability-verifier.md` | phase 2 brief | deep route, the same way | read as a brief | CC-BY-SA-4.0 |
| `fp-check/agents/poc-builder.md` | phase 4 brief | deep route, the same way | read as a brief | CC-BY-SA-4.0 |
| `fp-check/hooks` | the plugin's hooks | not used: they are the reason the plugin is off | kept unchanged, no effect | CC-BY-SA-4.0 |

### Smart-contract kit: building-secure-contracts, entry-point-analyzer

Not plugins. Read as files by the `smart-contracts` kit (`security-kits.md` → `smart-contracts`),
when the owner approved the kit. Install lines, on-chain or RPC calls and repo-editing steps are
not followed (`trailofbits/NOTICE.md`).

| Unit | What we take | Where it is used | As-is or adapted | Licence |
|---|---|---|---|---|
| `entry-point-analyzer/skills/entry-point-analyzer` | the attack surface: every state-changing entry point by access class | security step, first step of the kit | read as a method | CC-BY-SA-4.0 |
| `entry-point-analyzer/commands/entry-points.md` | the plugin's command | not called: the kit reads the skill | kept unchanged, no effect | CC-BY-SA-4.0 |
| `building-secure-contracts/skills/solana-vulnerability-scanner` | chain scanner | security step, for Solana code | read as a method | CC-BY-SA-4.0 |
| `building-secure-contracts/skills/cairo-vulnerability-scanner` | chain scanner | security step, for Cairo code | read as a method | CC-BY-SA-4.0 |
| `building-secure-contracts/skills/cosmos-vulnerability-scanner` | chain scanner | security step, for Cosmos code; its subagents and output folder follow kit rule 1 | read as a method | CC-BY-SA-4.0 |
| `building-secure-contracts/skills/substrate-vulnerability-scanner` | chain scanner | security step, for Substrate code | read as a method | CC-BY-SA-4.0 |
| `building-secure-contracts/skills/ton-vulnerability-scanner` | chain scanner | security step, for TON code | read as a method | CC-BY-SA-4.0 |
| `building-secure-contracts/skills/algorand-vulnerability-scanner` | chain scanner | security step, for Algorand code | read as a method | CC-BY-SA-4.0 |
| `building-secure-contracts/skills/token-integration-analyzer` | token checks | security step, when the change integrates or issues tokens; on-chain queries skipped | read as a method | CC-BY-SA-4.0 |
| `building-secure-contracts/skills/guidelines-advisor` | EVM checks | security step, EVM code without a matching scanner | read as a method | CC-BY-SA-4.0 |
| `building-secure-contracts/skills/secure-workflow-guide` | steps 2–3: `slither-check-upgradeability`, `slither-check-erc`, printers | security step, only with Slither approved; step 4 (Echidna or Manticore setup) skipped | read as a method, in part | CC-BY-SA-4.0 |
| `building-secure-contracts/skills/code-maturity-assessor` | maturity checklist | `security-auditor` reads it (no score needed) | read as a checklist | CC-BY-SA-4.0 |
| `building-secure-contracts/skills/audit-prep-assistant` | audit-prep checklist | release, before mainnet: `docs/release/<change>/audit-package.md` (`skills/gh-release` step 4) | read as a checklist; it fixes nothing and creates no branch or tag | CC-BY-SA-4.0 |

## OWASP Secure Agent Playbook

Source: https://github.com/OWASP/secure-agent-playbook, version 0.2.11, commit
`65d4efd2cd0b081d52101e9708792b944e4ddebb`. Author Chris Maenner and contributors.
Licence: project text CC-BY-4.0 (`owasp/LICENSE.md`). Bundled data under its own licences
(`owasp/THIRD_PARTY_NOTICES.md`): ASVS 5.0, MASVS, MASTG, FIASSE, AISVS and LLM Top 10 under
CC BY-SA 4.0; secure-code-prompts under MIT; CWE under MITRE's terms of use; the Arcanum Prompt
Injection Taxonomy (Jason Haddix) under CC BY 4.0.
The plugins `code-security-skills` and `ai-security-skills` are unchanged, except that three
`references` symlinks are left out (`owasp/NOTICE.md`).
Not enabled as plugins. The security kits read their skills and plays as a method
(`security-kits.md`).

### code-security-skills

| Unit | What we take | Where it is used | As-is or adapted | Licence |
|---|---|---|---|---|
| `code-security-skills/skills/secrets-scan` | secrets in the change's files | `baseline` kit, every security step | read as a method; scanner only if approved; repo-editing advice is a report line | CC-BY-4.0 |
| `code-security-skills/plays/secrets-scan.md` | the play for the skill above | `baseline` kit | read as a method | CC-BY-4.0 |
| `code-security-skills/skills/sca-audit` | known CVEs in added or bumped dependencies; dependency health | `baseline` kit | read as a method; network scanners only if approved; no upgrade commands | CC-BY-4.0 |
| `code-security-skills/plays/sca-audit.md` | the play for the skill above | `baseline` kit | read as a method | CC-BY-4.0 |
| `code-security-skills/skills/code-review-security` | static review of the diff by vulnerability class | `baseline` kit | read as a method; OpenCRE lookup and "fixed code" part skipped | CC-BY-4.0 |
| `code-security-skills/plays/code-review-security.md` | the play for the skill above | `baseline` kit | read as a method; cites ASVS 4 numbers, match by chapter title | CC-BY-4.0 |
| `code-security-skills/skills/api-security-review` | OWASP API Top 10 2023 review | `web-api` kit, HTTP APIs | read as a method; live requests, brute force, scanners skipped | CC-BY-4.0 |
| `code-security-skills/plays/api-security-review.md` | the play for the skill above | `web-api` kit | read as a method | CC-BY-4.0 |
| `code-security-skills/skills/web-security-review` | OWASP Top 10 review of web UIs | `web-api` kit, web UIs | read as a method; `ssrf-protect` install hint skipped | CC-BY-4.0 |
| `code-security-skills/plays/owasp-top10-web-review.md` | the play for the skill above | `web-api` kit | read as a method | CC-BY-4.0 |
| `code-security-skills/skills/security-guidance` | ASVS 5 index | `web-api` kit: `security-auditor` reads it | read as a checklist | CC-BY-4.0 |
| `code-security-skills/data/asvs` | ASVS 5 chapters | `web-api` kit: auditor reads the chapters the index points to; design time (FIASSE/ASVS) | read as data | CC BY-SA 4.0 |
| `code-security-skills/skills/mobile-code-review` | MASVS / MASTG source review | `mobile` kit | read as a method; dynamic tests (frida, objection, adb) are coverage gaps | CC-BY-4.0 |
| `code-security-skills/plays/mobile-code-review.md` | the play for the skill above | `mobile` kit | read as a method | CC-BY-4.0 |
| `code-security-skills/data/masvs` | MASVS areas | `mobile` kit: auditor reads the touched areas | read as data | CC BY-SA 4.0 |
| `code-security-skills/data/mastg` | MASTG tests | pointed to by the mobile skill and play; our files do not name it | kept unchanged | CC BY-SA 4.0 |
| `code-security-skills/skills/iac-security-review` | infrastructure-as-code review | `iac` kit | read as a method; scanners only if approved | CC-BY-4.0 |
| `code-security-skills/plays/iac-security-review.md` | the play for the skill above | `iac` kit | read as a method | CC-BY-4.0 |
| `code-security-skills/data/secure-code-prompts` | Terraform, Kubernetes, CloudFormation notes | `iac` kit: auditor reads the kinds present | read as data | MIT |
| `code-security-skills/skills/prd-securability-enhancement` | ASVS requirements and testable criteria per feature | design part 1 item 7, at design time | read as a checklist, never run as code generation | CC-BY-4.0 |
| `code-security-skills/plays/prd-fiasse-asvs-enhancement.md` | the play for the skill above | design time | read as a checklist | CC-BY-4.0 |
| `code-security-skills/data/fiasse` | SSEM attributes | design time checklist | read as data | CC BY-SA 4.0 |
| `code-security-skills/skills/securability-engineering-review` | the same SSEM checklist | design time | read as a checklist only, no 0–10 scores | CC-BY-4.0 |
| `code-security-skills/plays/securability-engineering-review.md` | the scored play | not followed (no scores) | kept unchanged | CC-BY-4.0 |
| `code-security-skills/skills/securability-engineering` | securable code generation | not used: it generates code (`security-kits/threats.md`) | kept unchanged | CC-BY-4.0 |
| `code-security-skills/plays/securable-generation.md` | the play for the skill above | not used | kept unchanged | CC-BY-4.0 |
| `code-security-skills/templates/finding.md` | finding layout | not named by our files; our candidates follow `gh/scripts/security_check.py` | kept unchanged | CC-BY-4.0 |
| `code-security-skills/templates/report.md` | report layout | not used: kit reports are `kit-<id>-<n>.md` | kept unchanged | CC-BY-4.0 |
| `code-security-skills/agents/code-security-reviewer.md` | plugin agent | not used: plugin not enabled | kept unchanged, no effect | CC-BY-4.0 |
| `code-security-skills/agents/api-security-reviewer.md` | plugin agent | not used | kept unchanged, no effect | CC-BY-4.0 |
| `code-security-skills/agents/dependency-auditor.md` | plugin agent | not used | kept unchanged, no effect | CC-BY-4.0 |
| `code-security-skills/agents/mobile-security-reviewer.md` | plugin agent | not used | kept unchanged, no effect | CC-BY-4.0 |
| `code-security-skills/agents/security-team-lead.md` | plugin agent | not used | kept unchanged, no effect | CC-BY-4.0 |

### ai-security-skills

| Unit | What we take | Where it is used | As-is or adapted | Licence |
|---|---|---|---|---|
| `ai-security-skills/skills/llm-risk-assess` | OWASP LLM Top 10 2025 | `llm` kit, security step | read as a method; code-review parts only (no garak, no requests, no vector-store writes) | CC-BY-4.0 |
| `ai-security-skills/plays/llm-risk-assess.md` | the play for the skill above | `llm` kit | read as a method | CC-BY-4.0 |
| `ai-security-skills/skills/agentic-ai-risk-assess` | Agentic Top 10 | `llm` kit, when the change has agents | read as a method | CC-BY-4.0 |
| `ai-security-skills/plays/agentic-ai-risk-assess.md` | its play | the kit names the skill only | kept unchanged | CC-BY-4.0 |
| `ai-security-skills/skills/agent-security-audit` | agent security audit | `llm` kit, when the change has agents | read as a method | CC-BY-4.0 |
| `ai-security-skills/plays/agent-security-audit.md` | its play | the kit names the skill only | kept unchanged | CC-BY-4.0 |
| `ai-security-skills/skills/mcp-server-review` | MCP server or client review | `llm` kit, when the change has MCP | read as a method | CC-BY-4.0 |
| `ai-security-skills/plays/mcp-server-review.md` | its play | the kit names the skill only | kept unchanged | CC-BY-4.0 |
| `ai-security-skills/skills/ai-security-verification` | OWASP AISVS categories | `llm` kit: a status table in `kit-llm-<n>.md`; auditor reads the touched categories | read as a method; training, red-team and runtime tests skipped | CC-BY-4.0 |
| `ai-security-skills/plays/ai-security-verification.md` | the play for the skill above | `llm` kit | read as a method | CC-BY-4.0 |
| `ai-security-skills/skills/multi-agentic-threat-model` | MAESTRO threat model | design time, two or more agents (`security-kits/threats.md`) | read as a checklist | CC-BY-4.0 |
| `ai-security-skills/plays/multi-agentic-threat-model.md` | the play for the skill above | design time | read as a checklist | CC-BY-4.0 |
| `ai-security-skills/skills/prompt-injection-test` | Arcanum PI Taxonomy test method | opt-in security tests: `agents/securitytest-writer.md` in build:e2e; never in the security step | read as a method | CC-BY-4.0; taxonomy CC BY 4.0 |
| `ai-security-skills/plays/prompt-injection-testing.md` | the play for the skill above | `securitytest-writer` | read as a method | CC-BY-4.0 |
| `ai-security-skills/templates/finding.md` | the fields a finding needs | `llm` kit: `security-auditor` reads it (OpenCRE lookup skipped) | read as a checklist | CC-BY-4.0 |
| `ai-security-skills/templates/report.md` | report layout | not used: kit reports are `kit-<id>-<n>.md` | kept unchanged | CC-BY-4.0 |
| `ai-security-skills/agents/ai-security-assessor.md` | plugin agent | not used: plugin not enabled | kept unchanged, no effect | CC-BY-4.0 |

### OWASP standards in our own words

Some rule packs summarise OWASP standards in our own words. Each pack names and links its
source (`THIRD_PARTY.md`). Nothing is copied.

| Pack | Summarises |
|---|---|
| `template/.claude/gh/rules/common/security-baseline.md` | ASVS 4.0.3 level 1 |
| `template/.claude/gh/rules/mobile/security.md`, `mobile/secure-storage.md` | MASVS |
| `template/.claude/gh/rules/web/web-security.md` | the Cheat Sheet Series |
| `template/.claude/gh/rules/smart-contract/contract-security.md` | the Smart Contract Top 10 |

## OpenSpec

OpenSpec is not vendored. Bootstrap installs it pinned (`@fission-ai/openspec`, 2.3 or later,
Node 22.20 or later) and asks the owner about telemetry (`template/.claude/gh/bootstrap.md`,
step 3; *Approved stack* row in `PROJECT.md`).

| What | Where it is used | As-is or adapted | Licence |
|---|---|---|---|
| the `openspec` CLI: `init`, `config set telemetry.enabled false`, `schema validate`, `new change`, `instructions`, `validate --strict`, `status`, `list`, `archive` | bootstrap runs `init`, the telemetry switch and `schema validate tdd-clean`; shape creates the change, design reads artifact instructions, gates run `validate`, release runs `archive` | used as-is | MIT, Copyright (c) 2025 Fission AI Inc (upstream `LICENSE`, npm `license`); recorded in `THIRD_PARTY.md` |
| the change, spec and archive layout (`openspec/specs/`, `openspec/changes/`) | every stage | used as-is | — |
| our schema `tdd-clean` (`template/openspec/schemas/tdd-clean/schema.yaml`, templates `proposal`, `acceptance`, `spec`, `design`, `test-plan`, `plan`, `tasks`) | the artifacts of every change | ours: written for this workflow | ours |

`openspec/config.yaml` is never changed (`gh/workflow/stages.md`, T1).

## Adapted, not vendored

These projects gave text or ideas. Nothing of them is in `vendor/`. `THIRD_PARTY.md` names
them. A source comment is at the end of `agents/test-writer.md`, `agents/implementer.md` and
`agents/plan-checker.md`, and `skills/gh-tour` names its source in its text; the other skills,
the output style and `agents/reviewer.md` have none.

| Source | What we adapted | Where | Licence |
|---|---|---|---|
| obra/superpowers v7.0.2 | TDD rationalization table and red flags; claim → evidence before completion; receiving code review; the builder check; the rulings journal; report statuses | `agents/test-writer.md`, `agents/implementer.md`, `agents/plan-checker.md`, `skills/gh-shape`, `skills/gh-build`, `output-styles/owner-brief.md` | MIT |
| Probity (TDD Guard) | "Green: minimum to pass" | `agents/implementer.md`, `agents/reviewer.md` | MIT |
| fakegreen | rule ideas only, no text or code: `assertion-weakened`, `test-env-special-case`, `error-swallowed`, `typecheck-weakened`, `ci-failure-ignored`, the high/low severity split | `gh/scripts/tamper_check.py` | MIT |
| red-green-mode | rule ideas only: compare assertion strength, seal tests at the end of RED, read failing test ids from the RED log | `gh/scripts/tamper_check.py` | MIT |
| addyosmani/agent-skills | rule ideas only, own words: a dependency upgrade read against its changelog and lock-file diff, one upgrade per task, defects of the base listed apart from the change's findings, the reviewer's *Structure* check (`code-review-and-quality`); a required out-of-scope list in shape (`interview-me`); idempotency keys from the operation, body hash, in-flight duplicates, key retention (`api-and-interface-design`); the `backend/schema-migrations` pack (`deprecation-and-migration`); at least 3 runs, a gain only beyond the noise, *Tried and dropped*, cache and pool rules (`performance-optimization`); security-baseline rules 9–11 (`security-and-hardening`) and 12; gate canaries: a gate's real command run against a known violation and a clean control (`constraint-driven-development`); commit `57d90c8` | `agents/reviewer.md`, `agents/ui-reviewer.md`, `agents/planner.md`, `agents/check-perf.md`, `gh/scripts/review_check.py`, `gh/scripts/trace_check.py`, `skills/gh-shape`, `skills/gh-fix`, `gh/skeleton.md`, `gh/adopt.md`, `gh/scripts/gate_canary.py`, the `acceptance.md` template, `gh/rules/backend/{http-api,schema-migrations,db-concurrency,queues-workers}.md`, `gh/rules/common/{external-integrations,security-baseline}.md`, `gh/rules/domain/fintech/payments.md` | MIT |
| nextlevelbuilder/ui-ux-pro-max-skill (commit `2fb3173`) | rule ideas only, own words, checked against WCAG 2.2: one icon set, vector icons, no emoji as icons, one style and stroke, icon tokens, official brand logos, 3:1 icons and borders in every theme, state parity, measured scrims, no layout shift on state. Its taste rules (palettes, styles) and the rules that conflict with our packs (smooth scroll, motion timing, 100 ms input latency, virtualising from 50 items, fixed breakpoints, touch targets) are left out | `gh/rules/web/visual-consistency.md`, `agents/ui-reviewer.md` | MIT |
| BMAD-METHOD | method idea only, own code: an advisory spec lint for vague words and contradictory scenarios at the end of shape (`spec_lint`); existing code described goal-blind before the goal is applied (deep-recon research firewall) | `gh/scripts/spec_lint.py`, `gh/spec-lint/`, `skills/gh-shape` | MIT |
| Understand Anything (KnowifyLab/Understand-Anything, commit `87c1ae9`; © Yuxiang Lin and Infinite Universe, Inc.) | method only, our own text: a tour in dependency order from the domain outward, the layer map, business flows traced step by step through the code, a level per reader, the commit recorded and only changed parts refreshed | `skills/gh-tour` (the skill names the source) | MIT |

## Left out and why

| Left out | Why | Source |
|---|---|---|
| mattpocock `skills/productivity/grill-me/` | the workflow does not use it; `SOURCES.json` excludes it | `mattpocock/NOTICE.md` |
| mattpocock `agents/openai.yaml` files | they are for other agents | `mattpocock/NOTICE.md` |
| Trail of Bits `tests/` folders of insecure-defaults, static-analysis, entry-point-analyzer | fixtures with insecure code and fake secrets would trip scanners in user projects | `trailofbits/NOTICE.md` |
| the fp-check plugin itself (as a plugin) | its global Stop/SubagentStop prompt hooks loop; the method is read as files | `trailofbits/NOTICE.md` |
| Trail of Bits install lines, on-chain or RPC calls, repo-editing steps | kit rules 1–3: read-only, no installs, no network | `security-kits/run.md`, *Rules for every kit* |
| OWASP: three `references` symlinks, repo-root `data/`, `scripts/`, CI, examples | the symlinks point outside the plugins; the rest is not needed | `owasp/NOTICE.md` |
| OWASP active-testing sections (live requests, brute force, ZAP/Burp active scans, garak, prompt-injection runs), the OpenCRE lookup, the `ssrf-protect` install hint | the security step reads code only; the one active test is the opt-in security tests | `owasp/NOTICE.md`, `security-kits.md` rule 3 |
| OWASP plugins as plugins (agents, frontmatter tool grants) | the kits read skills and plays as a method | `owasp/NOTICE.md` |
| `securability-engineering` (code generation) and its play | the workflow writes code with its own agents | `security-kits/threats.md` |
| Karpathy as a plugin | its four rules are already rules 1–4 of `WORKFLOW.md` | `karpathy/NOTICE.md` |
| Understand Anything as a plugin: its knowledge graph and `.ua/` index, the dashboard, hooks, the LLM pipeline on every commit | hooks that start a costly rebuild without asking (SessionStart, after each commit); hundreds of thousands of tokens per build; `.ua/` written into the repository and meant to be committed; Node, pnpm and a viewer fetched from the network at run time. `/gh-tour` takes the method only: no index, no hook, no background process, one file in `docs/explain/` | `skills/gh-tour` |
| `agamm/claude-code-owasp` | candidate for `web-api`; not vetted and vendored yet | `security-kits.md`, *Candidates not vendored* |
| `rico2035/security-skills` | compliance checklists; community, vet carefully first | `security-kits.md`, *Candidates not vendored* |

## Updating a vendored source

Re-vendor from upstream; never edit in place.
`python3 tools/vendor_update.py <vendor> <upstream> <commit>` copies the paths `SOURCES.json`
names, updates the commit in `NOTICE.md` and `THIRD_PARTY.md`, and refreshes
`MANIFEST.sha256` (`CONTRIBUTING.md`). Then read the new files in full, and update this page.
`python3 tools/vendor_usage.py` fails when a new unit is not used, not explained, or not listed
here.
