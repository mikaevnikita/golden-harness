# Other commands: `/gh-explain`, `/gh-status`, `/gh-remove`

These run at any stage and have no owner gate.
Sources: `template/.claude/skills/gh-explain/SKILL.md`, `template/.claude/skills/gh-status/SKILL.md`,
`template/.claude/skills/gh-remove/SKILL.md`.

## `/gh-explain [question]`

```mermaid
flowchart LR
  Q{question given?} -- no --> ASK[AskUserQuestion]
  Q -- yes --> W{broad?}
  ASK --> W
  W -- yes --> EX[Explore agents in parallel, model: gh_models.py get explore-model]
  W -- no --> RD[read the sources in order]
  EX & RD --> ANS[answer: context, answer, steps with file:line, why, limits, see it yourself]
  ANS --> LONG{over ~30 lines?}
  LONG -- yes --> F[docs/explain/date-slug.md]
  ANS --> DEEP[AskUserQuestion: go deeper? re-pitch if it did not land]
```

- **Input:** a question, or one asked through `AskUserQuestion`.
- **Reads, in order:** specs, glossary, design / architecture / ADRs / security model, code and
  tests, `git log`.
- **Steps:** a broad question goes to parallel Explore agents, each asked for the conclusion
  with `file:line`; a narrow one is read directly. The answer follows the `wait-what` method
  (`guide/borrowed.md`): context in 2–3 lines; the answer in 3–5 lines in Simplified Technical
  English, in the glossary's words; step by step with `file:line` and a Mermaid diagram when
  it helps; why; limits; how to see it yourself.
- **Writes:** only `docs/explain/`, for answers over about 30 lines
  (`docs/explain/<date>-<slug>.md`). Read-only otherwise.
- **Owner sees:** the answer, then one question: go deeper, or re-pitch when it did not land.

## `/gh-status [cancel]`

- **Shows one screen:** stage, change, lane, build mode (`session_start.py`,
  `gh_quality.py lane list`); fix round; components; models (`gh_models.py show` and
  `check`); the current branch against the change's branch; artifacts and the gates accepted;
  tasks and open `R-n`, `S-n`, `FIX-n`; rulings; the latest reports; the next command:

| Stage | Next |
|---|---|
| init | `/gh-shape` |
| idle | `/gh-shape` or `/gh-fix` |
| shape | `/gh-shape` |
| design, design:skeleton, design:plan | `/gh-design` |
| build:* | `/gh-build` |
| verify | `/gh-verify` or `/gh-fix` |
| release | `/gh-release` |

- **`cancel` (T17):** confirm, then archive the change as abandoned (`--skip-specs`) or delete
  it; reset the state to `idle`. The branch is left alone.

## `/gh-remove [--purge]`

```mermaid
flowchart LR
  L[look: install.ini, clean tree, work in progress, merged branches] --> C[card + one AskUserQuestion]
  C -- Cancel --> X[stop]
  C -- Remove --> D["git branch -d merged; rm reports if asked; gh_install.py uninstall"]
  D --> R[restart Claude Code]
```

1. **Look** (read-only): `install.ini`, a clean working tree, work in progress, merged
   branches, what stays.
2. **Card and one `AskUserQuestion`**: Remove (keep / `--purge` / Cancel), Branches, Reports,
   Changed files (`--force`).
3. **Do:** `git branch -d` on merged change branches; remove reports if asked;
   `gh_install.py uninstall --target . [--purge] [--force]`, then `git status`.
4. **After:** restart Claude Code. The machine-wide install is removed with
   `golden-harness uninstall`.

Code, `openspec/` and the root `CLAUDE.md` stay.
