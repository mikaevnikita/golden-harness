# Profile desktop: Test levels

| Level | Tested by | Threshold |
|---|---|---|
| unit | the language's runner on `domain` and `presentation` | `tests.coverage_domain`, `tests.mutation` |
| component | view tests with faked ports (Testing Library for web-tech UIs, toolkit test helpers) | per test plan; scenario IDs apply |
| visual regression | screenshots per window and state, per OS where rendering differs | baselines only after approval (as in `.claude/gh/profiles/web/test-levels.md`) |
| integration | file system, settings, updater, IPC against the real OS on each CI runner | when `tests.integration = yes` |
| E2E | the packaged app driven by Playwright / WebdriverIO / Appium / XCUITest | when `stages.autotests = yes`; scenario IDs apply |
| install smoke | each package installs, starts and shows its first window on a clean runner | every release |
| property (optional) | invariants of domain code checked on generated inputs, with the stack's property library (e.g. fast-check, FsCheck, jqwik, proptest); a new library needs the owner's approval | per test plan, when a spec states an invariant |

**Evidence per step.** An E2E test of a scenario takes a screenshot after each WHEN and THEN
step through the project's driver and writes the same `$EVIDENCE_DIR/<scenario-id>/` folder and
`evidence.json` as web (`.claude/gh/profiles/web/test-levels.md`); the process output of the run goes
into its `console` and `network` lists (`.claude/gh/rules/desktop/runtime-health.md`).
