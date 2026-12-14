---
name: gh-build
description: Stage build - the orchestrated pipeline TDD code (scaffold once, then RED, GREEN, REFACTOR, gate-task per task) then review (plus ui-reviewer for UI components), security (if approved) and autotests with load tests in parallel (if approved). Machine gates only; lane L gets one checkpoint after the first task; the owner sees the code at G4.
argument-hint: "[task number]"
disable-model-invocation: true
---

Precondition: `.claude/phase` is `build:*`, the change's `test-plan.md` is accepted (G2b), or the
change is lane S prepared by `/gh-fix`. Otherwise stop.

You are the **orchestrator**: subagents write; you switch stages, check results against the
files, save their reports, keep `tasks.md` current and report to the owner in cards. Give each
subagent the change name, its task(s) with scenario IDs and test-plan rows, the design
sections it needs, **the profile of the component it works on**
(`.claude/gh/profiles/<profile>.md`: layers, test levels, what the quality keys mean), and the
documents language for its report (`owner.documents`).
Read the build mode from `test-plan.md`, the stages to run with
`python3 -I .claude/gh/scripts/trace_check.py stages --change <name>` (the `stages.*` rows of its
*Quality decisions*), and the TDD cycle with `python3 -I .claude/gh/scripts/gh_quality.py get
process.tdd_cycle --change <name>`. Logs go to
`docs/build/<name>/` (`make -f .claude/gh/gh.mk gate-task > docs/build/<name>/gate-task-<task>.log 2>&1`); chat
gets one line per gate.

**Trust files, not reports.** Every subagent ends with a status: `DONE`; `DONE_WITH_CONCERNS`
(read the concerns before going on); `NEEDS_CONTEXT` (answer from the documents and resume it
with SendMessage, or ask the owner); `BLOCKED` (stop, tell the owner). "Done" is a claim:
check it against the diff, the log and a gate you run yourself before marking anything `[x]`.

**Rulings.** Small calls you make without the owner — an ambiguity a sensible builder settles
without changing what gets built, a refused review finding, an order of tasks — go one line
each into `<change dir>/notes/rulings.md` (`R<k>: <date> <stage> — <the call> — <why>`) instead
of a question. Anything that changes behaviour, the contract, the plan, a threshold or the
stack is not a ruling: ask. The rulings are listed on the G3 and G4 cards so the owner can
overturn them.

**A linter or type-checker rule that clashes with the design is a ruling, not an owner
question** (never ask the owner about rule codes). Settle it, then record it:
- *rename to satisfy the rule* when the name is not part of the contract — e.g. ruff N818
  wants an `Error` suffix on an exception the design named `InsufficientFunds` → `InsufficientFundsError`
  (update `design.md` notes only if a later reader would look for the old name);
- *a rule exception for one folder* when the rule does not fit that code — e.g. S311 for a
  seeded `random` in a simulator, S603 for `subprocess` in autotests: write an ADR
  (`openspec/adr/`, for the team: which rule, where, and why the code is right as it is; no
  ruling, guard or `suppressions.txt` in it) and a line in
  `.claude/gh/suppressions.txt` citing it (`sim/*   # ADR-0007: seeded random, not crypto`),
  then the subagent adds the inline suppression in that folder. Suppressions still need an
  ADR; there is no other way past the guard. If the guard refuses the ADR or the
  `suppressions.txt` line in this stage, never work around it: put the ruling with the ADR
  text in `notes/rulings.md` and tell the owner it is blocked (one line, plain words, no rule
  codes);
- *the same fix in a protected interface* (the name sits in `.claude/protected-interfaces.txt`):
  the rename is still a ruling, but `implementer` may not make it — `printf
  'build:scaffold\n' > .claude/phase`, `domain-scaffolder` makes the rename only, then back
  to the stage you were in;
- *a library already in the approved stack* (`.claude/gh/PROJECT.md` → *Approved stack*, or
  already installed as a dependency of one) — e.g. reading YAML with the parser a test tool
  already pulls in — instead of adding a new one.
What changes behaviour, the contract (a renamed field or error code in `api/openapi.yaml`)
or the stack (a new dependency) still goes to the owner.

Resume from the stage in `.claude/phase`. `$ARGUMENTS` picks the task (iteratively), else the
first unchecked task in `tasks.md`.

## 1. build:code

1. **Scaffold, once per change** — `printf 'build:scaffold\n' > .claude/phase`; run
   `domain-scaffolder` for the whole change (every interface `design.md` names). Check its
   output against `design.md`; append the interface files it lists to
   `.claude/protected-interfaces.txt` through the shell. Skip when the change adds no interface
   (lane S usually) and when it is already done (resume, or a fix round).

