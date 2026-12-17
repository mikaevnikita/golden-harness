---
name: gh-release
description: Stage release - merge the design delta into the living docs, README and CHANGELOG, run gate-release on the change's branch (nothing of the workflow, no secrets, no workflow words, builds clean), prepare the Try-it commands, write the one commit and a short PR description, squash the branch into that commit. Ends at acceptance, the owner's last stop; archive, push and PR only after approval.
disable-model-invocation: true
---

**First**, read `.claude/gh/workflow/stages.md` (stages, lanes, transitions, owner stops) and `.claude/gh/workflow/state.md` (state, guard, rulings, done gate); they are not in your context. `.claude/gh/workflow/gates.md` when a gate needs explaining.

Precondition: `.claude/phase` is `release` and the latest `docs/verify/<name>/round-N/summary.md`
is PASS (or the owner accepted what remains; the chore lane has no verify, see below). Base branch `<base>`: the one the PR goes to
(`project.base` of `defaults.ini`, else `main`; ask if neither fits). The change's branch
`<branch>`: the current one, cut from `<base>` by `/gh-shape`
(`python3 -I .claude/gh/scripts/gh_quality.py branch <name>`). Still on `<base>` itself →
`git switch -c <branch>` first (the uncommitted work moves along); never commit to `<base>`.

**Verify has not run** (not the chore lane; the stage is `verify` or a finished `build:*`, and there is no
`docs/verify/<name>/round-N/`): never offer to skip it. Ask once with `AskUserQuestion`:
"Full verify (Recommended)" — every approved checker and `gate-verify`, as `/gh-verify`
describes; "Fast verify" — `make -f .claude/gh/gh.mk gate-verify-fast` only (every scenario
has a test, and the planned tests ran and passed in the JUnit reports), for an owner in a hurry. Then `printf 'verify\n' > .claude/phase`, do the
`/gh-verify` steps in the chosen form and, on PASS, continue here. Any other stage: stop and
say which stage we are in.

