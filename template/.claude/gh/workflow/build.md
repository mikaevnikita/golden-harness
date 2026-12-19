# Build pipeline

Part of `.claude/gh/WORKFLOW.md`, read on demand: by `/gh-build` (and `/gh-fix`, `/gh-chore`, which use its steps) at their start, by `planner` for the build modes and waves, by `merger` for `build:merge`. Transitions (T5–T15): `.claude/gh/workflow/stages.md`. Rules named by number (rule 5) and sections (§5) are those of `.claude/gh/WORKFLOW.md`, which is always loaded.

1. **build:code** = `build:scaffold` **once for the whole change** (domain-scaffolder: every
   interface design.md names, signatures, stub bodies that fail) → then per task `build:red`
   (test-writer) → `build:green` (implementer) → REFACTOR → `make -f .claude/gh/gh.mk gate-task`. Mode from the
   test plan: **iteratively** (one task at a time through red → green → gate), **at-once**
   (RED all, GREEN all, one gate-task) or **waves** (`medium` and `large` by default, when the tasks do not overlap). In waves the planner
   slices the work vertically with little file overlap and puts the common work (configs,
   dependency manifests, shared migrations, wiring, shared types) into a foundation task built
   first, alone. `trace_check.py waves` groups the tasks by `blocked by:`, `Files:` and
   `Parallel with:` of `tasks.md` into waves of at most `build.wave_width` tasks (default 4,
   `gh_quality.py`); tasks whose `Files:` overlap go to different waves unless they name each
   other in `Parallel with:` (a small overlap that merges; the plan review shows the waves and the
   overlaps). A wave of two or more tasks is built in git worktrees, one per task, branched from
   the change's branch after the previous wave (`.claude/worktrees/`, local, removed after the
   merge; `trace_check.py waves --write <n>`): all test-writers in parallel, then all
   implementers in parallel, each in its worktree running `gate-fast` on its task's files. The
   guard limits each agent to the files of one task, bound at its first write and released when
   the agent stops. Then **build:merge**: `gh_wave.py merge` merges the branches into the
   change's branch in task order; the project's merge configuration (`.git/info/attributes`,
   merge drivers, regeneration targets in `commands.mk`) merges what it can, the `merger` agent
   the rest. A task the merger cannot merge reliably is `BLOCKED`: it is dropped from the merge
   and built again in sequence on the merged branch, without asking the owner. The merged tests
   must match their seal and the sum of the test counts; one gate-task runs on the merged
   result (a break goes back to the merger). A new dependency is known at the plan review and goes into the
   foundation task; a wave agent that needs one stops with `NEEDS_CONTEXT`.
   Integration tests on one database get a schema per agent or run one by one in the wave's gate-task (`.claude/gh/skeleton.md`). TDD cycle `test` (chosen at the plan review): inside a task, RED → GREEN
   one test-plan row at a time, the same two agents continued. Every subagent ends with a
   status (`DONE`, `DONE_WITH_CONCERNS`, `NEEDS_CONTEXT`, `BLOCKED`; a reply that stops with
   work left undone is `BLOCKED` or `NEEDS_CONTEXT`, never `DONE`); the orchestrator proves a
   `DONE` with one gate-task run of its own before marking the task (no re-read of the diff,
   no extra checking agent). After two red gate-task runs in a
   row on one task by the implementer's fault, it reruns `implementer` once on the stronger
   model (`gh_models.py get escalation`) and records a ruling. A question for the owner holds
   only its task and the tasks behind it (`gh_wave.py wait`); the rest is built, the stage
   stays in build, and the replan (T14) comes after the answer. A watchdog
   (`gh_timing.py watch` under the Monitor tool) names a subagent whose transcript has not
   grown for 10 minutes; the orchestrator stops it, starts the step again and tells the owner.
2. **Interim demo** (`large` lane, iteratively or waves): after the first task (waves: the first wave), a card with what now works end
   to end and how to try it; the owner says "continue" or redirects (T14 / T15). Not an approval:
   nothing is recorded, the owner does not review code. For a UI component the card shows the
   screens (screenshots); for a game it is the **playtest checkpoint**: the owner plays the
   build (`profiles/game.md`).
3. **build:review** — review and security side by side. `reviewer`, two axes: Standards (`WORKFLOW.md`, the rule packs, architecture) and
   Spec (the change's delta specs), plus
   **minimal implementation**: code that no check of `acceptance.md` (through its tests), no
   technical test of the plan and no design line requires is must-fix, cut rather than covered. When the
   change touches a UI component, `ui-reviewer` runs beside it: screenshots of every screen
   and state compared with the approved prototype (or Figma) and the UI packs. **Security** (if approved)
   starts at the same moment, in the same stage: Trail of Bits plugins, the enabled security
   kits (`.claude/gh/security-kits.md`) and `security-auditor` collect candidates; each is
   verified with the fp-check method read from `.claude/gh/vendor/` (standard; deep with a
   fintech or crypto pack), and `make -f .claude/gh/gh.mk gate-security` checks the report is
   complete. Review and security start only when every build task is `[x]` (in waves: the last
   wave merged and its gate-task green). `make -f .claude/gh/gh.mk gate-review`
   then checks the evidence of every finding: a must-fix that does not quote its line is
   **unproven** and does not block. The reviewers' prompts list what never blocks (style,
   speculative performance, "what if" with no trigger, invented requirements); a defect the
   base already had goes to the report's `## Pre-existing` list, never a finding, and the
   acceptance card names it as a follow-up. A dependency the change adds or upgrades is checked against
   its changelog and the lock-file diff; the planner gives each upgrade its own task. **One fix round
   for both, one pass:** proven must-fix review findings become tasks `R-n`, confirmed
   security findings `S-n`; together they go back to build:code (code to implementer, tests
   to test-writer), each with the spec requirements and test-plan rows it touches, and the gates check the fixes. No second
   review round and no review of the fix diff — **except** with a `domain/fintech` or
   `domain/crypto` pack: `security-auditor` then checks the diff of the security fixes once
   (`fix-check`). A fix round after verify does not run review again either. Autotests and
   load do not start before both are closed.
4. **build:e2e** — `autotest-writer` ∥ `loadtest-writer`, each only if its stage is approved;
   `securitytest-writer` beside them only when the change's `test-plan.md` → `## Security tests`
   has the owner's `Decision: yes`. **Security tests** are prompt-injection regression tests
   for an LLM feature, in their own path group `securitytests` (`securitytests/`), black-box
   against the app started locally — never an external or production system. They are offered
   in the plan review only when the `llm` kit or an `llm-app/` pack is on, as a separate question, off by
   default: no lane and no project default turns them on, and the guard refuses the group in a
   change without the yes. They run in verify beside the autotests (`gate-securitytests`).
5. **Straight into verify** (T11, T12 auto): when the last approved build stage is done,
   `/gh-build` switches to `verify` and does the `/gh-verify` steps in the same session —
   no question to the owner in between, no question about committing (release squashes the
   change's branch into one commit). The owner's next stop is acceptance; verify findings are fixed in
   automatic rounds first (T13). A verify that never ran is not
   skipped at release: `/gh-release` offers the full verify or a fast one (`gate-verify-fast`:
   every scenario has a test and the planned tests ran and passed), full recommended. A lane
   with `verify = trace` (`small`) always runs the fast one.
