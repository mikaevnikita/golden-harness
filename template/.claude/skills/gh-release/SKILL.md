---
name: gh-release
description: Stage release - merge the design delta into the living docs, README and CHANGELOG, build the clean PR branch (named the team's way) without workflow files and reports, run gate-release, prepare the Try-it commands, propose the one commit and a short PR description. Ends at G4; archive, push and PR only after approval.
disable-model-invocation: true
---

Precondition: `.claude/phase` is `release` and the latest `docs/verify/<name>/round-N/summary.md`
is PASS (or the owner accepted what remains). Base branch: the one the PR goes to (ask if it
is not `main`).

**Verify has not run** (the stage is `verify` or a finished `build:*`, and there is no
`docs/verify/<name>/round-N/`): never offer to skip it. Ask once with `AskUserQuestion`:
"Full verify (Recommended)" — every approved checker and `gate-verify`, as `/gh-verify`
describes; "Fast verify" — `make -f .claude/gh/gh.mk gate-trace` only (every scenario has a
test), for an owner in a hurry. Then `printf 'verify\n' > .claude/phase`, do the
`/gh-verify` steps in the chosen form and, on PASS, continue here. Any other stage: stop and
say which stage we are in.

Documents (living docs) are in the documents language (`owner.documents`); the commit, the PR
title and description and CHANGELOG in the commits language (`owner.commits`, English when
unset; type and scope of the Conventional Commit stay English); README in the language it is
written in (`.claude/gh/defaults.ini`).

1. **Living docs** — `design.md` stays behind with the change, so merge what lasts from it
   into `openspec/architecture.md` (layers, layout, the data model) and
   `openspec/security-model.md` (threats); the glossary and the ADRs are already in place.
   Only what a colleague needs months later; no history of how the change was made. Update `README.md` (what changed for users and how to run and
   verify it) and `CHANGELOG.md`.
2. **Commit the working branch** `gh/<name>` (it is never shared): one commit "chore(gh):
   working state of <name>".
3. **Clean branch** — `python3 -I .claude/gh/scripts/release_clean.py build --change <name> --base <base>`
   (lane S, `skip_specs: true`: add `--skip-specs`). It creates the PR branch (`<pr>` below: `python3 -I .claude/gh/scripts/gh_quality.py branch <name>`, the team's pattern, `pr/<name>` by default) in a separate
   worktree with the changed code, tests and lasting docs staged, archives the change **inside
   that worktree** so `openspec/specs/` arrives merged, and prints what it left out (the
   change's working documents, the schema, workflow files, reports, large files). Read the
   list: anything the colleagues need that was left out is a question for the owner. The
   working branch is not archived yet.
4. **Checks** — `make -f .claude/gh/gh.mk gate-release` (excluded paths, secrets and file sizes, then a clean copy
   of the worktree builds and passes build, lint, types, arch, test and
   `openspec validate --all --strict`; mutation, autotests and load are not rerun — verify ran
   them on the same code). Logs to `docs/release/<name>/`.
5. **Try it** — what the profile of each touched component says (`.claude/gh/profiles/<profile>.md`
   → *Try it / Demo*), from a clean checkout of the worktree, built from `.claude/gh/PROJECT.md` →
   *Commands*: `backend` / `worker` — 2–5 commands (start, one request or job per new
   behaviour with the expected answer, stop); UI profiles — the start command and URL (or the
   build to install) plus **screenshots or a short video of each new flow**, saved in
   `docs/release/<name>/media/`; `game` — a build and what to try; `smart-contract` — the
   commands on a local fork or testnet. **The first command reproduces the spec's example
   exactly**: pass the parameters that make it deterministic (a seed, a fixed clock, the
   simulated failure rate set to 0 or to the example's value, the example's input), so the
   owner sees the same numbers as the scenario in the delta spec — never the defaults when
   they differ (e.g. 10 % random refusals). Other settings (the defaults, a bigger run) go on
   a second line, saying what changes. Run them yourself first and check the output matches
   the spec; put them in `pr.md` and the card.
6. **Commit and PR text** — write `docs/release/<name>/pr.md`: "Try it" (for the owner only),
   then the **one commit** of the PR and the PR description, both in the commits language:
   - **Commit**: one Conventional Commit for the whole PR, so the history stays clean whatever
     the merge style. Subject = the PR title (`feat(bulk-payments): all-or-nothing bulk
     payments`), body 1–3 lines. Exception: the skeleton of a new project goes as its own first
     PR (`build: project skeleton`) before the feature PR, so the reviewer does not look for
     the feature among config files.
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
   without it the change ships to testnet only and the card says so.

**G4** — card: the diff stat of the PR, 3–7 "look here" points with `file:line`, "Try it" (with
the screenshots or video for UI components, linked or shown inline in `plannotator`), the
external audit line for smart contracts,
the feature flag (name, default, how to turn it on, the removal task — or "no flag"),
review should items left from build, the rulings of the change (`notes/rulings.md`, one line
each; `plan-checker` with the brief `rulings` runs before the card and each `ask` line is a
decision on it), risks, what was left out. Open the code review of the
worktree and `pr.md` per `.claude/gh/owner-gate.md`.

- Code changes requested → remove the worktree and `<pr>` (nothing was archived, so
  nothing to undo) and go back with the owner's choice: **T14** (`/gh-design`) or build
  (`printf 'build:red\n' > .claude/phase` with new tasks `G4-n`).
- Approved → add `Status: accepted by owner, <date>` to `pr.md`. Then **T16**:
  1. **Archive** on `gh/<name>`: `openspec archive <name> --yes` (lane S, `skip_specs: true`:
     `--skip-specs`), `openspec validate --all --strict`, commit "chore(gh): archive <name>".
     The clean branch needs no rebuild: it already carries the merged specs.
  2. In the worktree make the one approved commit, `git push -u origin <pr>`,
     `gh pr create --base <base> --head <pr>` with the description.
  3. `printf 'idle\n' > .claude/phase`, `: > .claude/change`, `rm -f .claude/fix-round`, and
     remove the worktree when the owner agrees. Card: the PR link and the next step.
