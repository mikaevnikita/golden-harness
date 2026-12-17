# Security kits: what the auditor reads

Part of `.claude/gh/security-kits.md` (the catalogue), read by `security-auditor` for the baseline and every kit in
`.claude/gh/PROJECT.md` → *Security kits*. Paths are relative to
`.claude/gh/vendor/`.

## `baseline`

- **Auditor reads:** the enabled rule packs, `openspec/security-model.md`.

## `web-api`

Paths under `owasp/plugins/code-security-skills/`.

- **Auditor reads:** `skills/security-guidance/SKILL.md` (ASVS 5 index) and the
  `data/asvs/V*.md` chapters it points to for the touched features. Upstream defect: some plays
  cite ASVS 4 chapter numbers — match by chapter title.

## `mobile`

Paths under `owasp/plugins/code-security-skills/`.

- **Auditor reads:** `data/masvs/MASVS-*.md` for the touched areas (storage, crypto, auth,
  network, platform, privacy).

## `iac`

Paths under `owasp/plugins/code-security-skills/`.

- **Auditor reads:** `data/secure-code-prompts/{terraform,kubernetes,cloudformation}.md` for
  the kinds present.

## `llm`

Paths under `owasp/plugins/ai-security-skills/`.

- **Auditor reads:** `templates/finding.md` for the fields a finding needs (skip its OpenCRE
  web lookup), and the AISVS categories of `ai-security-verification` the change touches.

## `smart-contracts`

Paths under `trailofbits/plugins/`.

- **Auditor reads:** `building-secure-contracts/skills/code-maturity-assessor/SKILL.md` (as a
  checklist, no score needed).
