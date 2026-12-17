## Tests

<!-- Built from acceptance.md: one row per test. Every mandatory check ([x] AC-n.k) has a row
     naming it and its scenario (gate-plan); the builder's technical checks are rows marked
     `tech`. Lowest level that proves the check; higher only with a reason. Optional level
     `property` for an invariant of domain code: many generated inputs, the invariant checked on
     each, with the stack's approved property library, beside the example rows. -->

| Check | Scenario ID | Level | What is checked | Why this level |
|---|---|---|---|---|
| AC-1.1 | `<capability>/<requirement>/<scenario>` | domain | | |
| tech | `<capability>/<requirement>/<scenario>` | domain | | |

### Mandatory groups
<!-- From WORKFLOW.md section 3 and the enabled rule packs, mapped to rows above. -->

## Required tests

<!-- One line per required test ID of the enabled rule packs, naming the test that proves it
     (as it will be called; a scenario ID when that scenario's tests prove it), or n/a with a
     reason. The ID stays here: the test code never carries it.
- `RT:common/observability/request-id` → `tests/api/test_logging.py::test_log_lines_carry_the_request_id` (interface)
- `RT:common/feature-flags/flag-off` — n/a: this change adds no flag
-->

## Quality decisions

<!-- All nine keys, decided at G2 before any code. Start from the project defaults
     (`python3 .claude/gh/scripts/gh_quality.py table`); the first change sets them. A value looser than
     the project default is named on the G2 card and its reason is written here. -->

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

## Status
<!-- Lane S only: accepted by owner, <date>, G2s. Other lanes record G2 in plan.md. -->
