# Profile game: Stack slices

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
