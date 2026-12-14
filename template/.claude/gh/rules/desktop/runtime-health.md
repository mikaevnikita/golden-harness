# Rule pack: desktop runtime health

For desktop UI components. The desktop side of `.claude/gh/rules/web/runtime-health.md`.
Web-tech shells (Electron, Tauri) apply the web pack to their renderer as well.
Without E2E in the change, its tests are `n/a` with that reason.

## Rules
1. **The app's stderr and its log file are collected while each E2E scenario runs**, for
   every process (main, renderer, helpers), through the project's E2E driver.
2. **A crash, an uncaught exception or an unhandled rejection in any process fails the
   scenario**, also when the window stays open.
3. **A failed or unexpected 4xx/5xx call to the backend or over IPC fails the scenario.**
4. **Expected errors are listed in the test with their reason**; an expected error that does
   not happen fails the test.
5. The collected lines go to the scenario's evidence (`console` and `network` of
   `evidence.json`).

## Required tests
- `RT:desktop/runtime-health/no-crash` — every E2E scenario fails on a crash or an uncaught
  exception in any process.
- `RT:desktop/runtime-health/calls-clean` — every E2E scenario fails on a failed or
  unexpected backend or IPC call.

## Tooling
- The project's E2E driver (for Electron, Playwright's `electronApplication` gives the
  process output and the renderer console); no new tool.
- `.claude/gh/scripts/evidence_index.py check` reports unexpected errors from the evidence.

## Review checklist
- Every process is covered, not only the window under test.
- Every expected error has a reason that matches the scenario.
