# Profile game: Design topics

Design part 1, topic 4:
- **Simulation model** — state, tick rate, the order of systems, determinism (seed, no wall
  clock), ECS or not (ADR).
- **Input and actions** — the action map and default bindings per device.
- **Assets and budgets** — formats, import presets, size budgets per asset type.
- **Saves** — the format version, what is saved, migrations, atomic write
  (`.claude/gh/rules/game/saves.md`).
- **Performance budget** — frame time and memory per hardware tier
  (`.claude/gh/rules/game/performance-budget.md`).
- **Prototype** — a grey-box playable build (or HTML mock of menus and HUD) for the key
  mechanic, shown at the **plan review**.
