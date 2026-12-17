# Profile desktop: Architecture

Dependencies point inwards: `ui → presentation → domain`; `platform` implements ports.

| Layer | Contains | May import |
|---|---|---|
| `domain` | pure business rules, document model, file format logic | stdlib only |
| `presentation` | view models / stores, commands (undo/redo), the ports (files, settings, updater, clock) | `domain` |
| `ui` | windows, views, menus, shortcuts | `presentation`, the design system / toolkit |
| `platform` | file system, OS integration (tray, notifications, file associations), updater, IPC to the privileged process, crash reporting | inner layers, approved libs |

Web-tech shells: the renderer holds `ui` and `presentation`; the main/core process holds
`platform`, reached only through the typed IPC surface (`.claude/gh/rules/desktop/ipc-security.md`).
