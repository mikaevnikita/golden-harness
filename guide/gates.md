# Machine gates

Every gate is a `make` target in `template/.claude/gh/gh.mk`, run as
`make -f .claude/gh/gh.mk <gate>`. The gates call the project's own commands from
`.claude/gh/commands.mk` (filled from `PROJECT.md` → *Commands*) and pass them the change's
quality decisions as `GH_*` variables. Sources: `template/.claude/gh/WORKFLOW.md` §3
(*Machine gates*), `template/.claude/gh/gh.mk`, `template/.claude/skills/gh-build/SKILL.md`,
`template/.claude/skills/gh-release/SKILL.md`.

Output goes to a log file; read its tail and the failing lines only (`WORKFLOW.md` rule 10):
`make -f .claude/gh/gh.mk gate-task > docs/build/<change>/gate-task-<task>.log 2>&1`.

The owner stops (the plan review, the optional contract and domain review, acceptance) and
the large lane's interim demo are described in the stage pages
(`guide/stages/`) and in `template/.claude/gh/owner-gate.md`.

## Overview

| Gate | When | Stage page |
|---|---|---|
| `gate-fast` | after every edit | build |
| `gate-red` | end of RED (`TASK=<id>`) | build |
| `gate-tamper` | inside gate-task and gate-verify | build, verify |
| `gate-quality` | inside gate-task and gate-verify; any time | design, build |
| `gate-contract` | design; inside gate-plan, gate-task, gate-verify | design, build |
| `gate-task` | end of a task, of a wave after its merge, or of build:code | build |
| `gate-plan` | end of design part 2, before the plan review and again after its comments | design |
| `gate-trace` | check-acceptance | verify |
| `gate-verify-fast` | verify in the small lane, or the fast verify at release | verify, release |
| `gate-guard` | start of a refactor (`/gh-fix`) or a chore (`/gh-chore`), no RED, in `build:red` | fix, chore |
| `gate-canary` | skeleton (T4s), adoption baseline; after `commands.mk` changes | design |
| `gate-traces` | skeleton, adoption, inside gate-release; any time | design, release |
| `gate-verify` | verify, by the orchestrator | verify |
| `gate-security` | build:review, when security is approved | build |
| `gate-review` | build:review, after the reviewers hand back | build |
| `gate-living` | inside gate-release; any time | release |
| `gate-release` | release, before the squash | release |
| `gate-autotests`, `gate-loadtests`, `gate-securitytests` | verify, by the check agents | verify |
| `gh-selftest` | skeleton (T4s); CI of this repository | design |

## Each gate

### gate-fast
- **Checks:** unit tests of the affected code (`test-fast`). In a wave, only the agent's task
  files (`GH_FILES`).
- **Typical red:** the new code breaks a test; in RED, the expected failing tests.
- **What to do:** the implementer fixes the code. Tests are never changed to pass.

### gate-red
- **Checks:** the tests run into `docs/build/<change>/red-<task>.log`. Passes only when the run
  failed with failing tests named in the log; a crash or a compile error is not a pass. Output
  it cannot read passes with a note. Then it seals the tests in `tests.seal.json`.
- **Typical red:** the tests pass before the code exists (they test nothing new); a compile
  error or an import error instead of an assertion failure.
- **What to do:** `test-writer` makes each test fail on an assertion or on the scaffold stub.

### gate-tamper
- **Checks:** the change's diff against its base (`docs/build/<change>/base.txt`): no skipped,
  deleted or weakened test; no removed assertion; no `|| true`, `exit 0` or
  `continue-on-error` in build or CI files; no lowered threshold; no new lint or type ignore;
  no sealed test changed outside RED or the test fix.
- **Typical red:** an assertion made weaker; a test edited in GREEN; a suppression added.
- **What to do:** undo the change. A test that is really wrong goes through the test-fix path
  (`.claude/test-fix`, `test-writer`, `tamper_check.py seal`). A finding the change really
  needs (a test the plan drops after T14) is a ruling:
  `tamper_check.py allow --id <id> --reason …`, listed on the acceptance card.

### gate-quality
- **Checks:** `defaults.ini` and the change's *Quality decisions* parse and every value is
  allowed; every lane keeps the irremovable minimum and the change names a known lane;
  `stages.security = yes` while a fintech or crypto pack is on; the agents' models match
  `[models]` (`gh_models.py check`). Values looser than the project default are printed as
  notes.
