# Profile backend: Waves

Hints for build mode waves, for `skeleton-builder` (or adoption) and `planner`: examples of what to look for in this repository, not a list to follow.

- Foundation task: shared table migrations, the router and dependency wiring, middleware,
  logging and metrics setup, flag registration, the generated API client, shared types.
- Merge configuration: a lock file (`uv.lock`, `go.sum`, `package-lock.json`) gets
  `gh-regen=<target>` with a target that rebuilds it; an append-only list such as a route
  table or a migrations index may get `merge=union` when its order does not matter.
- Migration numbers taken by two tasks keep both, in task order.