**Lookahead (drafts in the background).** Right after the scaffold, start `autotest-writer`
and `loadtest-writer` with `run_in_background` (each only if its stage is approved), brief
`draft`: they write the scenarios from the delta specs and `api/openapi.yaml` only, black-box,
and run nothing yet. The guard lets them write their paths in any build stage. Do not wait for
them; step 4 finishes and runs what they drafted. The same goes for any wait on the owner
(T14 and similar): what does not depend on the answer runs meanwhile.

Then per task (iteratively) or for all tasks at once (at-once). With TDD cycle **`test`**
steps 2–3 run per test-plan row inside the task: `test-writer` gets one row (the guard
refuses two tests in one write) → check it fails → `implementer` makes only that test pass
(`make -f .claude/gh/gh.mk gate-fast`) → the next row; continue the same two agents with SendMessage between rows
instead of starting new ones; step 4 once at the end of the task. With **`task`** (default)
steps 2–3 run once per task:

2. **RED** — `printf 'build:red\n' > .claude/phase`; run `test-writer`. Check that every
   scenario and test-plan row of the task has a test carrying its scenario ID, and that the
   suite fails for the right reason (an assertion or the scaffold's failing stub, not import,
   compile or syntax errors). **Every new test fails**: a new test that passes at RED tests
nothing new — back to `test-writer` to fix or drop it (dropping a plan row is T14). Save the
run to a log. **UI components:** component tests, accessibility checks (axe on every screen
and state of the plan) and E2E of the flows are written here like any test and fail first.
Visual-regression baselines are the one exception (WORKFLOW.md section 3): `test-writer`
records them through `make` only for screens the owner approved (the G2a prototype or a
checkpoint), at every breakpoint of the plan, and says so in its report; it never records a
baseline of a screen that does not match the prototype yet.
3. **GREEN + REFACTOR** — `printf 'build:green\n' > .claude/phase`; run `implementer`
   (minimum code for the failing tests — over-implementation is caught by review). If it
   reports a wrong test with proof (the spec, plan row or contract it contradicts) → **test fix
   in GREEN** (WORKFLOW.md section 3): `printf '<test path>\n' > .claude/test-fix`, run
   `test-writer` with the defect and the proof, `rm .claude/test-fix`, a ruling line, then
   `implementer` again; a report without proof, or one that would weaken an assertion → ask the
   owner; if an interface, the contract or
   the test plan must change → stop and ask the owner for **T14** (`/gh-design`).
4. **Gate** — `make -f .claude/gh/gh.mk gate-task` (for UI components the project's `test` target includes visual
   regression at the agreed breakpoints, the axe checks and the performance budgets of the
   plan — bundle size, Web Vitals in a lab run, startup or frame time — as fixed with the
   skeleton). Red → back to the agent that owns the failure. **Escalation:** after two red
   gate-task runs in a row on the same task where the implementer owns the failure, run
   `implementer` once more on the stronger model — the Agent tool's `model` set to
   `python3 -I .claude/gh/scripts/gh_models.py get escalation` — and add one line to
   `notes/rulings.md` (task, the two gate logs, the model). Green → mark the
   task `[x]` in `tasks.md` with the log path.

Iteratively: one line per finished task (task, gate line, next task) and continue. At-once: one
card after the single gate-task.

**Checkpoint C1 (lane L, iteratively, after the first task only).** Stop with a short card:
what now works end to end, how to try it (one or two commands), what the next tasks add. UI
components: screenshots of the new screens next to the prototype. **game**: the playtest
checkpoint — a build the owner plays, with what to try and the open feel questions of
`notes/gdd.md` (`profiles/game.md`); the answers are rulings or, if they change behaviour,
T15. The
owner answers "continue", or redirects: a design change is **T14** (`/gh-design`), a spec
change **T15** (`/gh-shape`). Not a gate: nothing is recorded and no code is reviewed. Lanes S
and M, and at-once, have no checkpoint.

## 2. build:review (T6)

