# Profile: mobile

An iOS and/or Android app, native or cross-platform.

## When
- The component ships to the App Store or Google Play (or enterprise distribution).
- It talks to a `backend` component only through `api/openapi.yaml`, with a generated client.
- **Old app versions stay in the field for months.** Every API change must keep the supported
  older versions working (`.claude/gh/rules/mobile/offline-sync.md` rule 7). A breaking change needs a
  forced-update path first.

## Architecture
Dependencies point inwards: `ui → presentation → domain`; `data` and `platform` implement
ports declared inside.

| Layer | Contains | May import |
|---|---|---|
| `domain` | pure business rules: value objects, validation, calculations | stdlib only |
| `presentation` | view models / presenters / stores per screen, the ports (repositories, clock, flags) | `domain` |
| `ui` | views and screens (SwiftUI/UIKit, Compose/Views, RN components, Flutter widgets), navigation | `presentation`, the design system |
| `data` / `platform` | the generated API client, local database, secure storage, push, permissions, analytics, crash reporting | inner layers, approved libs |

Rules: no network or storage calls from views; one navigation graph; the design system's
tokens only. Modules per feature where the build allows (Swift packages, Gradle modules); the
architecture tool (Konsist / ArchUnit for Android, Swift package dependencies, import-linter
for Dart `import_lint`) checks the table.

## Stack slices
Round 1 is **native or cross-platform**, then language: native (Swift for iOS, Kotlin for
Android, two codebases) vs cross-platform (React Native with TypeScript, Flutter with Dart,
Kotlin Multiplatform with shared logic). Then, in this order:
1. UI toolkit (SwiftUI / UIKit; Jetpack Compose / Views; RN with Expo or bare; Flutter);
2. minimum OS versions (iOS, Android API level) and supported devices (phone, tablet);
3. architecture pattern and state (MVVM, TCA, MVI, Redux/Zustand, Riverpod/Bloc);
4. navigation and deep links / universal links / app links;
5. networking and the client generated from `api/openapi.yaml` (openapi-generator,
   swift-openapi-generator, orval for RN);
6. offline and sync: local database (SwiftData/Core Data/GRDB, Room, SQLDelight, WatermelonDB,
   Drift) and the sync approach;
7. secure storage (Keychain, Keystore/EncryptedSharedPreferences, `expo-secure-store`,
   `flutter_secure_storage`);
8. permissions handling and the app lifecycle (background tasks, state restoration);
9. push notifications (APNs, FCM, a provider);
10. i18n and accessibility;
11. test runner and unit tests (XCTest/Swift Testing, JUnit + Robolectric, Jest, `flutter
    test`);
12. UI/E2E tests (XCUITest, Espresso/Compose test, Maestro, Detox, `integration_test`/Patrol);
13. snapshot tests (swift-snapshot-testing, Paparazzi, Roborazzi, golden tests in Flutter);
14. lint, format, types (SwiftLint/SwiftFormat, ktlint/detekt, ESLint+tsc, `dart analyze`),
    architecture checks, dependency audit;
15. crash reporting and analytics (Crashlytics, Sentry, Bugsnag; none);
16. feature flags and remote config (Firebase Remote Config, OpenFeature, LaunchDarkly);
17. build, signing and store release (Xcode Cloud, fastlane, Gradle Play Publisher, EAS);
18. CI runners (macOS for iOS).

## Shape additions
The same UI additions as `web.md` → *Shape additions*: user flows, the screen list, every
screen's states (normal, empty, loading, error, no access, **offline**), low-fi HTML wireframes
in `notes/wireframes/` at a phone size, shown at the plan review. Plus questions about behaviour:
- what works offline and what the user sees;
- which permissions the feature needs and what happens when refused;
- notifications: when, what they say, where a tap leads;
- which old app versions must keep working (the support window);
- deep links into the new screens.

## Design topics
Design part 1, topic 4:
- **Design system and tokens**, following platform guidelines (`.claude/gh/rules/mobile/platform-guidelines.md`);
  Figma through a Figma MCP server when available.
