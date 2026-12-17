# Profile desktop: Stack slices

Round 1 is the **toolkit**, which fixes the language: native (Swift/AppKit/SwiftUI for macOS,
C#/WinUI or WPF for Windows, GTK for Linux), Tauri (Rust + a web UI), Electron (TypeScript),
Qt (C++/QML or PySide), .NET MAUI / Avalonia (C#), Flutter or Compose Multiplatform. Then:
1. target OSes and minimum versions, CPU architectures (x64, arm64, universal);
2. UI framework inside the toolkit (for web-tech shells: the `.claude/gh/profiles/web/stack-slices.md` slices 1–6);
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
