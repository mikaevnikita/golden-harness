# Profile desktop: Waves

Hints for build mode waves, for `skeleton-builder` (or adoption) and `planner`: examples of what to look for in this repository, not a list to follow.

- Foundation task: the window and menu structure, the app manifest or bundle settings,
  the dependency container, resources and translations, the IPC contract.
- Merge configuration: project files (`.csproj`, `.vcxproj`, `CMakeLists.txt` source lists)
  are generated or kept to one task per wave; lock files get `gh-regen=<target>`.
