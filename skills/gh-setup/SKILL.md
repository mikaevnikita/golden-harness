---
name: gh-setup
description: Install the golden-harness engineering workflow (OpenSpec changes, TDD, machine gates, review, clean PRs) into the current git repository, or update, check or remove it. Works for a new empty repository and for an existing codebase (adopt mode, quality on changed code only). Touches neither the root CLAUDE.md nor the project's build files and CI.
argument-hint: "[install (default) | update | doctor | uninstall]"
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

- `python3 --version` >= 3.9 and `make --version` work; otherwise say what is missing and stop.
- Not a git repository (`git rev-parse --show-toplevel` fails) → do not ask yet: `git init` is
  one line of the install card below (an empty repository, nothing committed). A sub-folder of
  a repository → say to open Claude Code at its root and stop.
- Uncommitted work is not a problem: the installer touches only `.claude/`, `openspec/` and
  `.git/info/exclude` (never `.gitignore`, except taking its old block out on an update from
  before 2.0), and refuses only when those have uncommitted changes (then ask the user to
  commit or stash them; never do it for them).

## 2. `install` (the default)

**One card, one question call to install** (install or not, the branch names, a first commit if missing), then the owner settings (two question calls), then one
restart. Nothing else is asked. There is one way to install: everything of the workflow stays
on this machine (listed in `.git/info/exclude`); only code, tests and lasting docs go to git.

1. Plan: `gh_install.py plan --target . --json`. Read `engine.conflict`, `problems`, `notes`.
   No repository yet → the plan cannot run before `git init`; run it right after `git init`
   in step 5, before `apply` (stop and report if it then shows a problem).
2. A `STOP:` line or a problem other than uncommitted changes → show it as is and stop; a
   conflict (a team file with the same path, e.g. its own `reviewer.md`) is the user's call,
   never overwrite their file.
3. The card, at most 6 short lines, in the user's language:
   - `golden-harness <version> → <folder>`: one plain sentence of what it is (a workflow for
     Claude Code: agents, checks and approval steps that take a task to a reviewed PR);
   - the steps that will run, only those that apply: `git init`; the first commit on `main`;
     install;
   - one line on where things live: everything of golden-harness stays on this machine (git
     ignores it through `.git/info/exclude`, a personal list that is never shared); only code,
     tests and lasting docs go to git, so colleagues get ordinary commits and PRs;
   - what is added: about N files in `.claude/` and `openspec/schemas/`, hooks in
     `.claude/settings.local.json`, Claude attribution off;
   - what is left alone: `CLAUDE.md`, `.gitignore`, build files, CI, and every other file of
     the folder.
4. One `AskUserQuestion` with up to three questions, each self-explaining in plain words, in
   the user's language, with no internal terms:
   1. **Install** — "Install golden-harness here? Its files (agents, checks, settings in
      `.claude/` and `openspec/`) stay on this computer and never get into your commits." —
      **Install** (Recommended) / **Cancel** ("Change nothing.").
   2. **Branches** — "How does your team name branches? golden-harness works on one branch per change,
      named by this pattern, `<name>` being the change (e.g. `add-wallets`)." Read the
      pattern from the plan's `branches` (the repository's own branches, newest first): the
      prefix most of them share (`feature/`, `feat/`, `chore/`, a ticket key such as
      `PAY-123-`), as `feature/<name>`. Options: the detected pattern (Recommended; say it was
      found in N branches), `feature/<name>` (the default; Recommended when nothing was detected);
      "Other" lets the
      owner type their own.
   3. **First commit** — only when the plan says `has_commits: false` (or there is no
      repository yet): "The repository has no commits yet, so there is no `main` branch to
      merge into or compare changes with. Create it?" — **Create `main`** (Recommended:
      "one empty commit `chore: initial commit`; your files are not touched") / **No**.
   Answers to 2 and 3 are only used when 1 is an install.
