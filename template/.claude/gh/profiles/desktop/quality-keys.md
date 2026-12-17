# Profile desktop: Quality keys meaning

- `tests.scope`, `tests.coverage_*`, `tests.mutation`, `process.tdd_cycle`: as in WORKFLOW.md.
- `tests.integration`: the `platform` adapters on the real OS, run on all three CI runners.
- `stages.security`: the security step with `.claude/gh/rules/desktop/ipc-security.md` and
  `.claude/gh/rules/desktop/packaging-signing.md`.
- `stages.autotests`: **black-box E2E through the UI** of the built app on each target OS,
  through the driver design chose (see `test-levels.md`), written by `autotest-writer` from the
  specs. **On by default** for a change that touches this component (lanes bug and small: off; the
  owner turns it off at the start or the plan review or with `project.ui_autotests = off`).
- `stages.load`: **performance budgets**: startup time to the first usable window, memory at
  idle and with a large document, frame time while scrolling, installer size.
