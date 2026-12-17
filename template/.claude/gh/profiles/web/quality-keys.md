# Profile web: Quality keys meaning

- `tests.scope`: `domain` = unit tests of `domain` and `state`; `all` = also of every
  component (component tests count as unit tests here).
- `tests.integration`: the `platform` adapters against the real dependency: the generated
  client against the backend running in Docker (or a contract mock server such as Prism),
  storage, the flag provider.
- `tests.coverage_domain` / `tests.mutation`: on `domain` (and `state` if design says so);
  Stryker for mutation.
- `tests.coverage_other`: the rest, components included.
- `stages.security`: the security step with `.claude/gh/rules/web/web-security.md` as the checklist.
- `stages.autotests`: **black-box E2E through the UI** (Playwright) against the running app,
  written by `autotest-writer` from the specs, with axe checks on the screens it visits.
  **On by default** for a change that touches this component (lanes bug and small: off; the owner
  turns it off at the start or the plan review or with `project.ui_autotests = off`). The tests are Playwright code
  written before the code they check; a model browsing the app is not the test, and
  Playwright's healer agent (it rewrites failing tests by itself) is not used: a failing test
  is fixed in the code, or by `autotest-writer` after a test-defect finding.
- `stages.load`: **performance budgets**: bundle size per route, Core Web Vitals in Lighthouse
  CI on the key screens (`loadtest-writer` writes the budget checks;
  `.claude/gh/rules/web/performance.md`).
- `process.tdd_cycle`: as in WORKFLOW.md.
