# Profile web: Architecture

Dependencies point inwards: `ui → state → domain`; `platform` implements ports declared inside.

| Layer | Contains | May import |
|---|---|---|
| `domain` | pure business rules shared by screens: value objects, validation, formatting rules, calculations | stdlib only |
| `state` | use cases of the UI: queries and mutations, client state stores, the ports (API client interface, storage, clock, flags) | `domain` |
| `ui` | components, screens, routing, styling; reads state, sends user intents | `state`, `domain`, the design system, approved UI libs |
| `platform` | the generated API client, storage, analytics, error reporting, flag provider; implements the ports | inner layers, approved libs |

Rules:
- **No `fetch` (or axios, or the generated client) in components.** Components call state
  hooks or stores; only `platform` talks to the network.
- Server state (data from the API) lives in the query library's cache, client state (UI-only:
  open dialogs, form drafts) in components or one store; never both for the same data.
- The design system's tokens are the only source of colours, spacing and type; no literal
  colours or pixel values in components.
- The architecture tool (dependency-cruiser, eslint-plugin-boundaries) enforces the table.
