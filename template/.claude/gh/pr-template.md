# PR description template

Used by `/gh-release` step 4. **The team's own template wins:** when the repository has
`.github/pull_request_template.md` (or `.github/PULL_REQUEST_TEMPLATE.md`,
`.github/PULL_REQUEST_TEMPLATE/*.md`, `docs/pull_request_template.md`,
`pull_request_template.md`), fill that one instead and ignore this file.

Written in the commits language (`owner.commits`): translate the headings below. About 15–25
lines; a section with nothing to say is left out. Never in the PR: "Try it", gate names, stages,
requirement / task / ruling IDs, local paths, the workflow itself, `Co-Authored-By` or
"Generated with" lines.

```markdown
## Context
<ticket link, if the owner gave one in shape (proposal.md → Ticket); else leave the line out>
<1–2 lines: why — the business problem or the debt this solves>

## What changed
- <2–5 bullets a reviewer can map to the diff: behaviour, components, tables, screens>

## Decisions and trade-offs
- <only what a reviewer would ask about: the chosen approach, the rejected alternative and
  why, one line each with a link to its ADR `openspec/adr/NNNN-*.md`>
<one line of links: living specs `openspec/specs/<capability>/spec.md`, the contract if it changed>

## How to test
<1–2 lines: the command that runs the relevant tests (`make test`, `./gradlew integrationTest`)
or one request a reviewer can send (`curl …`); the full instructions stay in README>
<UI only, optional: `Screenshots: <names>` — before / after of the changed screens, or a
GIF of the flow; the owner drags them in from `docs/release/<change>/media/`>

## Checklist
- [x] <only items that are true and proven by the gates; items that do not apply are left out>
- [x] Tests written (unit, integration, E2E — the levels this change has)
- [x] Docs updated (README, living specs, the contract, config examples)
- [x] <the items of `.claude/gh/profiles/<profile>/pr-checklist.md` of each touched component>
```

Risks, the feature flag and the steps of `.claude/gh/profiles/<profile>/release.md` (a migration to run first, a store
submission, a contract deployment) go as one line each at the end of *What changed* when they
apply.