5. On an install answer, run the steps without further questions:
   `git init -b main` (if needed) → `git commit --allow-empty -m "chore: initial commit"`
   (when the owner chose it) → `gh_install.py apply --target .` → `gh_install.py doctor --target .`
   → `gh_quality.py set project.branch <pattern>` (the installed
   `.claude/gh/scripts/gh_quality.py`; skip it when the pattern is `feature/<name>`, the default).
6. **Owner settings**, right after the install, before the commit: do steps 1 (languages,
   owner channel — with installing Plannotator when chosen and missing — the models
   preset and the context windows, in two `AskUserQuestion` calls, more for custom windows) and 2 (output style) of the installed
   `.claude/gh/bootstrap.md`, exactly as written there; skip the `/reload-plugins` request:
   the restart below loads the plugin. Nothing is committed: `git status` shows no change.
7. Finish with three lines: what was installed (version, languages, channel, models, the
   branch pattern, the first commit if made), that Claude Code must be restarted in this folder once (the workflow rules,
   agents and plugins load at session start; this is the only restart), and that the next
   step is `/gh-shape` with the task (it sets OpenSpec up and the components; for an existing
   codebase it adopts it: the team's own commands become the gates', quality is measured on
   changed code only).

## 3. `update`

Brings the repository to the version installed on this machine; it never downloads anything.
Compare `$T/.claude/gh/VERSION` with `version` in `.claude/gh/install.ini`. An install from before 1.0 has
its engine in `.claude/wf/` instead (`plan` prints `legacy layout`): say that the update first
moves it to `.claude/gh/` and removes the old `/wf-*` skills, then go on as below. The same → say so,
and that `golden-harness update` in a terminal fetches a newer release for the machine (then
run `/gh-setup update` again); stop. Else: the uncommitted-changes check of section 1,
`gh_install.py plan --target . --for update` (add `--json` for `old_mode`,
`tracked_workflow_files` and `untrack_command`), show the card (what is
updated, which locally changed engine files are saved to `.claude/gh/backup/<old version>/`
before being replaced, what is removed), ask "Update?", then `gh_install.py update --target .`
and `doctor`. Project files (`PROJECT.md`, `defaults.ini`, `paths.ini`, `commands.mk`, ...) are
never replaced.

**An install from before 2.0 committed for the whole team** (`old_mode: shared` in the plan)
moves to the one way of 2.0: the update takes its block out of `.gitignore`, lists everything
of the workflow in `.git/info/exclude` and moves the hooks from `.claude/settings.json` to
`.claude/settings.local.json`. Say so on the card. When the plan's `tracked_workflow_files` is
not empty, those files are still in git (colleagues see them): name how many and a few, and
add to the same `AskUserQuestion` one question — "Take these files out of git? They stay on
disk; one commit of its own." — **Yes, one commit** (Recommended) / **No, leave them**. On yes,
after the update run the plan's `untrack_command` and
`git commit -m "chore: untrack golden-harness workflow files"` (commits language; on the base
branch first `git switch -c` a branch by the team's pattern, `<name>` = `untrack-golden-harness`,
merged like any change); never `git add -A`, never push. On no, say the command is in `doctor` whenever they want it.

## 4. `doctor`

`gh_install.py doctor --target .` and report its lines in plain words; for each FAIL say the
fix (usually `/gh-setup update`, or restarting Claude Code). WARN lines include the tools the project's
settings will need later (Docker for integration tests, autotests and load; k6 when the load
tool is k6; `pdftotext` when a task PDF is in the repository): name the install command for
this machine and ask before installing anything.

## 5. `uninstall`

The repository's own `/gh-remove` does this (it shows what goes, asks, and handles branches
and reports). Use this section only when `/gh-remove` is missing or broken: run
`gh_install.py uninstall --target .` (add `--purge` or `--force` only when the user asks) after
showing the card and asking "Remove?"; specs and changes in `openspec/` are never removed. Then
tell the user to restart Claude Code here.

Never edit files of the workflow by hand from this skill, never push, and never touch
`~/.claude/projects/`.
