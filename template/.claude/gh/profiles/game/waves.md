# Profile game: Waves

Hints for build mode waves, for `skeleton-builder` (or adoption) and `planner`: examples of what to look for in this repository, not a list to follow.

- Foundation task: scenes and prefabs several tasks share, input maps, the project settings,
  the asset manifest, shared data types.
- Merge configuration: binary or engine-serialised assets (scenes, prefabs, `.uasset`) get
  `-merge` (`binary`) in `.git/info/attributes`, so a conflict on them is `BLOCKED` at once;
  the engine's smart merge tool may be a custom driver in `.git/config` where the stack has
  one.
- Two tasks that edit one scene never share a wave.
