# Adoption (stage `design:skeleton` in an existing repository, once)

The counterpart of `.claude/gh/skeleton.md` for a repository that already has code
(`[project] kind = adopted` in `.claude/gh/defaults.ini`, set by `.claude/gh/bootstrap.md`). Done by
`/gh-design` right after part 1 of the first change's design, while `.claude/gh/paths.ini` has
no `code` paths. Part 1 showed the stack **as it is** and asked only the missing slices
(*Approved stack* in `.claude/gh/PROJECT.md`):
nothing is rewritten, re-laid out or re-tooled here. This step teaches the machine gates the
repository's own commands and fixes the line between old code and new code. No owner gate: the
result goes into the plan review. A new tool the owner has not approved still needs their "yes"
(WORKFLOW.md rule 5).

**Ground rules.** The repository's own files stay as they are: the root `CLAUDE.md`, the
Makefile / `package.json` / build scripts, linter configs, `.dockerignore`, CI. Everything of
the workflow lives in `.claude/gh/` (`commands.mk`, `paths.ini`, `PROJECT.md`) and
`openspec/`: thresholds, `GH_*` variables and exclusions of `.claude` / `openspec` are
command-line options in `commands.mk` (`ruff check --extend-exclude .claude,openspec .`), never
lines in the team's config. The quality bar
applies to **the code a change writes or touches**, measured against `GH_BASE` (the commit the
work started from, `make -f .claude/gh/gh.mk` exports it); old code is not made to meet it.

**Who does it.** The `skeleton-builder` subagent follows this file step by step (its logs: `docs/build/adopt/`); the main
session switches the stage (the line below, and `design:plan` at the end), briefs it with the
change name and this file's path, reads its summary (about 15 lines, the full report in
`docs/build/skeleton/report.md`) and asks the owner what it reports as open. The main session
does the steps itself only when the subagent cannot run.

`printf 'design:skeleton\n' > .claude/phase`. Then:

1. **Paths** — fill `.claude/gh/paths.ini` from the existing layout: `code` (source folders,
   migrations), `build` (manifests, lock files, Dockerfile, the repository's Makefile: listed so
   that a change *may* touch them, as any change might), `tests` (where the tests live and how
   they are named: `tests/*`, `*_test.go`, `*.spec.ts`), `autotests`, `loadtests`. Check every
   glob with `git ls-files '<glob>' | head`; a glob that matches nothing is a mistake.
2. **Commands** — fill each target of `.claude/gh/commands.mk` by **calling the repository's own
   commands** (`$(MAKE) -f Makefile test`, `npm run lint`, `./gradlew check`, `go test ./...`),
   and the table in `.claude/gh/PROJECT.md` → *Commands*. Where the repository has no command for a
   target:
   - `lint`, `types`: the repository's linter and type checker over the files changed since
     `$GH_BASE` (`git diff --name-only --diff-filter=ACMR $GH_BASE -- <globs>`), or over
     everything when they are already clean on the whole tree;
   - `test`: the repository's tests; coverage is enforced **on changed lines** (diff coverage:
     e.g. `diff-cover` over a Cobertura / LCOV report, or the stack's equivalent): changed
     domain lines >= `$GH_COVERAGE_DOMAIN` %, other changed lines >= `$GH_COVERAGE_OTHER` %;
     and a JUnit XML report of the tests run into `$GH_JUNIT_DIR` when it is set, through the
     repository's own command and the runner's own option or variable (the header of
     `commands.mk` lists hints; Gradle and Maven write one already: copy it). The same for
     `autotests` and `securitytests` once they are on. A runner that cannot write one is the
     owner's call at the plan review (`test-plan.md` → `## Test results`);
   - `arch`: the architecture contracts for **new modules and the target layout** (step 4);
     old modules are listed as allowed exceptions in the contract's own config;
   - `mutate-incr` / `mutate`: on the domain files changed since `$GH_BASE` (both), never the
     whole legacy tree;
   - `contract`: the linters on the contract files in `api/` once a change writes one (lint
     the existing specs if the repository has them; describing an undocumented API is a change
     of its own);
   - `autotests`, `loadtests`, `securitytests`: wait until a plan review turns them on.
   The gates run lint, types, arch, test and mutation at the same time: set `GH_SERIAL` in
   `commands.mk` (its header) to the targets that must run alone — a mutation tool that changes
   the source in place, two commands sharing one build folder (two `./gradlew` calls).
   Every new tool is in *Approved stack*. A target with nothing to run says so and passes only
   through an ADR (`echo "arch: not used, ADR-0003"`), never as a silent `true`; gate-canary
   skips such a target with a note naming the ADR, so it needs no canary.
