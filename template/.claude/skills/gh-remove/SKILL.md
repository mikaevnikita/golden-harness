---
name: gh-remove
description: Take golden-harness out of this repository - its engine, agents, hooks, rules and the /gh-* skills, its settings and ignore lines - after showing what goes and asking. The team's code, specs in openspec/ and the root CLAUDE.md stay. "/gh-remove --purge" also removes the project files (PROJECT.md, defaults.ini, ...) and the stage.
argument-hint: "[--purge]"
disable-model-invocation: true
---

Remove the workflow from the repository of this session. Speak the owner's language
(`owner.chat`). Everything runs through the shell with the installer of this repository,
`python3 -I .claude/gh/scripts/gh_install.py` (it removes only what it installed and recorded
in `.claude/gh/installed.txt`). Never delete anything by hand, never push, never touch
`~/.claude/projects/`.

## 1. Look first (read only)

- `git rev-parse --show-toplevel` is this folder and `.claude/gh/install.ini` exists; else say
  the workflow is not installed here and stop. Read `mode` from `install.ini`.
- The working tree is clean (`git status --porcelain` empty); else ask the owner to commit or
  stash first. Never stash or commit for them without asking.
- Work in progress: the stage (`.claude/phase`) and the change (`.claude/change`). A stage
  other than `init` and `idle` → say that the change `<name>` is unfinished and that its
  documents in `openspec/changes/<name>/` stay after the removal.
- Branches and worktrees of the workflow: `git branch --list 'gh/*' '<prefix>*'` (`<prefix>`: `project.branch` of
  `defaults.ini` up to `<name>`, `pr/` when unset) and `git worktree list`. Say which PR branches are already merged into the base branch
  (`git branch --merged <base>`).
- What stays and is the owner's: `openspec/` (specs, changes, ADRs, glossary, architecture),
  reports in `docs/build/`, `docs/verify/`, `docs/release/`, `docs/explain/`, the root
  `CLAUDE.md`, the build files and CI, `.github/workflows/gh.yml` if it was copied.

## 2. One card, one `AskUserQuestion`

The card (about 10 lines): the mode; what goes — `.claude/gh/` (engine), `.claude/agents/` of
the workflow, `.claude/hooks/`, `.claude/rules/golden-harness.md`, `.claude/skills/gh-*`,
`openspec/schemas/tdd-clean/`, our hooks, plugins and `attribution` in the settings file, our
block in `.git/info/exclude` (local) or `.gitignore` (shared); files changed locally are kept
and named; what stays (section 1). Then one `AskUserQuestion` call:

1. **Remove?** — "Remove the workflow (keep project files)" / "Remove everything (`--purge`:
   also PROJECT.md, defaults.ini, paths.ini, commands.mk and the stage)" / "Cancel". The first
   is recommended unless the owner passed `--purge`.
2. Only when there are `gh/*` or PR branches or worktrees: **Branches?** — "Keep them"
   (recommended) / "Delete merged PR branches and their worktrees". Unmerged branches are
   never deleted from this skill; name them so the owner can do it.
3. Only when reports exist: **Reports in `docs/`?** — "Keep" (recommended) / "Delete
   `docs/build/`, `docs/verify/`, `docs/release/`, `docs/explain/`".
4. Only when some engine files were changed locally: **Changed files?** — "Keep them"
   (recommended) / "Remove them too (`--force`)".

"Cancel" → stop, nothing changed.

## 3. Remove — the last tool calls of this session

Order matters: the hooks of this session stay loaded until Claude Code restarts and they call
files that are about to go, so the removal comes last.

1. Branches and reports, if chosen: `git worktree remove <path>` for each merged PR-branch
   worktree, `git branch -d <branch>` (never `-D`); `git rm -r -q` (shared) or `rm -r` (local,
   untracked) for the chosen report folders.
2. `python3 -I .claude/gh/scripts/gh_install.py uninstall --target . [--purge] [--force]` in
   the same shell call as `git status --short` after it, so no further call is needed.

## 4. Finish (no more tool calls)

Three to five lines from that output: what was removed and what was kept (and why); in shared
mode the removal is uncommitted — propose one commit `chore(gh): remove golden-harness` for the
owner to make or approve (on its own branch merged the team's way, never straight to the base branch); and
**restart Claude Code in this folder** — until then the old hooks, agents and `/gh-*` skills of
this session are still loaded (a hook error before the restart is expected and harmless). The
machine-wide install stays: `golden-harness uninstall` in a terminal removes it and the global
`/gh-setup`; `/gh-setup` installs the workflow here again.
