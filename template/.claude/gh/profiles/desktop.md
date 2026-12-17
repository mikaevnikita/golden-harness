# Profile: desktop

A desktop application for macOS, Windows and/or Linux.

## When
- The component is installed on users' computers: a native app, or a web-tech shell (Tauri,
  Electron), Qt, .NET MAUI / WPF / WinUI, Flutter desktop, Compose Multiplatform.
- It may work offline, touch local files, and update itself.

## Sections
One file per section; a step reads only the sections it needs.

| Section | File |
|---|---|
| Architecture | `.claude/gh/profiles/desktop/architecture.md` |
| Stack slices | `.claude/gh/profiles/desktop/stack-slices.md` |
| Shape additions | `.claude/gh/profiles/desktop/shape-additions.md` |
| Design topics | `.claude/gh/profiles/desktop/design-topics.md` |
| Test levels | `.claude/gh/profiles/desktop/test-levels.md` |
| Quality keys meaning | `.claude/gh/profiles/desktop/quality-keys.md` |
| Observability | `.claude/gh/profiles/desktop/observability.md` |
| Security | `.claude/gh/profiles/desktop/security.md` |
| Try it / Demo | `.claude/gh/profiles/desktop/try-it.md` |
| Release | `.claude/gh/profiles/desktop/release.md` |
| PR checklist | `.claude/gh/profiles/desktop/pr-checklist.md` |
| Waves | `.claude/gh/profiles/desktop/waves.md` |

## Default rule packs
`common/observability`, `common/feature-flags`, `common/security-baseline`,
`desktop/os-conventions`, `desktop/packaging-signing`, `desktop/ipc-security` (web-tech shells
or any IPC), `desktop/runtime-health`, `web/ui-states`, `web/visual-consistency`
(platform-neutral: icons, contrast, themes and states, checked by `ui-reviewer` on the app's
screenshots), and `mobile/secure-storage` when it stores secrets.
