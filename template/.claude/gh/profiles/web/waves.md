# Profile web: Waves

Hints for build mode waves, for `skeleton-builder` (or adoption) and `planner`: examples of what to look for in this repository, not a list to follow.

- Foundation task: the route table, the app shell and providers, the design-system tokens,
  i18n catalogues, the generated API client, shared types.
- Merge configuration: the lock file and the generated client get `gh-regen=<target>`;
  translation catalogues in a line-per-key format may get `merge=union`; snapshot and
  screenshot baselines are never text-merged.
- `wave-setup` installs what a worktree needs beyond the linked `node_modules`.