All tasks `[x]` and gate-task green → `printf 'build:review\n' > .claude/phase`; run
`reviewer` with the change name and the diff base (the merge base with the base branch). When
the change touches a UI component (`web`, `mobile`, `desktop`), run `ui-reviewer` **in
parallel** (two Agent calls in one message): it starts the app, takes screenshots of every
screen and state at every breakpoint, compares them with the approved prototype (or Figma)
and checks the UI packs. Save the reports as `docs/build/<name>/review-<n>.md` and
`docs/build/<name>/ui-review-<n>.md`; findings of both are handled the same way. Must-fix findings — including code no test or design line
requires (*minimal implementation*) — become tasks `R-n` in `tasks.md` (T7) and go back to
step 1 (code → implementer, tests → test-writer); brief each finding with the spec
requirements and test-plan rows it touches, so the fix does not break another scenario. The agent checks each finding before acting
and may refuse one with evidence; you decide: accept the refusal (a ruling, the finding is
closed in the report) or send it back once with the reviewer's answer; still disputed → the
owner. Should and
nit stay in the report for G4. Repeat until review has no must-fix; after 2 rounds without
that, stop and ask the owner (the same limit as fix rounds after verify). Clean (T8) → the first approved of security and e2e; neither
approved → Done.

## 3. build:security (T8, only if approved)

`printf 'build:security\n' > .claude/phase`. Collect candidates `C-n` in
`docs/build/<name>/security-candidates-<n>.md` from:
1. `/insecure-defaults:audit` with the scope given as **paths**, never prose: the files of
   `git diff --name-only <base>...HEAD` under the code globs of `.claude/gh/paths.ini`;
2. `/static-analysis:semgrep-scan` with `{"target": "<abs src path>", "mode": "important-only",
   "out": "<abs path>/docs/build/<name>/semgrep-<n>"}` (if Semgrep cannot run, record a coverage
   gap);
3. the `sharp-edges` skill on the same scope;
4. the `security-auditor` agent (rules, invariants of `openspec/security-model.md`, edge cases);
5. every kit in `.claude/gh/PROJECT.md` → *Security kits*: follow its *Run in build:security* steps from
   `.claude/gh/security-kits.md` on the change's scope, reading the vendored skill files as the
   method (never enabling them as plugins); their findings are candidates like any other.
   Name each kit in the report's scope and coverage.

Verify every candidate with the **fp-check method**, read from the vendored files (the plugin
itself is off: its global Stop hooks loop): `.claude/gh/vendor/trailofbits/plugins/fp-check/skills/fp-check/SKILL.md`,
then `references/standard-verification.md` — or `references/deep-verification.md` when
`.claude/gh/PROJECT.md` → *Rule packs* enables a `domain/fintech` or `domain/crypto` pack (Depth: deep,
every candidate on the deep route) — plus `gate-reviews.md`, `false-positive-patterns.md`,
`bug-class-verification.md` and `evidence-templates.md`. A standard candidate escalates to deep
at the method's two checkpoints. On the deep route, phases 1, 2 and 4 may run as parallel
`general-purpose` agents briefed with `agents/data-flow-analyzer.md`,
`agents/exploitability-verifier.md` and `agents/poc-builder.md` of the same plugin; impact,
devil's advocate and the gates stay with you. Write `docs/build/<name>/security-<n>.md` in the
format at the top of `.claude/gh/scripts/security_check.py` (scope and coverage; per candidate route,
verdict, the method's sections, 7 or 13 devil's-advocate answers, the six gates, the 13-item
checklist; severity, location and fix for a true positive; exploit chains; counts), then
`make -f .claude/gh/gh.mk gate-security > docs/build/<name>/gate-security-<n>.log 2>&1` until it passes —
it is the only completeness check, no hook asks again. Confirmed findings → tasks `S-n` → steps 2–4, then `reviewer` on **the fix
diff only** (T9; its must-fix go back the same way). No confirmed findings → no new review, next
stage (T10).

## 4. build:e2e (only the approved writers)

`printf 'build:e2e\n' > .claude/phase`. Run (or, if they drafted ahead, continue with
SendMessage) `autotest-writer` and `loadtest-writer` **in
parallel** (two Agent calls in one message), each only if its stage is approved, and each
reads the profile for what its stage means (`autotest-writer`: black-box through the API, or
E2E through the UI for UI profiles; `loadtest-writer`: load scenarios, or the performance
budgets for UI, game and smart-contract profiles). Then a smoke run: autotests collect and run
against the running system; load scenarios run briefly with the
invariant check. No full run here — that is verify.

## Done (T11)

`printf 'verify\n' > .claude/phase`. One line in chat (tasks done, review and security
verdicts with report paths, what e2e wrote, the rulings so far: count, file), then **go
straight on with verify**: read `.claude/skills/gh-verify/SKILL.md` and do its steps in this
session. T11 and T12 are automatic: do not stop to ask the owner anything between the last
approved build stage and the verify card, and never ask whether to commit first. Intermediate
commits on the change's branch happen only when the owner asks or at a gate; release squashes
the branch into one commit anyway (`/gh-release`).
The owner's next stop is the verify card (PASS → `/gh-release`, or G3). Lane S: what differs
is in `/gh-fix` section A.
