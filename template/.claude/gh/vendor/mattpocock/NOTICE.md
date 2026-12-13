# Vendored: mattpocock/skills

- Upstream: https://github.com/mattpocock/skills
- Pinned commit: `3744ea927a04433bce380acf70dcb4e7aa18c217` (2026-12-07)
- License: MIT (see `LICENSE`, copied unchanged)

Skill files are copied **unchanged** from the upstream paths below. Only the packaging
(`.claude-plugin/marketplace.json`, `plugins/mattpocock/.claude-plugin/plugin.json`) and this
notice are ours. Update by re-vendoring from a new pinned commit, never by editing in place.

| Here | Upstream | Use in the workflow |
|---|---|---|
| `plugins/mattpocock/skills/grilling/` | `skills/productivity/grilling/` | interview primitive (`/wf-shape`) |
| `plugins/mattpocock/skills/grill-with-docs/` | `skills/engineering/grill-with-docs/` | main shape interview; `/wf-shape` loads `grilling` + `domain-modeling` directly |
| `plugins/mattpocock/skills/grill-me/` | `skills/productivity/grill-me/` | interview for decisions outside code |
| `plugins/mattpocock/skills/domain-modeling/` | `skills/engineering/domain-modeling/` | `GLOSSARY.md`, ADR format |
| `plugins/mattpocock/skills/diagnosing-bugs/` | `skills/engineering/diagnosing-bugs/` | lane S, triage of verify failures |
| `plugins/mattpocock/skills/tdd/` | `skills/engineering/tdd/` | reference for `test-writer`, `implementer` |
| `plugins/mattpocock/skills/codebase-design/` | `skills/engineering/codebase-design/` | reference for `/wf-design` |
| `reference/code-review/` | `skills/engineering/code-review/` | not enabled; adapted into the `reviewer` agent (needs an issue tracker upstream) |
| `reference/to-tickets/` | `skills/engineering/to-tickets/` | not enabled; its rules are in `openspec` `rules.tasks` |

Upstream `agents/openai.yaml` files (for other agents) are not vendored.
