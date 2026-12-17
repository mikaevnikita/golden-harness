# Profile game: Architecture

The simulation is separated from rendering, input and audio (`.claude/gh/rules/game/game-loop.md`).

| Layer | Contains | May import |
|---|---|---|
| `simulation` (domain) | game state, rules, fixed-tick update, seeded randomness, save format | stdlib (and the engine's math types only if an ADR allows) |
| `game` (application) | modes, levels, progression, commands from input actions, the ports (save storage, clock, platform services) | `simulation` |
| `presentation` | rendering, animation, audio, UI/HUD, camera; reads state, never writes it | `game`, `simulation` (read), the engine |
| `platform` | input devices and remapping, save files and cloud saves, achievements, store SDKs, networking | inner layers, the engine, approved SDKs |

Engine scripts (MonoBehaviours, Godot nodes, Unreal actors) are thin adapters that call into
`game` and `simulation`. Game logic does not live inside them. ECS or not is an ADR.
