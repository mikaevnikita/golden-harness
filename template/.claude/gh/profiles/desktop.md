# Profile: desktop

A desktop application for macOS, Windows and/or Linux.

## When
- The component is installed on users' computers: a native app, or a web-tech shell (Tauri,
  Electron), Qt, .NET MAUI / WPF / WinUI, Flutter desktop, Compose Multiplatform.
- It may work offline, touch local files, and update itself.

## Architecture
Dependencies point inwards: `ui → presentation → domain`; `platform` implements ports.

| Layer | Contains | May import |
|---|---|---|
| `domain` | pure business rules, document model, file format logic | stdlib only |
| `presentation` | view models / stores, commands (undo/redo), the ports (files, settings, updater, clock) | `domain` |
| `ui` | windows, views, menus, shortcuts | `presentation`, the design system / toolkit |
| `platform` | file system, OS integration (tray, notifications, file associations), updater, IPC to the privileged process, crash reporting | inner layers, approved libs |

Web-tech shells: the renderer holds `ui` and `presentation`; the main/core process holds
`platform`, reached only through the typed IPC surface (`.claude/gh/rules/desktop/ipc-security.md`).

## Stack slices
Round 1 is the **toolkit**, which fixes the language: native (Swift/AppKit/SwiftUI for macOS,
C#/WinUI or WPF for Windows, GTK for Linux), Tauri (Rust + a web UI), Electron (TypeScript),
Qt (C++/QML or PySide), .NET MAUI / Avalonia (C#), Flutter or Compose Multiplatform. Then:
1. target OSes and minimum versions, CPU architectures (x64, arm64, universal);
2. UI framework inside the toolkit (for web-tech shells: the `web.md` slices 1–6);
3. state and architecture pattern;
4. local storage (files with a versioned format, SQLite, the OS settings store);
5. OS integration: menus, shortcuts, tray/menu bar, notifications, file associations, URL
   scheme, drag and drop;
6. IPC and process model (privileged process, sandboxing, capabilities);
7. networking and the client generated from `api/openapi.yaml` (when there is a backend);
8. secure storage of secrets (Keychain, Credential Manager, libsecret);
9. auto-update (Sparkle, Squirrel / electron-updater, Tauri updater, MSIX App Installer,
   store updates);
10. packaging per OS (dmg/pkg, MSIX/MSI/NSIS, AppImage/deb/rpm/Flatpak/Snap);
11. signing and notarization (Developer ID + notarytool; Authenticode/Azure Trusted Signing);
12. test runner and unit tests;
13. UI/E2E tests (Playwright for Electron, WebdriverIO + tauri-driver, Appium/WinAppDriver,
    XCUITest for macOS, Squish for Qt);
14. lint, format, types, architecture checks, dependency audit;
15. crash reporting (Sentry, Crashpad/Breakpad, the OS reports);
16. feature flags;
17. CI on three OS runners (GitHub Actions macOS, Windows, Ubuntu).

## Shape additions
The UI additions from `web.md` (flows, screen and window list, states, low-fi HTML wireframes
in `notes/wireframes/`, shown at the plan review). Plus questions about behaviour:
- which OSes, and what differs per OS (shortcuts, menus);
- what happens to unsaved work on a crash or forced quit;
- file types it opens and saves, and their compatibility with older versions;
- offline behaviour; how and when it updates (silent, prompt, forced).

## Design topics
Design part 1, topic 4:
- **Design system and OS conventions** (`.claude/gh/rules/desktop/os-conventions.md`); Figma through a
  Figma MCP server when available.
- **Windows, menus and shortcuts** per OS.
- **Clickable prototype** of the key windows with all states (HTML, or a running dev build),
  in `notes/prototype/`, shown at the **plan review**.
- **Process model and IPC** — the IPC surface, one entry per operation
  (`.claude/gh/rules/desktop/ipc-security.md`).
- **File format and settings** — versioned, with migrations; where they live per OS.
- **Update and crash recovery** — the update channel, signature check, autosave and recovery.
- **Packaging and signing** per OS (ADR).

## Test levels

| Level | Tested by | Threshold |
|---|---|---|
| unit | the language's runner on `domain` and `presentation` | `tests.coverage_domain`, `tests.mutation` |
| component | view tests with faked ports (Testing Library for web-tech UIs, toolkit test helpers) | per test plan; scenario IDs apply |
| visual regression | screenshots per window and state, per OS where rendering differs | baselines only after approval (as in `web.md`) |
| integration | file system, settings, updater, IPC against the real OS on each CI runner | when `tests.integration = yes` |
| E2E | the packaged app driven by Playwright / WebdriverIO / Appium / XCUITest | when `stages.autotests = yes`; scenario IDs apply |
| install smoke | each package installs, starts and shows its first window on a clean runner | every release |
| property (optional) | invariants of domain code checked on generated inputs, with the stack's property library (e.g. fast-check, FsCheck, jqwik, proptest); a new library needs the owner's approval | per test plan, when a spec states an invariant |

**Evidence per step.** An E2E test of a scenario takes a screenshot after each WHEN and THEN
step through the project's driver and writes the same `$EVIDENCE_DIR/<scenario-id>/` folder and
`evidence.json` as web (`profiles/web.md`, *Test levels*); the process output of the run goes
into its `console` and `network` lists (`.claude/gh/rules/desktop/runtime-health.md`).

## Quality keys meaning
- `tests.scope`, `tests.coverage_*`, `tests.mutation`, `process.tdd_cycle`: as in WORKFLOW.md.
- `tests.integration`: the `platform` adapters on the real OS, run on all three CI runners.
- `stages.security`: the security step with `.claude/gh/rules/desktop/ipc-security.md` and
  `.claude/gh/rules/desktop/packaging-signing.md`.
- `stages.autotests`: **black-box E2E through the UI** of the built app on each target OS,
  through the driver design chose (see *Test levels*), written by `autotest-writer` from the
  specs. **On by default** for a change that touches this component (lanes bug and small: off; the
  owner turns it off at the start or the plan review or with `project.ui_autotests = off`).
- `stages.load`: **performance budgets**: startup time to the first usable window, memory at
  idle and with a large document, frame time while scrolling, installer size.

## Observability
Crash reports with symbols uploaded by the release step; a local log file in the OS log folder
with rotation (no personal data); opt-in usage analytics the specs name; the update success
rate and crash-free sessions as health signals.

## Security
`.claude/gh/rules/common/security-baseline.md`, `.claude/gh/rules/desktop/ipc-security.md`,
`.claude/gh/rules/desktop/packaging-signing.md`, and `.claude/gh/rules/web/web-security.md` for web-tech UIs.
Threats: a compromised renderer reaching the OS, malicious files opened by the user, update
hijacking, DLL/dylib hijacking from writable folders, secrets in local files.

## Try it / Demo
- Demo lines: what a person does in a window and sees.
- "Try it" at acceptance: how to run the dev build (`make run`), where the CI packages for each OS are
  downloaded, the steps of 1–3 key scenarios, plus the E2E evidence of the last verify round
  (the link to its `evidence/index.md`, at most 3 key screenshots inline), or **screenshots or
  a short video** per OS that differs when there is no E2E, in `docs/release/<change>/`.

## Release
CI builds, signs and notarizes the package on each OS runner. The update feed is signed. The
release goes to a beta channel first, then stable. Rollback publishes the previous version as
a newer build number, because auto-update never downgrades. Release notes are shown in the
updater.

## PR checklist

Added to the *Checklist* of the PR description (`.claude/gh/pr-template.md`), each only when it
applies and is true:
- New OS permissions or entitlements named in *What changed*.
- Settings and data files from the previous version still open.
- Installer, signing and auto-update checked when packaging changed.

## Waves

Hints for build mode waves, for `skeleton-builder` (or adoption) and `planner`: examples of what to look for in this repository, not a list to follow.

- Foundation task: the window and menu structure, the app manifest or bundle settings,
  the dependency container, resources and translations, the IPC contract.
- Merge configuration: project files (`.csproj`, `.vcxproj`, `CMakeLists.txt` source lists)
  are generated or kept to one task per wave; lock files get `gh-regen=<target>`.

## Default rule packs
`common/observability`, `common/feature-flags`, `common/security-baseline`,
`desktop/os-conventions`, `desktop/packaging-signing`, `desktop/ipc-security` (web-tech shells
or any IPC), `desktop/runtime-health`, `web/ui-states`, `web/visual-consistency`
(platform-neutral: icons, contrast, themes and states, checked by `ui-reviewer` on the app's
screenshots), and `mobile/secure-storage` when it stores secrets.
