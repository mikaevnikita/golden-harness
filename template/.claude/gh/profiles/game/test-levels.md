# Profile game: Test levels

| Level | Tested by | Threshold |
|---|---|---|
| unit | tests of `simulation` and `game` rules without the engine running (EditMode tests, GUT, `cargo test`) | `tests.coverage_domain`, `tests.mutation` on `simulation` |
| simulation | N ticks from a seed and a recorded command stream; the state hash or the asserted outcome (e.g. "after 600 ticks the enemy is dead") | per test plan; scenario IDs apply |
| integration | saves on the real file system, the engine scene loading, platform SDK adapters | when `tests.integration = yes` |
| smoke build | the game builds for each target and runs headless to the menu or N ticks | every build |
| E2E | scripted play-through of key scenarios in the built game (input playback, AltTester, GameDriver, Unreal Gauntlet) | when `stages.autotests = yes`; scenario IDs apply |
| performance | benchmark scene on target hardware | when `stages.load = yes` |
| property (optional) | invariants of domain code checked on generated inputs, with the stack's property library (e.g. FsCheck, proptest); a new library needs the owner's approval | per test plan, when a spec states an invariant |

**Playtest.** In build, after the first task that makes a mechanic playable (the large lane's
interim demo), and again before release, the owner **plays the build**.
The card gives the build path or run command, what to try (the scenarios) and 2–4 questions
about feel. Answers that change a number or a rule go back to shape (T15) or design (T14),
never straight into code. Feel is not tested by machines, so this playtest is where it is
judged.
