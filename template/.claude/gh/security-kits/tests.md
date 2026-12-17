# Security kits: security tests

Part of `.claude/gh/security-kits.md` (the catalogue), read by `/gh-design` part 2 and `planner`. Paths are relative to
`.claude/gh/vendor/`.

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
