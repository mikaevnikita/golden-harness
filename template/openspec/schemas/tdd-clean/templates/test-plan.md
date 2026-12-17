## Tests

<!-- Built from acceptance.md: one row per test. Every mandatory check ([x] AC-n.k) has a row
     naming it and its scenario (gate-plan); the builder's technical checks are rows marked
     `tech`. Lowest level that proves the check; higher only with a reason. Test: the test as it
     will be called, `<path>::<test name>` (gate-trace: it exists; gate-verify: it ran and
     passed in the test report). Optional level `property` for an invariant of domain code:
     many generated inputs, the invariant checked on each, with the stack's approved property
     library, beside the example rows. -->

| Check | Scenario ID | Test | Level | What is checked | Why this level |
|---|---|---|---|---|---|
| AC-1.1 | `<capability>/<requirement>/<scenario>` | `tests/domain/test_limit.py::test_rejects_a_payment_over_the_limit` | domain | | |
| tech | `<capability>/<requirement>/<scenario>` | `tests/domain/test_limit.py::test_accepts_a_payment_at_the_limit` | domain | | |

### Mandatory groups
<!-- From WORKFLOW.md section 3 and the enabled rule packs, mapped to rows above. -->

## Required tests

<!-- One line per required test ID of the enabled rule packs, naming the test that proves it
     (as it will be called; a scenario ID when that scenario's tests prove it), or n/a with a
     reason. The ID stays here: the test code never carries it.
- `RT:common/observability/request-id` → `tests/api/test_logging.py::test_log_lines_carry_the_request_id` (interface)
- `RT:common/feature-flags/flag-off` — n/a: this change adds no flag
-->

## Test results

<!-- Leave empty: the test runs write JUnit XML reports and gate-verify (and gate-autotests,
     gate-securitytests) checks that every test named above ran and passed. Only when the
     stack cannot write a report, the owner accepts that at the plan review with one line, and the cards
     then say "not checked" for it:
- none: <why the stack writes no test report>
-->

## Quality decisions

<!-- All nine keys, decided at the plan review before any code. Start from the project
     defaults and the start screen's choices (proposal.md `## Setup`; `python3
     .claude/gh/scripts/gh_quality.py table`); the first change sets the defaults. A value looser
     than the project default is named in the plan review and its reason is written here. -->

| Key | Value | Why |
|---|---|---|
| process.tdd_cycle | task | |
| tests.scope | domain | |
| tests.coverage_domain | 100 | |
| tests.coverage_other | 0 | |
| tests.mutation | 60 | |
| tests.integration | yes | |
| stages.security | yes | |
| stages.autotests | yes | |
| stages.load | no | |

## Build mode

<!-- iteratively (one task through RED → GREEN → gate at a time), at-once (RED all, GREEN all,
one gate), or waves (tasks in parallel waves from `trace_check.py waves`; every task needs
`Files:` in tasks.md). The lane's `build_mode` is the starting recommendation. -->

## Kind

<!-- Bug lane only: bug, perf or refactor. A refactor has no RED: its guard tests are the
     existing tests that cover the touched code, listed here as `<path>::<test name>`. They must
     pass before the change (`gate-guard` seals them) and stay green and unchanged. -->

## Status
<!-- Bug lane only: accepted by owner, <date>, plan review. Other lanes record it in plan.md. -->
