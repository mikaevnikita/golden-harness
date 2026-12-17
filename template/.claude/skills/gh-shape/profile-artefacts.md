# gh-shape: profile artefacts

Read by `/gh-shape` after the second pass, only when the change touches a UI component
(`web`, `mobile`, `desktop`) or a `game`.

From the answers of the second pass, for each touched component, still WHAT and WHY only:
- **UI components** (`web`, `mobile`, `desktop`): **low-fi wireframes**, one plain HTML file
  per screen in
  `openspec/changes/<name>/notes/wireframes/<screen>.html` (boxes, labels, real text, every
  state reachable). They are shown at the plan review with the specs. A wireframe shows what is on the
  screen and what the user can do, never a visual design or a technology.
- **game**: a short game design document in `openspec/changes/<name>/notes/gdd.md` (the core
  loop, the goal, controls, what the player sees and feels, win and lose) — the first change
  writes it, later changes amend it. Game feel that needs playing is marked for the playtest
  checkpoint.
