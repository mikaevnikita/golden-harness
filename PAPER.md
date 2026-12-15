# golden-harness: what it is for

## What it is

golden-harness is a ready-made workflow for production work on tasks, installed on top of
Claude Code. A team or an engineer does not assemble one from scratch: it already bundles the
main current approaches and practices, and every step is held by hooks and gates, not by the
agent's good will.

## Goals

1. **A predictable path from task to PR.** The order is fixed: what and why → how it is built →
   how it is checked → code. Each decision is made when there is a basis for it, and every
   stage has a defined way back.
2. **Quality that cannot be faked.** Real TDD: the test comes first and cannot be weakened
   afterwards. Coverage and mutation thresholds, and every scenario traced to its test.
   "Done" means a green gate, not the agent's word.
3. **The owner decides at the key points, not at every step.** Three approvals in plain words:
   the acceptance criteria, the design with the plan, and the final code. Machine checks hold
   the rest.
4. **The best practices in one place, with credit.** OpenSpec, TDD, review, security checks
   from Trail of Bits and OWASP, profiles for different kinds of projects, rule packs.
5. **A clean product.** No trace of the workflow in the repository or the PR: colleagues get
   code, tests, specs and ADRs.
6. **Ceremony that fits the task.** Lanes S, Q, M and L set how much process a task gets;
   independent tasks run in parallel.

## What it is not

- **Not a replacement for Claude Code** or any other agent harness. It complements one.
- **No duplicate of what the harness already does:** protection from dangerous commands,
  accounting of session cost and time, permission management.
- **Not a self-learning system:** no memory of "lessons" and no automatic tuning of its own
  prompts.

## How a feature is judged

A feature belongs here when it makes one of the workflow's practices (specs, TDD, review,
security, verification, a clean PR) more reliable or more complete. It does not belong when it
duplicates the harness, makes the work longer without a measurable gain, or serves a few users
who can add it themselves.
