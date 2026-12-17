# Profile: mobile

An iOS and/or Android app, native or cross-platform.

## When
- The component ships to the App Store or Google Play (or enterprise distribution).
- It talks to a `backend` component only through `api/openapi.yaml`, with a generated client.
- **Old app versions stay in the field for months.** Every API change must keep the supported
  older versions working (`.claude/gh/rules/mobile/offline-sync.md` rule 7). A breaking change needs a
  forced-update path first.

## Sections
One file per section; a step reads only the sections it needs.

| Section | File |
|---|---|
| Architecture | `.claude/gh/profiles/mobile/architecture.md` |
| Stack slices | `.claude/gh/profiles/mobile/stack-slices.md` |
| Shape additions | `.claude/gh/profiles/mobile/shape-additions.md` |
| Design topics | `.claude/gh/profiles/mobile/design-topics.md` |
| Test levels | `.claude/gh/profiles/mobile/test-levels.md` |
| Quality keys meaning | `.claude/gh/profiles/mobile/quality-keys.md` |
| Observability | `.claude/gh/profiles/mobile/observability.md` |
| Security | `.claude/gh/profiles/mobile/security.md` |
| Try it / Demo | `.claude/gh/profiles/mobile/try-it.md` |
| Release | `.claude/gh/profiles/mobile/release.md` |
| PR checklist | `.claude/gh/profiles/mobile/pr-checklist.md` |
| Waves | `.claude/gh/profiles/mobile/waves.md` |

## Default rule packs
`common/observability`, `common/feature-flags`, `common/security-baseline`,
`mobile/platform-guidelines`, `mobile/offline-sync`, `mobile/secure-storage`,
`mobile/store-policies`, `mobile/security`, `mobile/runtime-health`, and from web:
`web/ui-states`, `web/visual-consistency` (platform-neutral: icons, contrast, themes and states;
`ui-reviewer` checks it on the simulator screenshots; one system icon set per platform, e.g. SF
Symbols and Material Symbols, when `design.md` names the pair), `web/forms` (when there are
forms).