- **Typical red:** a hand-edited `defaults.ini`; security off with a fintech pack; an agent
  file edited by hand.
- **What to do:** set values only with `gh_quality.py set` and `gh_models.py`; run
  `gh_models.py apply`.

### gate-contract
- **Checks:** every contract file in `api/` (OpenAPI, AsyncAPI, message schemas, `.proto`, ABI) is valid and passes its linter (`contract` target); skipped while `api/` holds none.
- **Typical red:** a schema error; a linter rule.
- **What to do:** fix the contract in design. In build the contract is closed: go back (T14).

### gate-task
- **Checks:** gate-quality, gate-contract, gate-tamper; then lint, types, architecture, all
  tests, coverage per layer, incremental domain mutation (unless `mutation = 0`),
  `openspec validate <change> --strict`. Lint, types, arch, tests and mutation run at the
  same time (`make -j`), each into its own log, printed in a fixed order. Targets in
  `GH_SERIAL` of `commands.mk` run alone after them; `GH_PARALLEL=no` turns this off.
- **Typical red:** a lint or type rule; a layer import the architecture tool refuses;
  coverage or mutation below the threshold; a failing test.
- **What to do:** the finding goes back to the agent of the step. A lint clash is a ruling
  (rename, or a per-folder exception with an ADR and a `suppressions.txt` line). Missing
  coverage gets technical tests from `test-writer`; the threshold is never lowered. After two
  red runs by the implementer's fault, one rerun on the escalation model.

### gate-plan
- **Checks:** scenarios and criteria match both ways, `acceptance.md` has a filled
  `## Out of scope` (`trace_check.py criteria`); every mandatory check has a `test-plan.md` row with its
  scenario (`trace_check.py checks`); every scenario has a row and a task; no unknown
  scenario or check is cited; `plan.md` and `tasks.md` list the same tasks; every task has a
  `Demo:` line; the tasks form waves (no unknown blocker, no cycle; in waves mode every task
  names `Files:`); the *Quality decisions* table is complete; the owner's yes or no on
  security tests is recorded when the `llm` kit or an `llm-app/` pack is on; every `RT:`
  required test names its test or is `n/a` with a reason (`trace_check.py required`); the
  contract lints; the last full `gate-canary` run ended in PASS and recorded the hash of the
  current `commands.mk` (`gate_canary.py --check`; passes when no canary and no required gate
  is configured). Last, `review.md`, once assembled, has its sections in order, holds no API
  contract or domain model section, and is not older than its sources (`trace_check.py
  review`).
- **Typical red:** a mandatory check without a row; a task without `Demo:`; a dependency cycle;
  a missing `RT:` row after a pack was enabled; `commands.mk changed since the last canary run`;
  `review.md` older than `plan.md` after a comment was applied.
- **What to do:** `planner` fixes the plan before the plan review; a stale `review.md` is
  assembled again from the sources; a canary line means
  `make -f .claude/gh/gh.mk gate-canary` (full, no `GATES`) and fixing what it reports.

### spec_lint.py (advisory)
- **Checks:** at the end of shape, with the other machine checks, vague words in the delta specs' requirements and scenarios
  (word lists per language in `.claude/gh/spec-lint/`) and scenarios of one requirement with
  the same GIVEN/WHEN but a different THEN.
- **Never red:** it only warns; a clear fix goes into the specs, else one line and the log
  path go into the plan review.
- **What to do:** replace the vague word with a number or a rule; merge or fix contradicting
  scenarios.

### gate-trace
- **Checks:** every scenario of the change has a test with its ID; every ID in tests exists;
  no test carries an `RT:` ID; every test the plan names for a required test exists; every
  row of the test plan's `## Tests` names its test (`<path>::<test name>`) and that test
  exists.
- **Typical red:** a test without its scenario marker; a renamed scenario; a plan row whose
  test was written under another name.
- **What to do:** a verify finding; the fix goes through `/gh-fix` (test defect → its writer).

### gate-traces
- **Checks:** no workflow word in the product's files (`product_traces.py`): `.claude`,
  `GH_*`, `RT:`, gate names, "owner", "rule pack", and the like.
