# Rule pack: desktop OS conventions

For desktop UI components on macOS, Windows and Linux. Summarises Apple HIG for macOS
(https://developer.apple.com/design/human-interface-guidelines/designing-for-macos), Windows
app design guidance (https://learn.microsoft.com/windows/apps/design/) and the freedesktop.org
specifications (XDG Base Directory, Desktop Entry; https://specifications.freedesktop.org/), not
fetched at run time.

## Rules
1. **Per-OS keyboard shortcuts and menus**: Cmd on macOS, Ctrl on Windows/Linux; the standard
   menu items (Preferences/Settings, Quit/Exit, Edit with undo/redo/cut/copy/paste) where the
   OS expects them.
2. **File locations** from the OS API: Application Support / `%APPDATA%` / XDG dirs; never
   next to the executable or in hard-coded paths. Paths are built with the path API (spaces,
   Unicode, long Windows paths).
3. **Windows**: size and position remembered per display; works with several displays, high DPI
   and display scaling changes.
4. **File associations, URL schemes, drag and drop, notifications, tray/menu bar** only where
   the specs ask, registered by the installer.
5. **Keyboard accessibility and screen readers**: every control reachable by keyboard, with a
   name for VoiceOver / Narrator / Orca.
6. **Single instance** where the specs say so; a second launch focuses the first and passes its
   arguments.
7. **Crash recovery**: unsaved work is autosaved to a recovery file; the next launch offers to
   restore it.
8. **Offline first**: the app starts and shows local data without a network.

## Required tests
- `RT:desktop/os-conventions/paths-per-os` — the app's data, config and cache paths resolve to
  the OS-correct folders on each CI runner (macOS, Windows, Linux), with a path containing
  spaces and non-ASCII characters.
- `RT:desktop/os-conventions/crash-recovery` — killing the app mid-edit and relaunching offers
  the recovered work.
- `RT:desktop/os-conventions/keyboard-only` — the key scenarios complete by keyboard (E2E:
  Playwright for Electron, WebdriverIO/tauri-driver for Tauri, WinAppDriver / Appium for native).

## Tooling
- CI on three OS runners (the profile's *Release*).
- Accessibility Insights for Windows, Xcode Accessibility Inspector; otherwise review only.

## Review checklist
- No hard-coded path separators or user folders.
- Shortcuts use the platform modifier.
- Autosave and recovery path exists.