**Chore lane** (`gh_quality.py lane get` prints `chore`; `/gh-chore`): there is no verify, so
the precondition is the last `gate-task` green and the review done (`docs/build/<name>/`);
never ask for a verify. Step 1 only when the chore itself is not the README or a doc: one
CHANGELOG line if the project keeps one, no living docs. Step 3 gives the commands that show
the chore worked (the task's `Demo:` lines) instead of Try it. The card is the short one: what
changed (the request and the tasks, `proposal.md` → `## Decided for you`), the checks (the
guard from `docs/build/<name>/guard.json`: the tests and the checks that passed before the
change, or "No tests cover this change: the guard is the build and lint checks only"; the
last gate-task line; gate-release), the review line and its should items, the tamper notes
(each `config-changed` line) and rulings, the exceptions line, the diff stat and `pr.md`.
Approval, archive (`--skip-specs`) and push as below.

**Drafts from verify.** When `docs/release/<name>/drafts/` holds the drafts verify wrote
(`README.md` or `README.diff.md`, `CHANGELOG.md`, `pr.md`, `living-docs.md`), steps 1 and 4
start from them instead of from scratch: check each against the code on the branch and the
latest verify round (a draft older than a fix round is rewritten, not trusted), then move it
into place. Delete the drafts folder after step 4 (`docs/release/` never goes to the PR anyway).

Documents (living docs) are in the documents language (`owner.documents`); the commit, the PR
title and description and CHANGELOG in the commits language (`owner.commits`, English when
unset; type and scope of the Conventional Commit stay English); README in the language it is
written in (`.claude/gh/defaults.ini`).

1. **Living docs** — `design.md` stays behind with the change, so merge what lasts from it
   into `openspec/architecture.md` (layers, layout, the data model) and
   `openspec/security-model.md` (threats); the glossary and the ADRs are already in place.
   Only what a colleague needs months later; no history of how the change was made. For each
   accepted ADR whose `Covers:` the change touched, read its `Stale when:`; if it now holds,
   tell the owner on the card (a new ADR is a design decision, T14). Update `README.md` (what changed for users and how to run and
   verify it) and `CHANGELOG.md`.
2. **Checks** — `make -f .claude/gh/gh.mk gate-release` (`BASE=<base>` when it is not the
   project's base), logs to `docs/release/<name>/`. It runs `gate-traces` (no workflow word in
   the product's files), then `gate-living` (warnings only, never a FAIL unless `STRICT=1`):
   every scenario of the living specs, with this change's delta applied, still has a test
   carrying its ID and no test carries a gone ID (`trace living: ...`), and the ADRs' `Status`
   and `Covers` lines hold (`adr: ...`); keep its two summary lines for the card, and fix a
   warning this change caused (a test lost its ID, an ADR's path moved). Then `release_clean.py verify`: against the merge-base with `<base>`,
   no workflow file tracked or left unignored (the paths of `.claude/gh/PROJECT.md` → *Release
   exclusions* and the installer's work files; a team file unchanged since the base is fine),
   no likely secret, no file over the size limit, no workflow word in a changed file; then the
   tracked files, copied to a clean folder, pass build, lint, types, arch, test and
   `openspec validate --all --strict` without the workflow (skipped when the copy has no specs
   and no changes). Mutation, autotests and load are not
   rerun — verify ran them on the same code. A FAIL is fixed here: a workflow file in git →
   `git rm --cached <path>` (the file stays on disk) and its path into `.git/info/exclude`; a
   workflow word → reword the product file (or a line in `.claude/gh/traces-allow.txt` for a
   real false positive, e.g. "account owner" in the domain); a secret → out of the code. Never
   loosen the exclusions to pass.
3. **Try it** — what the profile of each touched component says (`.claude/gh/profiles/<profile>.md`
   → *Try it / Demo*), from the change's branch, built from `.claude/gh/PROJECT.md` →
   *Commands*: `backend` / `worker` — 2–5 commands (start, one request or job per new
   behaviour with the expected answer, stop); UI profiles — the start command and URL (or the
   build to install) plus **screenshots or a short video of each new flow**, saved in
   `docs/release/<name>/media/`. When the last verify round has E2E evidence
   (`docs/verify/<name>/round-N/evidence/`), use it instead of new shots: `python3 -I
   .claude/gh/scripts/evidence_index.py build <that folder>` (the table scenario, step,
   screenshot, console, network, axe, verdict in its `index.md`) and `evidence_index.py key
   <that folder>` (at most 3 key screenshots); the evidence stays where it is; `game` — a build and what to try; `smart-contract` — the
   commands on a local fork or testnet. **The first command reproduces the spec's example
   exactly**: pass the parameters that make it deterministic (a seed, a fixed clock, the
   simulated failure rate set to 0 or to the example's value, the example's input), so the
   owner sees the same numbers as the scenario in the delta spec — never the defaults when
   they differ (e.g. 10 % random refusals). Other settings (the defaults, a bigger run) go on
   a second line, saying what changes. Run them yourself first and check the output matches
   the spec; put them in `pr.md` and the card.
4. **Commit and PR text** — write `docs/release/<name>/pr.md`: "Try it" (for the owner only),
   then the **one commit** of the PR and the PR description, both in the commits language:
   - **Commit**: one Conventional Commit for the whole PR, so the history stays clean whatever
     the merge style. Subject = the PR title (`feat(bulk-payments): all-or-nothing bulk
     payments`), body 1–3 lines. Exception: the skeleton of a new project, when the owner
     committed it at the plan review (`build: project skeleton`), stays its own commit before the feature
     one, so the reviewer does not look for the feature among config files (step 5).
   - **PR description** by `.claude/gh/pr-template.md` — or the team's own PR template when the
     repository has one (that file lists where to look): Context (ticket, why), What changed,
     Decisions and trade-offs (ADR links), How to test (one or two lines), Checklist (only true
     items, plus the *PR checklist* of each touched component's profile). Leave out sections
     with nothing to say.
   - No `Co-Authored-By` trailer and no "Generated with" line (the installer turns Claude
     Code's attribution off; keep it off even if the session suggests otherwise, unless the
     owner turned it on).
   **smart-contract, before a mainnet deployment:** the external audit is required
   (`profiles/smart-contract.md` → *Release*). Ask the owner with `AskUserQuestion` whether the
   audit is done, and record the audit report's path (and its findings' status) in `pr.md`;
   without it the change ships to testnet only and the card says so. When the audit is not
   done yet, prepare it: `docs/release/<change>/audit-package.md` for the auditors, from the
   `audit-prep-assistant` checklist (`.claude/gh/security-kits.md` → `smart-contracts`, *At
   release*), linked on the card; it only informs, any code change it calls for goes through
   `/gh-fix`.

5. **Squash** — the branch becomes the one commit of `pr.md`, with no other commit and nothing
   of the workflow in it:
   - `git add -A` (the workflow's files are in `.git/info/exclude`, so only product files are
     staged), then `git reset --soft "$(git merge-base <base> HEAD)"` — or down to the skeleton
     commit when step 4's exception applies. With nothing committed yet `HEAD` is the
     merge-base and the reset changes nothing.
   - `git commit -F docs/release/<name>/commit.txt`, the commit of `pr.md` written to that file
     first (subject, blank line, body; no attribution lines).
   - `git log --oneline <base>..HEAD` shows one commit (two with the skeleton);
     `python3 -I .claude/gh/scripts/release_clean.py check --base <base>` is PASS again;
     `git status --porcelain` is empty.

**Acceptance** — card, opening with the **facts** that decide: gate-release, the verify round
(`docs/verify/<name>/round-N/summary.md`: each check PASS, or skipped by whom) and one line
"verify found N, fixed in K rounds" (N = the findings of every round's `summary.md`, K = the
fix rounds, `.claude/fix-round`; "verify found nothing" when round 1 passed), gate-security
when security ran, the tests (count, all passing; the `trace results` line of `quality.log`:
every planned test ran and passed, or "not checked" when the owner accepted no report); a check that did not run or could not be
checked is named as "not checked", never as clean. The review can only **veto**: the card says
"ready" only when every fact is green and no proven must-fix is open; an unproven finding, a
should or a nit never blocks. One line from `python3 -I .claude/gh/scripts/review_check.py
summary --change <name>` (`review: N findings, M fixed, K rejected, …`; defects the reviewers
listed under `## Pre-existing` are counted there as the base's, not this change's: name them as
follow-ups, never as blockers). Then the diff stat
of the PR (`git diff --stat <base>...HEAD`), 3–7 "look here" points with `file:line`, "Try it" (for UI
components the link to the evidence `index.md` and at most 3 key screenshots inline, or the
screenshots or video of `media/` when there is no E2E evidence; shown inline in `plannotator`), the
external audit line for smart contracts,
one **living docs** line from `gate-living` (e.g. `Living docs: 42 scenarios, 1 without a
test, 0 stale IDs; ADRs: 6, 1 finding`; each warning is in the log),
the feature flag (name, default, how to turn it on, the removal task — or "no flag"),
the tests in two lists — those that prove the owner's mandatory checks (count per criterion)
and the **technical** ones added for coverage (`docs/build/<change>/technical-tests.md` and the
`tech` rows of `test-plan.md`, one line each: test, what it covers),
review should items left from build (an owner who rejects one or leaves it: `review_check.py
outcome … rejected|wontfix`), **what the agent decided by itself**: `acceptance.md` →
`## Assumed for you`, the rulings of the change (`notes/rulings.md`, one line
each, the fixes of the automatic fix rounds among them) and the tamper rulings, so the owner
can overturn any of them (when `python3 -I .claude/gh/scripts/gh_quality.py lane get
plan_checker` prints `on`, before the card run `plan-checker` with the brief `rulings`, the
change and the commit the build started from: every `ask` line becomes a decision waiting on
the card, keep the ruling or overturn it, never a silent line in the list); the guard's unlocks during the change (`python3 -I
.claude/gh/scripts/gh_guard.py status --short` for an open one, and the `unlock` lines of
`.claude/guard-log` since the change began: paths, the owner's words, when), the exceptions
the change added (`suppressions_diff.py added --change <name>`: one line each with its ADR,
or "no new exceptions"; a line without an ADR is a defect to fix before the card), risks, what was left out, and the capabilities whose living specs the
archive will update after approval (`openspec/specs/<capability>/`; none in the bug lane). Open the
code review of `<base>...HEAD` and `pr.md` per `.claude/gh/owner-gate.md`.

- Code changes requested → nothing was archived or pushed, so nothing to undo; the commit
  stays and later work goes on top of it (release squashes again). Go back with the owner's
  choice: **T14** (`/gh-design`) or build (`printf 'build:red\n' > .claude/phase` with new
  tasks `ACC-n`).
- Approved → `python3 -I .claude/gh/scripts/release_clean.py approve --change <name>`: it
  writes `Status: accepted by owner, <date>, acceptance, commit <sha>` into `pr.md`, naming the
  squashed commit the owner saw. An owner-requested change after this is a new acceptance
  (fix it,
  squash, the card again, `approve` again). Then **T16**:
  1. **Archive in place**: `openspec archive <name> --yes` (the bug lane, `skip_specs: true`:
     `--skip-specs`) merges the delta specs into `openspec/specs/` and moves the change's
     documents to `openspec/changes/archive/` (excluded: they stay on this computer, never in
     git). `openspec validate --all --strict`; then `git add openspec/specs` and
     `git commit --amend --no-edit` (skip both when nothing in `openspec/specs/` changed), and
     `release_clean.py check --base <base>` PASS.
  2. `python3 -I .claude/gh/scripts/release_clean.py approved --change <name>` must PASS:
     HEAD differs from the approved commit only in `openspec/specs/` (the archive's amend),
     with the same message and a clean tree. FAIL → push nothing, show the owner what changed
     (its output) and show the acceptance card again.
  3. `git push -u origin <branch>`, `gh pr create --base <base> --head <branch>` with the
     description.
  4. `printf 'idle\n' > .claude/phase`, `: > .claude/change`, `rm -f .claude/fix-round`.
     Card: the PR link and the next step (the next change starts from `<base>` again).
