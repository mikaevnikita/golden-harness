# Profile: game

A game on any platform, built on an engine or with its own loop.

## When
- The component is a game or an interactive simulation: real-time loop, rendering, input,
  audio, assets.
- Online services (accounts, leaderboards, matchmaking, an economy) are a separate `backend`
  component. The game client never decides what is authoritative there.

## Sections
One file per section; a step reads only the sections it needs.

| Section | File |
|---|---|
| Architecture | `.claude/gh/profiles/game/architecture.md` |
| Stack slices | `.claude/gh/profiles/game/stack-slices.md` |
| Shape additions | `.claude/gh/profiles/game/shape-additions.md` |
| Design topics | `.claude/gh/profiles/game/design-topics.md` |
| Test levels | `.claude/gh/profiles/game/test-levels.md` |
| Quality keys meaning | `.claude/gh/profiles/game/quality-keys.md` |
| Observability | `.claude/gh/profiles/game/observability.md` |
| Security | `.claude/gh/profiles/game/security.md` |
| Try it / Demo | `.claude/gh/profiles/game/try-it.md` |
| Release | `.claude/gh/profiles/game/release.md` |
| PR checklist | `.claude/gh/profiles/game/pr-checklist.md` |
| Waves | `.claude/gh/profiles/game/waves.md` |

## Default rule packs
`common/observability`, `common/security-baseline`, `game/game-loop`, `game/saves`,
`game/performance-budget`; `common/feature-flags` when the game reads remote config; `web/a11y`
is not used: accessibility options come from the GDD and `game/game-loop.md` rule 7.
