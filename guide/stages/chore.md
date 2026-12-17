# Chore: work no user sees (`/gh-chore`)

Sources: `template/.claude/skills/gh-chore/SKILL.md`, `template/.claude/gh/workflow/stages.md`,
`template/.claude/gh/lanes.ini` → `[chore]`.

A chore changes nothing a user sees: a dependency update, a CI fix, a linter or its config,
moved or renamed config files, docs or the README, a Docker image bump. It has one owner
stop, acceptance. There are no specs, no design, no plan review, no RED and no verify.

```mermaid
flowchart TD
  C[/gh-chore/] --> Q["one or two questions at most, with Enough questions"]
  Q --> P["change chore-slug, branch; proposal with the request; Lane chore"]
  P --> T["test-plan: the guard tests and checks; tasks 1-3"]
  T --> G["gate-guard: tests, build and lint green before the change; tests sealed"]
  G -- red --> STOP[stop: tell the owner what fails]
  G -- green --> B["per task: implementer, gate-task"]
  B --> R["one review pass, gate-review; must-fix → R-n, gate-task"]
  R --> A["acceptance: short card, approval bound to the commit"]
  B -. behaviour changes .-> L["propose bug or small with the reason; lane set"]
```

## Steps

1. **Start.** Say what to do (`/gh-chore "bump the Postgres image to 17"`). The agent asks one
   or two questions at most, with "Enough questions — decide the rest yourself"; what it
   decides is listed on the card.
2. **Guard.** The tests that cover the area (for a dependency or CI change, the whole suite),
   the build and the lint must pass before the change. `gate-guard` runs them and seals the
   tests: they stay green and unchanged to the end. A docs change no test covers is guarded by
   build and lint only, and the card says so.
3. **Build.** Small tasks, each closed by `gate-task`. In this lane the implementer may change
   the linter, CI and build configuration and the docs. A changed config file is a low tamper
   note on the card; loosening a check (`|| true`, a lowered threshold, an added ignore) is
   still refused.
4. **Review.** One reviewer pass after the last task. It checks the diff against the request:
   nothing a user sees changed, no guard test touched.
5. **Acceptance.** The short card: what changed, the checks (the guard, the last gate-task,
   gate-release), the review line, the diff stat and the PR text. The approval names the
   commit, as in every lane.

## Dependencies

A dependency or version named in the request counts as your yes (rule 5). Any other new
dependency, such as a package the upgrade pulls in on purpose or a new tool, is asked first.

## When it is not a chore

If the work turns out to change behaviour (a library's changed API or default, a test that
would have to change, new code paths), the agent stops and proposes the `bug` or `small` lane
with the reason. After your answer it runs `gh_quality.py lane set` and continues with
`/gh-fix` or `/gh-shape`. A sealed test is never changed to finish a chore.