- **Screens, navigation and deep links** — the navigation graph and each link's parameters.
- **Clickable prototype** of the key screens with all states (HTML at phone size, or a build
  in a simulator), in `notes/prototype/`, shown at the **plan review**; the reference for snapshot
  baselines and `ui-reviewer`.
- **Offline and sync** — the local schema, the sync and conflict rule (ADR), the idempotency
  keys of queued writes.
- **Lifecycle and permissions** — background work, process death and restoration, each
  permission's prompt moment.
- **API compatibility** — which contract changes are additive; the minimum supported version
  and the forced-update rule.

## Test levels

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
folder and `evidence.json` as web (`profiles/web.md`, *Test levels*); the app log of the run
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
`web.md`): recorded only after the owner approved the screen (the plan review's prototype or an interim demo),
then guarding against regressions; files under `__Snapshots__/`, `snapshots/`,
`src/test/snapshots/`, `goldens/` are written by the tool through `make`, and the path guard
does not count them as new tests.

## Quality keys meaning
- `tests.scope`, `tests.coverage_*`, `tests.mutation`, `process.tdd_cycle`: as in `web.md`,
  with the mobile tools above.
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

## Observability
Crash reporting with symbolication (dSYMs, mapping files uploaded by the release step);
non-fatal errors for failed API calls with the request id; the crash-free users rate as the
health signal; analytics events the specs name, without personal data; app version and OS in
every report.

## Security
`.claude/gh/rules/common/security-baseline.md`, `.claude/gh/rules/mobile/security.md` (OWASP MASVS),
`.claude/gh/rules/mobile/secure-storage.md`. Trust boundary: the device and everything on it; the
backend never trusts the app. Threats: token theft from storage or backups, malicious deep
links, man-in-the-middle, repackaged apps, old vulnerable versions in the field.

## Try it / Demo
- Demo lines: what a person does in the app and sees (`Demo: open Orders offline → the
  offline banner and the cached list`).
- "Try it" at acceptance: how to run it (`make run-ios` / `make run-android`, or `npx expo start`, or
  a TestFlight / internal testing build link), the steps of 1–3 key scenarios, plus
  the E2E evidence of the last verify round (the link to its `evidence/index.md`, at most 3
  key screenshots inline), or **screenshots or a short screen recording** of the key
  scenarios when there is no E2E, in `docs/release/<change>/`.

## Release
Signed builds from CI only (certificates and keystores in CI secrets or Play App Signing).
Version and build number from the tag. Internal testing (TestFlight, Play internal track), then
a phased rollout (App Store phased release, Play staged rollout) with crash-free monitoring.
Store listing, privacy declarations and release notes updated (`.claude/gh/rules/mobile/store-policies.md`).
Rollback is a halted rollout plus a flag. A binary cannot be pulled back from devices.

## PR checklist

Added to the *Checklist* of the PR description (`.claude/gh/pr-template.md`), each only when it
applies and is true:
- New permissions named in *What changed* with their user-facing reason.
- Local data migration tested, including an upgrade from the previous release.
- Version and build number bumped when it ships.

## Waves

Hints for build mode waves, for `skeleton-builder` (or adoption) and `planner`: examples of what to look for in this repository, not a list to follow.

- Foundation task: the navigation graph, the app manifest (`AndroidManifest.xml`,
  `Info.plist`) and its permissions, the dependency container, string resources, the
  generated API client.
- Merge configuration: the Xcode project file (`project.pbxproj`) is generated
  (`gh-regen=<target>` with XcodeGen or Tuist) or kept to one task per wave; lock files
  (`Podfile.lock`, `Package.resolved`, Gradle lock) get `gh-regen=<target>`.
- Screenshot baselines are never text-merged.

## Default rule packs
`common/observability`, `common/feature-flags`, `common/security-baseline`,
`mobile/platform-guidelines`, `mobile/offline-sync`, `mobile/secure-storage`,
`mobile/store-policies`, `mobile/security`, `mobile/runtime-health`, and from web:
`web/ui-states`, `web/visual-consistency` (platform-neutral: icons, contrast, themes and states;
`ui-reviewer` checks it on the simulator screenshots; one system icon set per platform, e.g. SF
Symbols and Material Symbols, when `design.md` names the pair), `web/forms` (when there are
forms).
