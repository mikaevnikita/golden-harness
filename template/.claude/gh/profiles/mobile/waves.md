# Profile mobile: Waves

Hints for build mode waves, for `skeleton-builder` (or adoption) and `planner`: examples of what to look for in this repository, not a list to follow.

- Foundation task: the navigation graph, the app manifest (`AndroidManifest.xml`,
  `Info.plist`) and its permissions, the dependency container, string resources, the
  generated API client.
- Merge configuration: the Xcode project file (`project.pbxproj`) is generated
  (`gh-regen=<target>` with XcodeGen or Tuist) or kept to one task per wave; lock files
  (`Podfile.lock`, `Package.resolved`, Gradle lock) get `gh-regen=<target>`.
- Screenshot baselines are never text-merged.
