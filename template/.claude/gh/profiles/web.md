# Profile: web

A browser application: SPA, SSR or SSG, alone or as the UI of a fullstack repository.

## When
- The component renders UI in a browser (React, Vue, Svelte, Angular, Solid, plain TS…), with
  or without its own server rendering.
- In a fullstack repository it talks to a `backend` component only through
  `api/openapi.yaml`, with a client **generated** from it (no hand-written request types).
- A server-rendered framework's server code (Next.js route handlers, Nuxt server routes) is
  part of this component. If it owns data and business rules, split it into a `backend`
  component.

## Sections
One file per section; a step reads only the sections it needs.

| Section | File |
|---|---|
| Architecture | `.claude/gh/profiles/web/architecture.md` |
| Stack slices | `.claude/gh/profiles/web/stack-slices.md` |
| Shape additions | `.claude/gh/profiles/web/shape-additions.md` |
| Design topics | `.claude/gh/profiles/web/design-topics.md` |
| Test levels | `.claude/gh/profiles/web/test-levels.md` |
| Quality keys meaning | `.claude/gh/profiles/web/quality-keys.md` |
| Observability | `.claude/gh/profiles/web/observability.md` |
| Security | `.claude/gh/profiles/web/security.md` |
| Try it / Demo | `.claude/gh/profiles/web/try-it.md` |
| Release | `.claude/gh/profiles/web/release.md` |
| PR checklist | `.claude/gh/profiles/web/pr-checklist.md` |
| Waves | `.claude/gh/profiles/web/waves.md` |

## Default rule packs
`common/observability`, `common/feature-flags`, `common/security-baseline`, `web/a11y`,
`web/web-security`, `web/performance`, `web/ui-states`, `web/visual-consistency`,
`web/runtime-health`, `web/forms` (when there are forms).
