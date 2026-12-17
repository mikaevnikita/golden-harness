# Profile worker: Waves

Hints for build mode waves, for `skeleton-builder` (or adoption) and `planner`: examples of what to look for in this repository, not a list to follow.

- Foundation task: the job or queue registration, message schemas from the contract, retry and
  dead-letter settings, logging and metrics setup, shared types.
- Merge configuration: the lock file gets `gh-regen=<target>`; a job registry that is a plain
  list may get `merge=union`.
- Two tasks that add consumers to one topic configuration share a wave only with `Parallel
  with:`.
