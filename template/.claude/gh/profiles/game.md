# Profile: game

A game on any platform, built on an engine or with its own loop.

## When
- The component is a game or an interactive simulation: real-time loop, rendering, input,
  audio, assets.
- Online services (accounts, leaderboards, matchmaking, an economy) are a separate `backend`
  component. The game client never decides what is authoritative there.

## Architecture
The simulation is separated from rendering, input and audio (`.claude/gh/rules/game/game-loop.md`).

| Layer | Contains | May import |
|---|---|---|
| `simulation` (domain) | game state, rules, fixed-tick update, seeded randomness, save format | stdlib (and the engine's math types only if an ADR allows) |
| `game` (application) | modes, levels, progression, commands from input actions, the ports (save storage, clock, platform services) | `simulation` |
| `presentation` | rendering, animation, audio, UI/HUD, camera; reads state, never writes it | `game`, `simulation` (read), the engine |
| `platform` | input devices and remapping, save files and cloud saves, achievements, store SDKs, networking | inner layers, the engine, approved SDKs |

Engine scripts (MonoBehaviours, Godot nodes, Unreal actors) are thin adapters that call into
`game` and `simulation`. Game logic does not live inside them. ECS or not is an ADR.

## Stack slices
Round 1 is the **engine or own loop**, which fixes the language: Unity (C#), Godot (GDScript or
C#), Unreal (C++/Blueprints), Bevy (Rust), MonoGame/FNA (C#), raylib/SDL/own loop (C, C++,
Rust, Zig…), a web engine (Phaser, PixiJS, three.js with TypeScript). Then:
1. target platforms and the minimum hardware tier (PC, consoles, mobile, web);
2. fixed timestep and tick rate; physics engine;
3. ECS or object model (Unity DOTS/ECS, Bevy ECS, flecs, EnTT, plain objects);
4. rendering pipeline (URP/HDRP, Godot renderer, custom);
5. asset pipeline: formats, import presets and budgets, addressables/bundles, compression;
6. input and remapping (Unity Input System, Godot InputMap, Enhanced Input);
7. saves and their versioned format; cloud saves;
8. audio middleware (built-in, FMOD, Wwise);
9. UI framework (UI Toolkit, uGUI, Godot Control, UMG, egui, Dear ImGui for tools);
10. networking when multiplayer (Netcode for GameObjects, Mirror, Godot high-level
    multiplayer, GGPO/rollback, own) and the authority model;
11. localisation and accessibility options;
12. test runner (Unity Test Framework, GUT / gdUnit4, Unreal Automation, `cargo test`);
13. lint, format, types, dependency audit for the language;
14. profiling tools and performance capture;
15. crash reporting and analytics (Sentry, Backtrace, the platform's reports);
16. build automation and CI (GameCI, Godot headless export, Unreal BuildGraph);
17. distribution (Steam, Epic, itch.io, consoles, app stores) and their SDKs.

## Shape additions
Shape adds a **short game design document**, written as behaviour, in
`openspec/changes/<change>/notes/gdd.md` (one page per change; the first change writes the
core):
- the core loop (what the player does every 30 seconds, every 5 minutes, every session);
- player goals, win and lose conditions;
- controls per input device (actions, not keys);
- mechanics with their numbers as **specs scenarios** (damage, speed, cooldowns, scoring), so
  they are tested;
- progression and economy (sources and sinks);
- target platforms, frame rate and minimum hardware (performance requirements);
- accessibility options (subtitles, remapping, colour-blind modes, difficulty);
- the screen list (menus, HUD, pause, settings) with states, and low-fi HTML wireframes of the
  menus and HUD in `notes/wireframes/`, shown at the plan review.

The GDD is shown at the plan review. Its mechanics with numbers become requirements with scenarios.

## Design topics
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

## Test levels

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

## Quality keys meaning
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

## Observability
Crash reports with symbols per platform build; a local log with the build version, the seed and
the last commands (enough to replay a bug); performance telemetry (frame time percentiles per
hardware tier) when approved; analytics events the GDD names (funnels, level completion),
without personal data.

## Security
`.claude/gh/rules/common/security-baseline.md`. For online games: the server is authoritative, client
messages are validated like any external input, saves and the economy are not trusted from the
client, store receipts are verified on the server. Threats: cheating (memory editing, speed
hacks, packet tampering), save tampering, piracy (an ADR on what is worth defending).

## Try it / Demo
- Demo lines: what the player does and sees (`Demo: press Jump near a ledge → the character
  climbs; the climb counter in the debug HUD goes up`).
- "Try it" at acceptance: the build to download or the run command, the controls, 1–3 things to try,
  plus **a short gameplay video** of the key scenarios (recorded from the E2E or a manual
  capture) in `docs/release/<change>/`.

## Release
CI builds per platform from a clean checkout and versions them by the tag. Save-format
migrations are tested from every released version. Builds go to a test branch first (Steam
beta branch, TestFlight, internal track), then the playtest, then release. Patch
notes. Rollback is the previous build on the store branch, and saves stay readable by it
(forward compatibility, or a refusal with a clear message).

## PR checklist

Added to the *Checklist* of the PR description (`.claude/gh/pr-template.md`), each only when it
applies and is true:
- Tuned gameplay values listed old → new in *What changed*.
- Old save games still load (or the migration is named).
- New heavy assets go through Git LFS.

## Waves

Hints for build mode waves, for `skeleton-builder` (or adoption) and `planner`: examples of what to look for in this repository, not a list to follow.

- Foundation task: scenes and prefabs several tasks share, input maps, the project settings,
  the asset manifest, shared data types.
- Merge configuration: binary or engine-serialised assets (scenes, prefabs, `.uasset`) get
  `-merge` (`binary`) in `.git/info/attributes`, so a conflict on them is `BLOCKED` at once;
  the engine's smart merge tool may be a custom driver in `.git/config` where the stack has
  one.
- Two tasks that edit one scene never share a wave.

## Default rule packs
`common/observability`, `common/security-baseline`, `game/game-loop`, `game/saves`,
`game/performance-budget`; `common/feature-flags` when the game reads remote config; `web/a11y`
is not used: accessibility options come from the GDD and `game/game-loop.md` rule 7.
