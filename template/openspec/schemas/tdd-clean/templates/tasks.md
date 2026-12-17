<!-- Derived from plan.md: the same task numbers, in the same order (gate-plan checks every task is in both).
`blocked by:` names the tasks that must be done first; `Files:` the code and test paths or globs
the task writes (required with build mode waves: `trace_check.py waves` builds the waves from
both; tasks whose files overlap go to different waves unless a `Parallel with: <task>` line
lets a small overlap that merges share one; the common work goes into a foundation task first). -->

## 1. <slice name>

- [ ] 1.1 <task> — scenarios: `<id>`; tests: <test-plan rows>; blocked by: none
  Files: <code and test paths or globs it writes, e.g. src/refunds/*, tests/unit/test_refunds.py>
  Demo: <what a person can see or run when it is done>
