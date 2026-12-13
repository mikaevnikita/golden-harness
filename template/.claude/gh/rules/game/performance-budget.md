# Rule pack: game performance budget

For game components. When `stages.load = yes` for a game component, this pack is what "load"
means (the profile's *Quality keys meaning*).

## Rules
1. **Budgets are numbers in the specs**, per target hardware tier: frame time (e.g. 16.6 ms at
   60 FPS, p99 under 33 ms), memory (RAM and VRAM), load time, build size, and on mobile
   battery/thermal limits.
2. **Measured on target hardware** (or the lowest supported tier), not only on the developer's
   machine.
3. **No allocation in the hot loop** where the runtime has a garbage collector (Unity C#,
   Godot GDScript/C#): pools for frequent objects.
4. **Assets have budgets** (texture size and compression, mesh triangle counts, audio
   formats) enforced by the asset pipeline's import settings.
5. **Streaming or loading screens** keep frame time within budget during level loads.
6. A performance regression beyond the budget blocks release like a failing test.

## Required tests
- `RT:game/performance-budget/benchmark-scene` — a scripted benchmark scene (fixed camera path
  and actions) records frame time percentiles and memory and fails above budget.
- `RT:game/performance-budget/asset-budget` — the asset pipeline check fails on assets beyond
  their budget.
- `RT:game/performance-budget/build-size` — the build size per platform is under budget.

## Tooling
- Unity Profiler / Performance Testing package, Godot's profiler and `--benchmark`, Unreal
  Insights and `-csvprofile`, Tracy for custom engines.
- Asset import presets / validators in the pipeline.

## Review checklist
- No per-frame allocation in hot paths.
- New assets respect their budget.
