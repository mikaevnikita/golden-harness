---
name: gh-status
description: One screen - stage, components and profiles, active change, lane, build mode, task progress, latest reports, time per stage and agent, and the next command. "/gh-status cancel" abandons the active change (T17) after the owner confirms.
argument-hint: "[cancel]"
disable-model-invocation: true
---

Read only; change no file (except `cancel` below). Answer in the owner's language, one screen:

1. Stage (`.claude/phase`), change (`.claude/change`), lane and build mode
   (`python3 -I .claude/hooks/session_start.py` prints them, with the lane's steps, builder
   check and verify depth; `python3 -I .claude/gh/scripts/gh_quality.py lane list` for its
   rough time and the other lanes), fix round; the components with
   their profiles and the number of enabled rule packs (the same output, from `.claude/gh/PROJECT.md`),
   and which components the active change touches (from its `design.md` or proposal); the
   models and context windows per step (the `Models` line of the same output; `python3 -I .claude/gh/scripts/gh_models.py
   show` for the full list, `check` when an agent may differ from `defaults.ini`); the current
   branch (`git branch --show-current`) and the change's branch
   (`python3 -I .claude/gh/scripts/gh_quality.py branch <name>`), with one line when they differ
   or when the change's work sits on the base branch.
2. Planning artifacts: `openspec status --change <name> --json` → which are done; which gates
   are accepted (`Status: accepted by owner` in `acceptance.md` for G1, in `plan.md` for G2,
   in `test-plan.md` for G2s in lane S); the criteria and mandatory checks
   (`trace_check.py criteria --change <name>` prints the counts).
3. Tasks: done / total, the next unchecked task; `R-n`, `S-n`, `FIX-n` still open; the
   number of rulings in `notes/rulings.md`.
4. Latest reports with verdicts: `docs/build/<name>/review-*.md`, `ui-review-*.md`, `security-*.md`,
   `docs/verify/<name>/round-*/summary.md`.
   Time so far: `python3 -I .claude/gh/scripts/gh_timing.py summary` (the change's total, per
   stage, the top agents; from `docs/build/<name>/timing.md`), as printed.
5. The next command:

| Stage | Next |
|---|---|
| `init` | `/gh-shape` (sets OpenSpec up first) |
| `idle` | `/gh-shape`, or `/gh-fix` |
| `shape` | `/gh-shape` (resume) |
| `design`, `design:skeleton`, `design:plan` | `/gh-design` |
| `build:*` | `/gh-build` |
| `verify` | `/gh-verify`, or `/gh-fix <IDs>` after a FAIL |
| `release` | `/gh-release` |

If something is inconsistent (stage says build but no plan is accepted (G2), a change named in
`.claude/change` does not exist), say so in one line and suggest the fix.

**`/gh-status cancel`** (T17): confirm with the owner first, naming the change. Then either
archive it as abandoned (`openspec archive <name> --yes --skip-specs` after adding
"Abandoned: <reason>" to `proposal.md`) or delete the change directory, as the owner chooses; then `printf 'idle\n' > .claude/phase`, `: > .claude/change`, `rm -f .claude/fix-round`.
The change's branch is left as it is: say its name, and that `git switch <base>` and
`git branch -D <branch>` drop it when the owner wants to (never run them yourself).
