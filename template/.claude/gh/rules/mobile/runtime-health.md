# Rule pack: mobile runtime health

For mobile UI components. The mobile side of `.claude/gh/rules/web/runtime-health.md`: an app
that crashes or throws in the background fails the scenario, even when its screens look right.
Without E2E in the change, its tests are `n/a` with that reason.

## Rules
1. **The app log is collected while each E2E scenario runs**, with the tool the project's
   driver already has or the platform's own (`xcrun simctl spawn booted log stream` for an
   iOS simulator, `adb logcat` for an Android emulator), filtered to the app.
2. **A crash, an ANR or an uncaught exception fails the scenario**, also when the driver
   recovers and the steps pass.
3. **A failed or unexpected 4xx/5xx API call fails the scenario**, seen in the app log or the
   mock server's log.
4. **Expected errors are listed in the test with their reason**, as in the web pack; an
   expected error that does not happen fails the test.
5. The collected lines go to the scenario's evidence (`console` and `network` of
   `evidence.json`).

## Required tests
- `RT:mobile/runtime-health/no-crash` — every E2E scenario fails on a crash, an ANR or an
  uncaught exception in the app log.
- `RT:mobile/runtime-health/network-clean` — every E2E scenario fails on a failed or
  unexpected 4xx/5xx API call.

## Tooling
- The project's E2E driver and the platform log tools named above; no new tool.
- `.claude/gh/scripts/evidence_index.py check` reports unexpected errors from the evidence.

## Review checklist
- Log collection starts before the first step and stops after the last.
- Every expected error has a reason that matches the scenario.
