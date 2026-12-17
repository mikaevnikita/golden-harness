# Security kits: at design time

Part of `.claude/gh/security-kits.md` (the catalogue), read by `/gh-design` part 1 (threats). Paths are
relative to `.claude/gh/vendor/`.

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
