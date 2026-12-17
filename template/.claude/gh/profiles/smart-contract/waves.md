# Profile smart-contract: Waves

Hints for build mode waves, for `skeleton-builder` (or adoption) and `planner`: examples of what to look for in this repository, not a list to follow.

- Foundation task: the storage layout, interfaces shared by contracts, deployment scripts and
  their config, generated bindings, shared libraries.
- Merge configuration: generated ABIs and bindings get `gh-regen=<target>`; the storage
  layout of an upgradeable contract is never merged by two tasks of one wave.
