# Profile backend: Release

Container image built from the pinned base. Migrations run before the new version takes
traffic and are backward compatible with the previous version (expand → migrate → contract
in separate deploys; the steps: `.claude/gh/rules/backend/schema-migrations.md`). Rollout through the flag (`design.md` → `## Rollout and feature flags`).
