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

- `python3 --version` >= 3.9 and `make --version` work; otherwise say what is missing and stop.
- Not a git repository (`git rev-parse --show-toplevel` fails) → do not ask yet: `git init` is
  one line of the install card below (an empty repository, nothing committed). A sub-folder of
  a repository → say to open Claude Code at its root and stop.
- Uncommitted work is not a problem: the installer touches only `.claude/`, `openspec/` and
  `.gitignore`, and refuses only when those have uncommitted changes (then ask the user to
  commit or stash them; never do it for them).

## 2. `install` (the default)

**One card, one question call to install** (the mode, the branch names, a first commit if missing), then the owner settings (two question calls), then one
restart. Nothing else is asked.

1. Plan: `gh_install.py plan --target . --json`. Read `mode` (the recommendation: **local**
   when there is code, **shared** when there is none), `engine.conflict`, `problems`, `notes`.
   No repository yet → the plan cannot run before `git init`; recommend **shared** if the
   folder has no source code (documents such as a PDF are not code), otherwise **local**, and
   run the plan right after `git init` in step 5, before `apply` (stop and report if it then
   shows a problem).
2. A `STOP:` line or a problem other than uncommitted changes → show it as is and stop; a
   conflict (a team file with the same path, e.g. its own `reviewer.md`) is the user's call,
   never overwrite their file.
3. The card, at most 6 short lines, in the user's language:
   - `golden-harness <version> → <folder>`: one plain sentence of what it is (a workflow for
     Claude Code: agents, checks and approval steps that take a task to a reviewed PR);
   - the steps that will run, only those that apply: `git init`; the first commit on `main`;
     a new branch (its name is asked below); install; one commit
     `chore: add golden-harness workflow` (for the whole team only, workflow paths only);
   - what is added: about N files in `.claude/` and `openspec/schemas/`, hooks in
     `.claude/settings.json` (or `settings.local.json` in local mode), Claude attribution off;
   - what is left alone: `CLAUDE.md`, build files, CI, and every other file of the folder.
4. One `AskUserQuestion` with up to three questions, each self-explaining in plain words, in
   the user's language, with no internal terms (no "shared", "local", "workflow" without
   saying what it is):
   1. **Install** — "Install golden-harness here? Choose who will see its files (agents,
      checks, settings in `.claude/` and `openspec/`).":
      - **For the whole team** — "Its files are committed on a new branch that you merge like
        any change: everyone who pulls gets the same agents, checks and settings. For a new
        project, or a team that agreed to use it.";
      - **Only on my machine** — "Nothing is committed. The files sit in this project folder,
        but git ignores them (a personal ignore list, `.git/info/exclude`, never shared), so
        they never get into your commits, pushes or PRs. Colleagues do not need to install
        anything: they get ordinary PRs with code, tests and docs only. On another computer
        you install it again. To try it alone in a team's repository.";
      - **Cancel** — "Change nothing.";
      the recommended one (from the plan: team when there is no code yet, my machine when
      there is) comes first with "(Recommended)" and its description ends with the reason in
      a few words ("the folder has no code yet" / "the repository already has code and a
      team").
   2. **Branches** — "How does your team name branches? golden-harness names the branches you
      share by this pattern, `<name>` being the change (e.g. `add-wallets`)." Read the
      pattern from the plan's `branches` (the repository's own branches, newest first): the
      prefix most of them share (`feature/`, `feat/`, `chore/`, a ticket key such as
      `PAY-123-`), as `feature/<name>`. Options: the detected pattern (Recommended; say it was
      found in N branches), `feature/<name>` if not detected, `pr/<name>`; "Other" lets the
      owner type their own. For the whole team the install itself goes on the pattern with
      `<name>` = `add-golden-harness`: say the exact branch name in each option.
   3. **First commit** — only when the plan says `has_commits: false` (or there is no
      repository yet): "The repository has no commits yet, so there is no `main` branch to
      merge into or compare changes with. Create it?" — **Create `main`** (Recommended:
      "one empty commit `chore: initial commit`; your files are not touched") / **No**.
   Answers to 2 and 3 are only used when 1 is an install.
5. On an install answer, run the steps without further questions:
   `git init -b main` (if needed) → `git commit --allow-empty -m "chore: initial commit"`
   (when the owner chose it) → for the whole team, when on the base branch, `git switch -c <the
   branch>` → `gh_install.py apply --target . --mode <mode>` → `gh_install.py doctor --target .`
   → `gh_quality.py set project.branch <pattern>` (the installed
   `.claude/gh/scripts/gh_quality.py`; skip it when the pattern is `pr/<name>`, the default).
6. **Owner settings**, right after the install, before the commit: do steps 1 (languages,
   owner channel — with installing Plannotator when chosen and missing — the models
   preset and the context windows, in two `AskUserQuestion` calls, more for custom windows) and 2 (output style) of the installed
   `.claude/gh/bootstrap.md`, exactly as written there; skip the `/reload-plugins` request:
   the restart below loads the plugin. Then (for the whole team)
   `git add -- .claude openspec .gitignore && git commit -m "chore: add golden-harness workflow"`.
   Never `git add -A`: the user's other files stay uncommitted. Do not push: the owner pushes
   and opens the PR of the install branch their team's way.
7. Finish with three lines: what was installed (version, mode, languages, channel, models,
   the branch and commit), that Claude Code must be restarted in this folder once (the workflow rules,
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
`gh_install.py plan --target . --for update`, show the card (what is
updated, which locally changed engine files are saved to `.claude/gh/backup/<old version>/`
before being replaced, what is removed), ask "Update?", then `gh_install.py update --target .`
and `doctor`. Project files (`PROJECT.md`, `defaults.ini`, `paths.ini`, `commands.mk`, ...) are
never replaced. A mode change is `update --mode <other>`.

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
