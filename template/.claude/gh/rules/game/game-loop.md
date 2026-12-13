# Rule pack: game loop and deterministic logic

For game components (engine or own loop).

## Rules
1. **Fixed timestep for simulation**: game logic advances in fixed ticks (e.g. 60 Hz) with an
   accumulator; rendering interpolates between ticks. Physics and gameplay never use the frame's
   variable delta directly.
2. **Logic separated from rendering and input**: the simulation is plain code that takes
   commands (input mapped to actions) and a tick, and produces state; it does not call the
   renderer, audio or the input API. Engine scripts are thin adapters.
3. **Deterministic logic**: the same initial state, seed and command stream give the same state
   after N ticks. Randomness comes from a seeded generator owned by the simulation; no wall
   clock, no iteration over unordered collections where order matters; floats used
   consistently (or fixed point when lockstep networking needs cross-platform determinism; ADR).
4. **ECS or not** is a design decision (ADR); either way, systems or update functions have one
   job and a fixed order.
5. **Input remapping**: actions, not keys, in logic; bindings are data the player can change;
   gamepad, keyboard/mouse and touch as the specs list.
6. **Pause, focus loss and suspend** stop the simulation cleanly; resuming does not apply a huge
   delta.
7. **Accessibility** as the specs list: subtitles, colour-blind safe palettes, remappable
   controls, difficulty and motion options (Game Accessibility Guidelines,
   https://gameaccessibilityguidelines.com/, not fetched at run time).

## Required tests
- `RT:game/game-loop/deterministic-replay` — a recorded command stream replayed from the same
  seed gives an identical state hash after N ticks (simulation test).
- `RT:game/game-loop/fixed-timestep` — the simulation's result after one second is the same
  at 30, 60 and 144 rendered frames per second.
- `RT:game/game-loop/rules-unit` — unit tests of each gameplay rule (damage, scoring, win/lose
  conditions) on the plain logic, without the engine.
- `RT:game/game-loop/smoke-build` — the game builds for each target platform and runs N ticks
  headless (or to the main menu) without errors.

## Tooling
- Engine test runners: Unity Test Framework (EditMode for logic), Godot GUT / gdUnit4, Unreal
  Automation, `cargo test` for Bevy; headless builds in CI.
- Architecture check that the logic module does not import the engine's rendering or input
  namespaces where the stack allows it; otherwise review only.

## Review checklist
- No frame delta in gameplay code; no `Random` without the simulation's seed.
- Logic is testable without the engine.
- Input read as actions.
