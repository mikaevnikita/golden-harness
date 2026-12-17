# Profile game: Quality keys meaning

- `tests.scope`: `domain` = unit and simulation tests of `simulation` and `game`; `all` = also
  presentation adapters.
- `tests.coverage_domain` / `tests.mutation`: on `simulation`.
- `tests.integration`: saves, scene loading, platform SDKs in the engine's play mode or a
  headless build.
- `stages.security`: the security step when there are online features, an economy, anti-cheat,
  purchases or user-generated content; usually `no` for an offline single-player game.
- `stages.autotests`: **black-box scripted play-throughs** of the built game.
- `stages.load`: **performance budgets** on target hardware: frame time percentiles, memory,
  load time, build size (`.claude/gh/rules/game/performance-budget.md`). For a multiplayer backend, load
  in the `backend` sense applies to that component.
- `process.tdd_cycle`: as in WORKFLOW.md, for `simulation` and `game`; presentation is checked by
  smoke builds and playtests.