- **Typical red:** a comment that names the plan or a gate; a `GH_*` variable in the product's
  Makefile.
- **What to do:** reword it; keep thresholds in `.claude/gh/commands.mk`. A false positive goes
  in `.claude/gh/traces-allow.txt`.

### gate-verify
- **Checks:** gate-tamper, gate-task with the full domain mutation instead of the incremental
  one (unless 0), and every task `[x]`. Then every test the plan names (rows and `RT:` lines
  in the `tests` group) ran and passed: the `test` target writes JUnit XML into
  `GH_JUNIT_DIR` (`docs/build/<change>/junit/test`), and `trace_check.py results` finds each
  planned test there. A test that is absent from the report, skipped, failed or errored fails
  it. No report fails too, unless the owner accepted at the plan review that the stack cannot write one
  (`test-plan.md` → `## Test results`: `- none: <reason>`): then it prints `NOT CHECKED` and
  the cards say "not checked". `gate-autotests` and `gate-securitytests` run the same check
  for their groups. Writes `quality.log` in the verify round.
- **How a test is found in the report:** by name, ignoring parameters (`[eur]`, `(int)`, data
  sets) and the nesting a runner puts in front (`suite › name`, `Class.method`,
  `mod::tests::name`); then by file: a `file` attribute or a path-like class or suite name,
  else the file's name in the class name, else its folder as the Go package. A case tied to no
  file, or to another file, does not count (rule and tests in `junit_report.py`).
- **Typical red:** a surviving mutant in untouched domain code; a task left open; a planned
  test deselected, skipped or renamed.
- **What to do:** a verify finding `V-N-k`; `/gh-fix`.

### gate-verify-fast
- **Checks:** gate-quality, gate-tamper, every task `[x]` (`trace_check.py done`), every
  scenario has a test with its ID (`trace_check.py tests`); then a fresh `test` run and
  `trace_check.py results` on its JUnit reports: every planned test of the `tests` group ran
  and passed.
- **Typical red:** a planned test missing from the report or skipped; an unchecked task.
- **What to do:** as for gate-verify; a finding starts an automatic fix round.

### gate-guard
- **Checks:** the guard tests of a refactor, named in the plan as `<path>::<test name>` and
  passed in `GH_FILES`, run into `docs/build/<change>/guard.log` and pass before the change
  (`tamper_check.py guard`, record `guard.json`). Then they are sealed as RED would seal them,
  so `gate-tamper` fails on any later change to them.
- **Typical red:** a guard test that already fails, or one the plan names that does not exist.
- **What to do:** fix the plan's guard rows, or turn the change into a bug fix (a failing
  guard test is a defect, not a refactor).
- **Chore:** `GUARD_CHECKS="build lint"` runs those targets first, into the same log; a docs
  change no test covers adds `GUARD_TESTS=no` and is guarded by the checks alone. A failing
  check fails the guard: the chore does not start from red.

### gate-security
- **Checks:** the latest `security-<n>.md` has, for every candidate, the fp-check parts: route,
  verdict, sections, devil's-advocate answers, six gates, the 13-item checklist; severity,
  location and fix for a true positive; depth deep while a fintech or crypto pack is on
  (`security_check.py`).
- **Typical red:** a candidate without a verdict; standard depth with a fintech pack; an
  approved kit not named in the coverage (`PROJECT.md` → *Security kits*).
- **What to do:** complete the verification of that candidate in the report.

### gate-review
- **Checks:** every finding of `review-<n>.md`, `ui-review-<n>.md` and
  `security-auditor-<n>.md` has a severity, `file:line`, a verbatim quote, why and the fix
  (`review_check.py`). A must-fix whose quote is not at its line (±3) or in the diff, or a UI
  finding without its screenshot, is listed as **unproven** and does not block. Every finding
  goes to `review-ledger.jsonl` with its outcome. Defects the base already had are list items
  under the report's `## Pre-existing`: counted, shown on the acceptance card as follow-ups, never
  blocking and never in the ledger. Fails only on a report it cannot read (a finding block
  under `## Pre-existing` included).
- **Typical red:** a malformed report.
- **What to do:** rerun the reviewer for that report. Record outcomes with
  `review_check.py outcome … fixed|rejected|wontfix`.

