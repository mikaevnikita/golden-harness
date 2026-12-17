# Security kits: at release

Part of `.claude/gh/security-kits.md` (the catalogue), read by `/gh-release`. Paths are relative to
`.claude/gh/vendor/`.

## `smart-contracts`

Paths under `trailofbits/plugins/`.

- **At release** (`/gh-release`, before mainnet): `building-secure-contracts/skills/audit-prep-assistant/SKILL.md`
  as a checklist only, the result in `docs/release/<change>/audit-package.md` for the external
  auditors: goals of the audit, scope (file list, what is out), build and test instructions,
  the frozen commit, actors and privileges, on- and off-chain assumptions, the flowcharts and
  docs that exist, the static-analysis and coverage results already in the reports, and what
  is missing (dead code, low coverage, undocumented functions) as open points. The skill only
  informs: it fixes nothing and creates no branch or tag; a needed code change goes through
  our agents (a follow-up task, or `/gh-fix`).
