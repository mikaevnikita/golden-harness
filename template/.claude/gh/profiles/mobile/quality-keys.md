# Profile mobile: Quality keys meaning

- `tests.scope`, `tests.coverage_*`, `tests.mutation`, `process.tdd_cycle`: as in `.claude/gh/profiles/web/quality-keys.md`,
  with the mobile tools of `test-levels.md`.
- `tests.integration`: the local database and the generated client against a real backend in
  Docker (or a contract mock server), on the JVM or a simulator.
- `stages.security`: the security step with `.claude/gh/rules/mobile/security.md` and
  `.claude/gh/rules/mobile/secure-storage.md`; MobSF static scan.
- `stages.autotests`: **black-box E2E through the UI** on a simulator/emulator (Maestro by
  default; Detox, XCUITest, Espresso, Patrol), written by `autotest-writer` from the specs.
  **On by default** for a change that touches this component (lanes bug and small: off; the owner
  turns it off at the start or the plan review or with `project.ui_autotests = off`).
- `stages.load`: **performance budgets**: cold start time, frame time on the key lists
  (no janky frames above the budget), app download size, memory; measured with XCTest metrics
  / Macrobenchmark / Flutter DevTools on a reference device or emulator.