### gate-canary
- **Checks:** each configured gate catches a known violation. The canaries in
  `.claude/gh/canaries/` (one per gate, written by `skeleton-builder`: an unused import for
  lint, a type error for types, a forbidden import for arch, a failing assertion for test, an
  uncovered domain branch for coverage, a surviving mutant for mutate, an invalid contract,
  a planned test kept out of the run for junit)
  are applied one by one in a temporary `git worktree` of HEAD plus the uncommitted work, never
  in the working tree. With the canary the gate's target must fail; on the clean tree it must
  pass (`gate_canary.py`). A coverage, mutate or arch canary carries `expect: <regex>`, the
  tool's message for its rule, which must appear in the target's output. The junit canary
  names a passing test (`planned:`): the clean run's JUnit report must show it passed, the
  run with the canary in must not. Skipped with a note: `mutation = 0`, stages that are off, stub
  targets, targets an ADR declares unused (the note names the ADR). Logs `canary-*.log` in `docs/build/skeleton/` (adoption: `docs/build/adopt/`).
  With build mode waves, an optional merge canary (`merge-<what>.patch`: two diffs of the same
  files, separated by `=== second change ===`) is committed side by side and merged the way
  a wave is merged; it must leave no conflict.
- **Typical red:** `does NOT catch` (a linter pointed at the wrong folder, a threshold that
  never reaches the tool, an architecture contract with no layers); `missing` (a configured
  gate without a canary); `broken` (the patch no longer applies after the code moved, or a
  coverage, mutate or arch canary without `expect:`); `broke for another reason` (the target
  failed, but not with the `expect:` message: the canary broke the build, not the rule);
  `does NOT merge` (the merge configuration misses a file: give it a `merge=` attribute or a
  `gh-regen=<target>`).
- **What to do:** fix the command in `commands.mk` in `design:skeleton`, or rewrite the
  canary; what the approved tools cannot fix goes to the owner. It runs once per skeleton or
  adoption and again after `commands.mk` changes (`GATES="lint types"` for some while fixing;
  `gate-plan` needs a full run against the current `commands.mk`), never per task.

### gate-living
- **Checks:** over the whole repository, every scenario of `openspec/specs/` (with the change's
  delta) has a test with its ID and no test carries a gone ID (`trace_check.py living`); every
  ADR with `Status:` has a known status, a `superseded by` that exists and, when accepted,
  `Covers:` paths that exist (`adr_check.py`). Warnings only; `STRICT=1` fails on any. Its two
  summary lines go on the acceptance card.
- **Typical warning:** an old scenario without a test; an ADR that covers a moved path.
- **What to do:** name it on the acceptance card; fix it in this or a later change.

### gate-release
- **Checks:** gate-traces, gate-living (warnings), then `release_clean.py verify` on the
  change's branch against the merge-base: no workflow file tracked or left unignored, no
  secret, no oversize file, no workflow word in a changed file; then the tracked files, copied
  clean, pass build, lint, types, arch, test and `openspec validate --all --strict`, one by one (the last is skipped when the
  clean copy has no specs and no changes).
  Mutation, autotests and load are not rerun.
- **Typical red and fix** (`skills/gh-release/SKILL.md`): a tracked workflow file →
  `git rm --cached` and `.git/info/exclude`; a workflow word → reword, or
  `traces-allow.txt`; a secret → remove it; the clean copy fails → something in the product
  depends on a workflow file.

### gate-autotests, gate-loadtests, gate-securitytests
- **Checks:** run the project's `autotests`, `loadtests` or `securitytests` target in its own
  Docker Compose project (default `gh-<repo>-autotests` and so on, so they can run in
  parallel). Always torn down after, pass or fail: logs to `$GH_COMPOSE_LOGS` first when set,
  then `docker compose -p <name> down -v --remove-orphans`.
- **Typical red:** a scenario fails; the service does not start; a threshold of the perf
  requirements is missed; a prompt-injection test leaks a canary.
- **What to do:** the check agent reports by scenario ID; the fix is a verify finding.

### gh-selftest
- **Checks:** the unit tests of the workflow's own hooks and scripts
  (`.claude/hooks/test_*.py`, `.claude/gh/scripts/test_*.py`).
- **Typical red:** a local change to a hook or script.
- **What to do:** fix the script; run it again after changing `guard_paths.py`.
