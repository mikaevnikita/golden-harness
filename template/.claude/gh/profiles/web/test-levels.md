# Profile web: Test levels

| Level | Tested by | Threshold |
|---|---|---|
| unit | Vitest/Jest on `domain` and `state` (fake ports) | `tests.coverage_domain`, `tests.mutation` on `domain` |
| component | Testing Library (or Storybook interaction tests): behaviour, queries by role and label, never CSS selectors or test ids for things a user can name; the API faked at the port or with MSW | per test plan; scenario IDs apply |
| visual regression | screenshots per screen, state and breakpoint, compared to approved baselines | per test plan; baselines only after approval (below) |
| E2E | Playwright against the running app (and backend, or a contract mock server) | when `stages.autotests = yes`; scenario IDs apply |
| accessibility | axe on every screen and state (component or E2E) | no A/AA violations (`.claude/gh/rules/web/a11y.md`) |
| performance | bundle budgets, Lighthouse CI on key screens | when `stages.load = yes` |
| property (optional) | invariants of domain code checked on generated inputs, with the stack's property library (e.g. fast-check); a new library needs the owner's approval | per test plan, when a spec states an invariant |

Scenario IDs and `gate-trace` apply to component and E2E tests: the ID goes in the test name
(`it("… [cap/req/scn]")`) or a tag. Paths: component tests in the `tests` group of
`paths.ini`, E2E in the `autotests` group.

**Evidence per step.** An E2E test of a scenario wraps each WHEN and THEN in `test.step()` and
takes a screenshot after it; one shared fixture writes `$EVIDENCE_DIR/<scenario-id>/` (default
a folder the product already ignores, e.g. `test-results/evidence`): `01-when-<what>.png`,
`02-then-<what>.png`, … and `evidence.json` with the steps, the console and network errors it
saw, the axe result and the verdict (format: `.claude/gh/scripts/evidence_index.py`). Traces
are kept on failure (`trace: 'retain-on-failure'`). The same fixture fails the test on a
console error, an uncaught exception, a failed request or an unexpected 4xx/5xx
(`.claude/gh/rules/web/runtime-health.md`). In verify `check-autotests` points `EVIDENCE_DIR`
at the round folder and `ui-reviewer` reads the evidence there.

**Visual baselines are the exception to "every new test fails first".** A baseline is a
recorded picture, not an assertion written in advance. It is recorded only after the owner
approved the screen, either the prototype of the plan review or the screen shown at an interim demo. From then on
it guards against regressions. A baseline update is reviewed like a test change. Baseline
files (`__screenshots__/`, `*-snapshots/`, `__snapshots__/`, `*.snap`, `*.png` under the test
paths) are written by the test tool through `make`, and the path guard does not count them as
new tests.
