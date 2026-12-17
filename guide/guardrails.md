# Guardrails

What stops an agent from skipping a step, faking a green run or leaking the workflow into the
product. Moved from `REFERENCE.md` (*Guardrails*). Sources:
`template/.claude/hooks/guard_paths.py`, `template/.claude/hooks/done_gate.py`,
`template/.claude/gh/scripts/tamper_check.py`, `template/.claude/gh/WORKFLOW.md` §3 and `template/.claude/gh/workflow/state.md`.
The gates named here are described in [gates.md](gates.md).

- **Stages and the path guard.** `.claude/phase` holds the stage, and `guard_paths.py` allows
  only that stage's paths. The stack's paths (code, build files, tests, autotests, load tests)
  come from `.claude/gh/paths.ini`, so any language works. Examples:
  - in `build:red`, only the `tests` globs (also `*_test.go` next to the code);
  - in `build:green`, code, but not tests, the contract or protected interfaces;
  - review and security write only reports (both in `build:review`, side by side);
  - in `design`, only `skeleton-builder` writes the skeleton's paths (built ahead once the
    stack is chosen); in `verify`, the release drafts go to `docs/release/<change>/drafts/`.

  `openspec/specs/` and the archive change only through `openspec archive`. `.claude/gh/vendor/` and the
  state files are never edited by tools. The guard also reads what is written: it refuses
  skip markers in tests, lint, type, coverage, mutation and security-scanner suppressions
  (`noqa`, `biome-ignore`, `pragma: no cover`, `nosemgrep`, `gitleaks:allow`,
  `Stryker disable`, `pragma: no mutate`, …; unless listed in `.claude/gh/suppressions.txt`; each line cites an ADR, and the lines a change
  adds are listed in its plan review and on its acceptance card by `suppressions_diff.py`, against a copy taken when
  the change starts), linter and CI config outside the init and skeleton steps (a chore
  lets the implementer change them, and the docs, in `build:green`), more than one new test
  per write with `tdd_cycle = test`, and shell commands that bypass git hooks
  (`--no-verify`). In build files (Makefile, `*.mk`, `package.json`, `pyproject.toml`, CI
  files, …) it refuses an ignored failure (`|| true`, `exit 0`, `continue-on-error`,
  `set +e`; clean-up such as `rm -rf build || true` passes), a stubbed test script, excluded
  tests, a lowered coverage or mutation threshold and weaker type or lint settings. Known gap:
  two separate writes of one test each pass the one-test rule; review catches the rest.
