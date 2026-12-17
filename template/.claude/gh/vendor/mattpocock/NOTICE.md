# Vendored: mattpocock/skills

- Upstream: https://github.com/mattpocock/skills
- Pinned commit: `0cf239c83ccd814b53e8d526dd7bef0e9a49aca3` (2026-12-16)
- License: MIT (see `LICENSE`, copied unchanged)

Skill files are copied **unchanged** from the upstream paths below. Only the packaging
(`.claude-plugin/marketplace.json`, `plugins/mattpocock/.claude-plugin/plugin.json`) and this
notice are ours. Update by re-vendoring from a new pinned commit, never by editing in place.

| Here | Upstream | Use in the workflow |
|---|---|---|
| `plugins/mattpocock/skills/grilling/` | `skills/productivity/grilling/` | interview primitive (`/gh-shape`) |
| `plugins/mattpocock/skills/grill-with-docs/` | `skills/engineering/grill-with-docs/` | main shape interview; `/gh-shape` reads it, `grilling` and `domain-modeling` with the Read tool (it has `disable-model-invocation`) |
| `plugins/mattpocock/skills/domain-modeling/` | `skills/engineering/domain-modeling/` | `GLOSSARY.md`, ADR format |
| `plugins/mattpocock/skills/diagnosing-bugs/` | `skills/engineering/diagnosing-bugs/` | bug lane, triage of verify failures |
| `plugins/mattpocock/skills/tdd/` | `skills/engineering/tdd/` | reference for `test-writer` |
| `plugins/mattpocock/skills/codebase-design/` | `skills/engineering/codebase-design/` | reference for `/gh-design` |
| `reference/code-review/` | `skills/engineering/code-review/` | not enabled; adapted into the `reviewer` agent (needs an issue tracker upstream) |
| `reference/to-tickets/` | `skills/engineering/to-tickets/` | not enabled; its slicing rules and its two questions cut `tasks.md` (`/gh-design` part 2, `planner` agent, schema `tdd-clean`); its tracker publishing is not used |
| `reference/wait-what/` | `skills/productivity/wait-what/` | not enabled; the style and the re-pitch of `/gh-explain` |

Upstream `agents/openai.yaml` files (for other agents) are not vendored.
Left out: `skills/productivity/grill-me/` (the workflow does not use it; `SOURCES.json` excludes all its files).
