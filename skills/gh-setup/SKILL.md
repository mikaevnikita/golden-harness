---
name: gh-setup
description: Install the golden-harness engineering workflow (OpenSpec changes, TDD, machine gates, review, clean PRs) into the current git repository, or update, check or remove it. Works for a new empty repository and for an existing codebase (adopt mode, quality on changed code only). Touches neither the root CLAUDE.md nor the project's build files and CI.
argument-hint: "[install (default) | update | doctor | uninstall] [--mode local|shared]"
disable-model-invocation: true
---

Install, update, check or remove the golden-harness workflow in the repository of this session.
Speak the user's language. Everything below runs through the shell; the installer is
`<template>/.claude/gh/scripts/gh_install.py` (standard library Python 3.9+, git).

## 0. Find the template

The workflow is copied from the golden-harness installed on this machine (`install.sh`; no
network here). This skill's folder is a link into that install, so:

```
T="${GOLDEN_HARNESS_DIR:-$(cd -P "<this skill's base directory>" && cd ../../template && pwd)}"
```

(the base directory is shown above when the skill loads, usually `~/.claude/skills/gh-setup`;
`GOLDEN_HARNESS_DIR` points at another `…/template` when set). Check that
`$T/.claude/gh/scripts/gh_install.py` exists; if not, say golden-harness is not installed
properly and give the install line from its README. The version on the machine is
`cat "$T/.claude/gh/VERSION"`. The installer is `python3 -I "$T/.claude/gh/scripts/gh_install.py"`.

## 1. Preconditions

- The session's folder is the root of a git repository (`git rev-parse --show-toplevel` equals
  it). Not a repository → offer `git init` and stop until the user says yes.
- `python3 --version` >= 3.9 and `make --version` work; otherwise say what is missing and stop.
- The working tree is clean (`git status --porcelain` empty); otherwise ask the user to commit
  or stash first. Never stash or commit for them without asking.

## 2. `install` (the default)

1. Plan: `gh_install.py plan --target . --json`. Read `mode`, `detect`, `engine.conflict`,
   `problems`, `notes`.
2. Mode — one `AskUserQuestion` (recommendation first):
   - **local** (recommended when `detect.has_code`): nothing of the workflow is committed; its
     files are listed in `.git/info/exclude`, the hooks go to `.claude/settings.local.json`.
     The team sees only the code changes and clean PRs. Right for trying it in a team repository.
   - **shared** (recommended for a new or personal repository): the workflow is committed on
     `gh/*` branches so every clone has it; PR branches are still built without it.
   If the user chose shared and the current branch is not `gh/*`, create `gh/setup`
   (`git switch -c gh/setup`) before applying.
3. Show the setup card: `gh_install.py plan --target . --mode <mode>` prints it. Explain in two
   or three plain lines what will happen: the files land in `.claude/gh/`, `.claude/agents/`,
   `.claude/skills/gh-*`, `.claude/hooks/`, `.claude/rules/golden-harness.md` and
   `openspec/schemas/tdd-clean/`; the root `CLAUDE.md`, the build files and CI are not touched.
   A `STOP:` line (a conflict: a file of the team with the same path, e.g. its own agent named
   `reviewer.md`) is shown as is; resolving it is the user's decision (rename theirs, or skip
   installing) — never overwrite their file.
4. Ask "Install?" (`AskUserQuestion`, yes / no). On yes:
   `gh_install.py apply --target . --mode <mode>`, then `gh_install.py doctor --target .`.
5. Shared mode: propose one commit on `gh/setup` (`chore: add golden-harness workflow`) and
   make it only after the user's yes.
6. Finish with three lines: what was installed (version, mode), that Claude Code must be
   restarted in this folder (hooks, agents and rules load at session start), and that the next
   step is `/gh-shape` (it asks languages, channel and models, sets OpenSpec up, and for an
   existing codebase adopts it: the team's own commands become the gates' commands, quality is
   measured on changed code only).

## 3. `update`

Brings the repository to the version installed on this machine; it never downloads anything.
Compare `$T/.claude/gh/VERSION` with `version` in `.claude/gh/install.ini`. An install from before 1.0 has
its engine in `.claude/wf/` instead (`plan` prints `legacy layout`): say that the update first
moves it to `.claude/gh/` and removes the old `/wf-*` skills, then go on as below. The same → say so,
and that `golden-harness update` in a terminal fetches a newer release for the machine (then
run `/gh-setup update` again); stop. Else: clean tree check,
`gh_install.py plan --target . --for update`, show the card (what is
updated, which locally changed engine files are saved to `.claude/gh/backup/<old version>/`
before being replaced, what is removed), ask "Update?", then `gh_install.py update --target .`
and `doctor`. Project files (`PROJECT.md`, `defaults.ini`, `paths.ini`, `commands.mk`, ...) are
never replaced. A mode change is `update --mode <other>`.

## 4. `doctor`

`gh_install.py doctor --target .` and report its lines in plain words; for each FAIL say the
fix (usually `/gh-setup update`, or restarting Claude Code).

## 5. `uninstall`

The repository's own `/gh-remove` does this (it shows what goes, asks, and handles branches
and reports). Use this section only when `/gh-remove` is missing or broken: run
`gh_install.py uninstall --target .` (add `--purge` or `--force` only when the user asks) after
showing the card and asking "Remove?"; specs and changes in `openspec/` are never removed. Then
tell the user to restart Claude Code here.

Never edit files of the workflow by hand from this skill, never push, and never touch
`~/.claude/projects/`.