- **Fail closed, and your unlock.** An error inside the guard (a malformed `paths.ini`, a
  broken script) blocks the call with exit code 2 and says what broke, in which file, and how
  to unlock; the hook settings add `"timeout"` and `"onFailure": "block"` so a crash or a
  timeout blocks too ([hooks](https://code.claude.com/docs/en/hooks)). A static second lock,
  `permissions.deny` in the settings (`Edit(/.claude/hooks/**)`, `Edit(/.claude/gh/scripts/**)`,
  `Edit(/.claude/gh/vendor/**)`, `Edit(/.claude/settings.json)`,
  `Edit(/.claude/settings.local.json)`; an `Edit` rule covers every built-in file-editing tool,
  [permissions](https://code.claude.com/docs/en/permissions)), holds even if a hook does not
  run; the workflow's own Python scripts still write there. When you ask for it in your own
  words, the main session runs `python3 -I .claude/gh/scripts/gh_guard.py unlock --paths
  <globs> --reason "<your words>"`: it records who, when, why, the paths and the stage in
  `.claude/guard-unlock.json` (closed to tools; a hand-made one is reverted), lifts the deny
  rules the paths touch (settings reload live), and lets those paths through, also for the
  main session in build. `--paths '*'` is for a broken guard. It closes on a stage change or
  with `gh_guard.py lock`, which puts the deny rules back; `status` shows it, the session start
  prints it first and the acceptance card names it. A subagent's `gh_guard.py unlock|lock` is refused.
  The installer merges the deny rules into your settings beside your own and removes only them
  on uninstall.
- **Subagents spawn no agents.** Every agent file has `disallowedTools: Agent`
  ([sub-agents](https://code.claude.com/docs/en/sub-agents)); `tools/harness_lint.py` fails on
  an agent without it or with `Agent`/`Task` in its `tools`.
- **Shell writes and the amend window.** After every shell command the guard compares the
  stage files and the change's documents with a snapshot taken before it and reverts a stage
  written back into shape or design by hand, or a document changed by `sed -i`, `python3 -`
  or a heredoc in build and verify. In build and verify, in every build mode, it also compares
  the stack files (code, build files, tests) through git and puts back what the one who ran
  the command may not write: the main session's `sed -i` on code, an implementer's change or
  `rm` of a test. Not compared: without git, files git ignores, build output, and while
  another subagent runs. A document fix a ruling needs during build goes through
  `gh_phase.py amend design|spec --files … --reason …`: it opens only the named files, logs the
  ruling and `amend done` returns to the stage; going back with your approval (T14, T15) is
  `gh_phase.py set <stage> --reason …`.
- **The agent cannot fake green.** `test-writer` ends RED with `gate-red`, which passes only
  when the test run failed with failing tests named in the log, and **seals** the tests
  (a hash per test file). A refactor has no RED: `gate-guard` runs the guard tests the plan
  names, passes only when they pass before the change, and seals them the same way.
  `gate-tamper` (inside `gate-task`, `gate-verify` and `gate-verify-fast`) reads the
  change's diff against its base (recorded when build starts) and fails on a skipped,
  deleted or weakened test, a removed assertion, an ignored failure in build or CI files, a
  lowered threshold, a new lint or type ignore, or a sealed test changed outside RED or the
  test-fix path. A finding the change really needs is accepted by a ruling
  (`tamper_check.py allow`), listed on the acceptance card.
- **Proof, not claims.** Agents end with a status (`DONE`, `DONE_WITH_CONCERNS`,
  `NEEDS_CONTEXT`, `BLOCKED`) and pair each claim with its proof; every new test must fail
  first; review rejects tautological tests and code no test asks for. Small calls the agent
  made on its own are listed as **rulings** (`notes/rulings.md`) in the plan review (*Decided for you*) and on the acceptance card.
- **Done gate.** An agent cannot finish with code or tests changed after its last test run.
  `.claude/hooks/done_gate.py` notes each Edit/Write to a `code` or `tests` path
  (`paths.ini`) per agent, and clears it when a test command passes: `make … gate-fast`,
  `gate-task`, `gate-verify`, `gate-release`, `test`, `test-fast`, the project's test command or a common
  runner (pytest, npm test, go test, …); in `build:red` a failing run counts too. A command
  that hides the exit code (`| tail`, `|| true`, `; …`) does not count. On Stop or
  SubagentStop it sends the agent back once or twice to run the tests; after two reminders it
  lets the agent stop and writes a line to `docs/build/<change>/done-gate.md` for you.
  Reviewers and checkers are never held, nothing happens without an active change, and
  edits made through the shell are not tracked.
- **Traceability.** Every scenario has an ID `<capability>/<requirement>/<scenario>`.
  - `make -f .claude/gh/gh.mk gate-plan`: each ID has a test-plan row and a task.
  - `make -f .claude/gh/gh.mk gate-trace`: each ID has a test carrying it, and tests carry no unknown IDs.
  - `make -f .claude/gh/gh.mk gate-traces`: no workflow word (`.claude`, `GH_*`, `RT:`, gate
    names, "owner") in the product's files; the product's `Makefile` and configs stay free of
    the workflow, whose thresholds and switches live only in `.claude/gh/commands.mk`.
  - `make -f .claude/gh/gh.mk gate-living` (inside `gate-release`): over all living specs, not
    only the change, every scenario still has a test carrying its ID and no test carries a gone
    ID; ADRs with a `Status:` line have a valid status, a `superseded by` that names an existing
    ADR and, when accepted, `Covers:` paths that exist. Warnings only (one line on the
    acceptance card); `STRICT=1` makes them fail.
- **Quality bar.**
  - Thresholds from the change's Quality decisions: domain coverage (built-in 100 % line and
    branch), mutation score on the domain (built-in 60 %, 0 = off), coverage of the other
    layers (built-in off).
  - Lint, types and architecture contracts are clean.
- **Clean PR.** `/gh-shape` cuts one branch per change from the base, named by the team's
  pattern `project.branch` (asked by `/gh-setup`, `feature/<change>` when unset); the whole
  change happens on it. Everything of the workflow is in `.git/info/exclude`, so commits hold
  only product files. Before acceptance `make -f .claude/gh/gh.mk gate-release` (`release_clean.py`)
  checks the branch against its base — no workflow files, secrets, large files or workflow words
  — and proves the project builds and passes its tests without the workflow (mutation,
  autotests and load ran in verify on the same code and are not rerun); then `/gh-release`
  squashes the branch into one commit, which you review at acceptance. Push and PR come after.
- **New dependencies** need your explicit "yes" and a row in *Approved stack*.