3. **Baseline** — before any change code, on the untouched tree, run and log to
   `docs/build/adopt/`: `make -f .claude/gh/gh.mk gh-selftest`, `make -f .claude/gh/gh.mk lint
   types arch test`, `make -f .claude/gh/gh.mk gate-quality`, `openspec validate --all --strict`,
   `make -f .claude/gh/gh.mk gate-traces`, then the gate canaries: one per configured target in
   `.claude/gh/canaries/`, written as `.claude/gh/skeleton.md` step 6 says against this
   repository's code (a domain file of the target layout, or the old code where the command
   only looks there), and `make -f .claude/gh/gh.mk gate-canary` (logs in
   `docs/build/adopt/canary-*.log`). With `GH_BASE` the commands check changed code only, so
   each canary is a change: the script stages it in its temporary worktree. The `junit`
   canary names one of the team's passing tests (`planned:`) and keeps it out of the run.
   - A gate that does not catch its canary, or a `coverage` / `mutate` / `arch` canary that
     broke for another reason (its `expect:` not in the output): fix the command in
     `commands.mk` or the canary and run again (`gate-plan` needs a full passing run against
     the current `commands.mk`);
     if it cannot be fixed with the approved tools, tell the owner with the log.
   - All green: the baseline. From here on a red gate is the change's doing.
   - Build mode `waves` planned: the merge configuration and a merge canary, as
     `.claude/gh/skeleton.md` steps 3 and 6 say, from the files the team's history shows
     changing together (`git log --name-only`), local only.
   - `gate-traces` hits in the team's own files are their words, not ours (an `owner` field, a
     `GH_TOKEN` of their CI): list each in `.claude/gh/traces-allow.txt` as
     `<path glob> <text of the line>`, so the check stays green on old code and catches ours.
   - Something red on the untouched code (failing tests, a broken build): **stop and tell the
     owner** with the log. The workflow does not start on a red baseline; the options are a
     bug lane fix first, or narrowing the command to the changed files (lint, types) with an ADR.
     Never skip or delete a failing test of the team.
   - A red `gh-selftest` is not the team's code and not a red baseline: it is handled as
     `.claude/gh/skeleton.md` step 5 says (a workflow defect, never a question to the owner).
4. **Architecture as-is and target** — `openspec/architecture.md` in two parts: **As is**
   (components, folders, the layers as they actually depend on each other, the known
   deviations from WORKFLOW.md section 2) and **Target** (where new code goes: the profile's
   layer table mapped onto this repository, e.g. a new `domain/` package beside the old
   modules). New code follows the target; touching an old module does not oblige rewriting it
   (rule 3, surgical changes); a move of old code is a change of its own. `openspec/security-model.md`
   from the approved design. Record the target in an ADR written for the team ("New modules
   follow the layered layout": what we decided and why, in their words); the line between old
   and new code for the quality bar is the workflow's business and goes in
   `.claude/gh/PROJECT.md` → *Domain notes*, not in an ADR.
5. **CI** — not touched. The repository's CI keeps running what it runs. Nothing of the
   workflow is committed, so there is no workflow CI.
6. **Release exclusions** — check `.claude/gh/PROJECT.md` → *Release exclusions*: the team's own
   files under `.claude/` stay as they are (`release_clean.py check` allows any excluded path
   unchanged since the base); add project-specific paths and the file size limit.
7. **The design's names against the linter** — so a rule clash surfaces now, not in build.
   Write a throwaway stub from `design.md`: every exception or error type, class, function
   and method it names, with the signatures as designed and empty bodies, plus one line per
   call the design plans that a linter or a rule pack may forbid (`random`, `subprocess`,
   `eval`, `pickle`, a raw SQL string, `print`). Give each stub the path its code will have,
   so per-folder settings apply: either the stack's stdin-filename option (`ruff check
   --stdin-filename src/sim/engine.py - < .scratch/design-names.py`) or a file in that folder
   deleted right after. Run the project's lint and type check (the repository's own commands, with its own config) on it and save the output
   to `docs/build/adopt/design-names.log`. Each finding is a **ruling** settled the way
   `/gh-build` → *Rulings* says, recorded in the change's `notes/rulings.md`: rename (and fix
   the name in `design.md`) when the name is not in the contract; one folder's rule exception →
   an ADR and its line in `.claude/gh/suppressions.txt`; a name in `api/openapi.yaml` → a
   question to the owner on the next card. No stub stays in the repository; the next
   card lists the rulings in one line.

Then `printf 'design:plan\n' > .claude/phase` and go on with part 2 of `/gh-design`. In the plan
review: one line "adopted: baseline green" with the log path, one line "gate canaries: N of N
caught", what the commands call, and the
line between old and new code. The first change's Quality decisions are about **changed
code** (say so in the *Why* column of the coverage and mutation rows). The review ends with one
line offering `/gh-tour`: a guided tour of the adopted codebase (read-only, any stage; it
builds on the *As is* part of `openspec/architecture.md` written in step 4).
