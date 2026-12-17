---
name: gh-chore
description: The chore lane, for work no user sees - update a dependency, fix CI, change a linter or its config, move or rename config files, update docs or the README, bump a Docker image. One or two questions at most, no specs, no design and no plan review; the existing tests, lint and build must pass before the change and the tests stay unchanged (gate-guard), small tasks each closed by gate-task, one review pass, then acceptance - the owner's only stop. A change of behaviour stops the chore and moves it to the bug or small lane.
argument-hint: "[what to do, in any words]"
disable-model-invocation: true
---

**First**, read `.claude/gh/workflow/stages.md` (stages, lanes, transitions, owner stops) and `.claude/gh/workflow/state.md` (state, guard, rulings, done gate) and `.claude/gh/workflow/build.md` (the pipeline it reuses); they are not in your context. `.claude/gh/workflow/gates.md` when a gate needs explaining.

## Chore lane — `/gh-chore "<what to do>"` in stage `idle`

The only description of the chore lane: `.claude/gh/workflow/stages.md`, the README and `/gh-shape` point here.
The owner stops once, at **acceptance**. Steps: `guard gate-task review acceptance
branch-check` (`.claude/gh/lanes.ini` → `[chore]`): no RED, no plan-checker, no verify.

Preconditions, by the current stage: `idle` → step 1. `shape` with a change the start screen
of `/gh-shape` has just put in this lane → step 3. `design:plan` or
`build:*` of a chore change → resume where `tasks.md` and `docs/build/<name>/` show you
stopped. Anything else: stop and say which stage we are in.

1. **What to do.** Take `$ARGUMENTS`; with none, ask "What should change?" with
   `AskUserQuestion` (options: the likely chores you see — an outdated dependency, a red CI
   job, a stale README section; the owner types under Other). Then at most **one**
   `AskUserQuestion` call with one or two questions that the repository cannot answer (which
   version, which job, which file), and a last question "Enough questions — decide the rest
   yourself?" with options `Go on asking (Recommended)` / `Enough, decide the rest yourself`.
   What stays open you decide; each decision is one line in `proposal.md` → `## Decided for
   you`, shown on the acceptance card.
   Behaviour a user would notice (a new or changed feature, a defect, a refactor) is not a
   chore: say so in one line and suggest `/gh-shape` or `/gh-fix`.
2. **The change.** Name it `chore-<short-slug>` yourself (say the name in one line; the owner
   may correct it). `openspec new change <name> --schema tdd-clean`;
   `printf '<name>\n' > .claude/change`; `printf '0\n' > .claude/fix-round`;
   `printf 'shape\n' > .claude/phase`;
   `python3 -I .claude/gh/scripts/suppressions_diff.py snapshot --change <name>`. Switch to
   the change's branch as `/gh-shape` (*Start*, step 4) does.
3. **The request.** Add `skip_specs: true` to the change's `.openspec.yaml` (a chore has no
   specs). Write `proposal.md`: `## Request` (the owner's words), `## What changes` (files,
   versions), `## Decided for you`, `## Lane` = `chore` (`python3 -I
   .claude/gh/scripts/gh_quality.py lane set chore "<why>"`; skip it when `lane get` already
   prints `chore`, as after `/gh-shape`). **New dependencies** (rule 5):
   a dependency or version the owner named in the request is their yes; any other new
   dependency (one the upgrade pulls in on purpose, a new tool) is asked with
   `AskUserQuestion` before it is added.
4. **The guard and the tasks.** `printf 'design:plan\n' > .claude/phase`. Write
   `test-plan.md`: `## Kind` = `chore`; `## Guard`: the existing tests that cover what the
   chore touches, one row each as `<path>::<test name>` (a dependency, build or CI change
   touches everything: the whole suite), and the checks that run with them (`build lint`, plus
   `types` when the touched area has types); when no test covers the change (docs only):
   "No tests cover this change: the guard is the build and lint checks only", said again on
   the acceptance card. `## Quality decisions` from `python3 -I
   .claude/gh/scripts/gh_quality.py table --change <name>` (the chore lane's starting values;
   build mode iteratively). Then `tasks.md`: small tasks, `- [ ] 1.1 <title>` (1–3 as a rule;
   one dependency upgraded per task), each with a `Demo:` line saying what shows it worked
   (the command, the green job, the rendered page).
5. **The guard runs.** `printf 'build:red\n' > .claude/phase`, then `make -f
   .claude/gh/gh.mk gate-guard GUARD_CHECKS="build lint" GH_FILES="<the guard tests' paths>"`
   (the whole suite: add `RED_TARGET=test` and leave `GH_FILES` out; docs only: `GUARD_TESTS=no`
   instead of the tests). It passes only when everything is green **before** the change and
   seals the tests (`docs/build/<name>/guard.json`); from then on `gate-tamper` fails on any
   change to a test, so they stay green and unchanged. Red before the change → stop and tell
   the owner what fails: the chore does not start from red (fixing it is a `/gh-fix` change).
6. **Build.** `printf 'build:green\n' > .claude/phase`; then per task, as `/gh-build`
   section 1 does for GREEN and the gate: brief `implementer` (the change is a chore; the
   task, the guard, the files; in this lane it may change the linter, CI and build
   configuration and the docs), then `make -f .claude/gh/gh.mk gate-task >
   docs/build/<name>/gate-task-<task>.log 2>&1`; green → `[x]` with the log path, one line in
   chat. A changed config file is a low tamper finding here (listed on the card); loosening a
   check (`|| true`, a lowered threshold, an added ignore) stays a high one.
7. **Review.** All tasks `[x]` → `printf 'build:review\n' > .claude/phase`; one `reviewer`
   pass (reports only) with the change name, the diff base and "chore: no specs and no
   design; check the diff against proposal.md and the guard in test-plan.md", saved as
   `docs/build/<name>/review-1.md`; then `make -f .claude/gh/gh.mk gate-review >
   docs/build/<name>/gate-review.log 2>&1` and the outcomes as `/gh-build` section 2 says. A
   proven must-fix becomes an `R-n` task built and checked by `gate-task`, with no second
   review. No security step, no e2e, no verify.
8. **Acceptance.** `printf 'release\n' > .claude/phase` and continue with
   `.claude/skills/gh-release/SKILL.md` in its short chore form (its *Chore lane* paragraph);
   approval is bound to the commit by `release_clean.py approve`, as in every lane; archive
   with `--skip-specs`.

**A chore that changes behaviour stops.** When the work turns out to change what a user sees
— a new library version changes an API or a default the product uses, a test would have to
change, the fix needs new code paths — stop at once and propose another lane with
`AskUserQuestion`: `bug` (a defect, or a narrow change the old tests cannot hold: continue
with `/gh-fix` section A from step 2 on this change) or `small` (new or changed behaviour:
remove `skip_specs`, `python3 -I .claude/gh/scripts/gh_phase.py set shape --reason "<why>"`
and continue with `/gh-shape`), with the reason and the evidence (the changelog line, the
test). After the owner's answer run `python3 -I .claude/gh/scripts/gh_quality.py lane set
<lane> "<why>"`. Never change a sealed test to finish a chore.
