# Profile mobile: Architecture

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
