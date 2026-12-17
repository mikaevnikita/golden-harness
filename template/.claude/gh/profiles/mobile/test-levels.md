# Profile mobile: Test levels

| Level | Tested by | Threshold |
|---|---|---|
| unit | XCTest/Swift Testing, JUnit (+ Robolectric), Jest, `flutter test` on `domain` and `presentation` | `tests.coverage_domain`, `tests.mutation` (muter, PIT, Stryker, mutation_test) |
| component | view tests of single screens with faked ports: ViewInspector or XCUITest on a screen host, Compose UI tests, React Native Testing Library, Flutter widget tests; behaviour, queried by accessibility label or role | per test plan; scenario IDs apply |
| snapshot | swift-snapshot-testing, Paparazzi or Roborazzi, Flutter goldens; per screen, state, font scale and dark mode | baselines only after approval (below) |
| E2E | Maestro (the default), or Detox, XCUITest, Espresso, Patrol, on a simulator/emulator against the backend in Docker or a mock server | when `stages.autotests = yes`; scenario IDs apply |
| accessibility | the platform's accessibility audit in UI tests | no failures on key screens |
| performance | startup time, frame drops on lists, app size, memory | when `stages.load = yes` |
| property (optional) | invariants of domain code checked on generated inputs, with the stack's property library (e.g. SwiftCheck, Kotest property testing, fast-check); a new library needs the owner's approval | per test plan, when a spec states an invariant |

**Evidence per step.** An E2E test of a scenario takes a screenshot after each WHEN and THEN
step with the driver's own means (a screenshot command, test attachments, or `xcrun simctl io
booted screenshot` / `adb exec-out screencap`) and writes the same `$EVIDENCE_DIR/<scenario-id>/`
folder and `evidence.json` as web (`.claude/gh/profiles/web/test-levels.md`); the app log of the run
goes into its `console` and `network` lists (`.claude/gh/rules/mobile/runtime-health.md`).

**Maestro** is the main driver unless design chose another one. A flow is a YAML file per
scenario in the `autotests` paths (`appId` at the top, the scenario ID in a comment or a tag),
the commands after `---`. After each WHEN and THEN step the flow runs `takeScreenshot` with the
step's file name, e.g. `- takeScreenshot: 01-when-<what>`; Maestro writes the pictures into the
run's artifact folder (`maestro test --test-output-dir=<dir>`), and `--format junit` gives a
report. The app log is recorded beside the run by the `make autotests` recipe: `adb logcat` on Android and `xcrun simctl spawn booted log stream` on iOS, then a small
script copies the screenshots into `$EVIDENCE_DIR/<scenario-id>/` and writes `evidence.json`
with the crashes and errors found in the log. Another driver does the same with its own
screenshot command and the same log sources.

**Snapshot baselines are the exception to "every new test fails first"** (same rule as
`.claude/gh/profiles/web/test-levels.md`): recorded only after the owner approved the screen (the plan review's prototype or an interim demo),
then guarding against regressions; files under `__Snapshots__/`, `snapshots/`,
`src/test/snapshots/`, `goldens/` are written by the tool through `make`, and the path guard
does not count them as new tests.
