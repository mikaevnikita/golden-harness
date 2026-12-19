---
name: gh-status
description: One screen - stage, components, active change, lane, build mode, task progress, latest reports, time per stage and the next command. "/gh-status cancel" abandons the active change after the owner confirms.
argument-hint: "[cancel]"
disable-model-invocation: true
---

For the next step of a stage or lane, read `.claude/gh/workflow/stages.md` (not in your context).

Read only; change no file (except `cancel` below). Answer in the owner's language, one screen:

1. Stage (`.claude/phase`), change (`.claude/change`), lane and build mode
   (`python3 -I .claude/hooks/session_start.py` prints them, with the lane's steps, builder
   check and verify depth; `python3 -I .claude/gh/scripts/gh_quality.py lane list` for its
   size, owner stops and the other lanes), fix round; the components with
   their profiles and the number of enabled rule packs (the same output, from `.claude/gh/PROJECT.md`),
   and which components the active change touches (from its `design.md` or proposal); the
   models and context windows per step (the `Models` line of the same output; `python3 -I .claude/gh/scripts/gh_models.py
   show` for the full list, `check` when an agent may differ from `defaults.ini`); the current
   branch (`git branch --show-current`) and the change's branch
   (`python3 -I .claude/gh/scripts/gh_quality.py branch <name>`), with one line when they differ
   or when the change's work sits on the base branch.
2. Planning artifacts: `openspec status --change <name> --json` → which are done; which owner
   stops are passed (`Status: accepted by owner, <date>, plan review` in `plan.md`, in
   `test-plan.md` in the bug lane; `contract review` in `plan.md` when the change has one;
   the chore lane has no plan review, only acceptance in `pr.md`; a change started on an
   older version keeps working); the criteria and mandatory checks
   (`trace_check.py criteria --change <name>` prints the counts).
3. Tasks: done / total, the next unchecked task; `R-n`, `S-n`, `FIX-n` still open; the
   number of rulings in `notes/rulings.md`; the tasks that wait for the owner and the tasks
   held behind them (`python3 -I .claude/gh/scripts/gh_wave.py waiting --change <name>`).
4. Latest reports with verdicts: `docs/build/<name>/review-*.md`, `ui-review-*.md`, `security-*.md`,
   `docs/verify/<name>/round-*/summary.md`.
5. The next command:

| Stage | Next |
|---|---|
| `init` | `/gh-shape` (sets OpenSpec up first) |
| `idle` | `/gh-shape`, `/gh-fix` for a defect, or `/gh-chore` for work no user sees |
| `shape` | `/gh-shape` (resume) |
| `design`, `design:skeleton`, `design:plan` | `/gh-design` (a chore: `/gh-chore`) |
| `build:*` | `/gh-build` (a chore: `/gh-chore`) |
| `verify` | `/gh-verify` (a FAIL runs the fix round by itself; `/gh-fix <IDs>` to resume it) |
| `release` | `/gh-release` |

If something is inconsistent (stage says build but the plan review is not passed outside the
chore lane, a change named in
`.claude/change` does not exist), say so in one line and suggest the fix.

**`/gh-status cancel`** (T17): confirm with the owner first, naming the change. Then either
archive it as abandoned (`openspec archive <name> --yes --skip-specs` after adding
"Abandoned: <reason>" to `proposal.md`) or delete the change directory, as the owner chooses; then `printf 'idle\n' > .claude/phase`, `: > .claude/change`, `rm -f .claude/fix-round`.
The change's branch is left as it is: say its name, and that `git switch <base>` and
`git branch -D <branch>` drop it when the owner wants to (never run them yourself).
