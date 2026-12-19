---
name: gh-build
description: Stage build - TDD per task (scaffold, RED, GREEN, REFACTOR, gate-task), then review and security side by side with one fix round, then autotests and load tests if approved. Machine gates only; the owner sees the code at acceptance.
argument-hint: "[task number]"
disable-model-invocation: true
---

**First**, read `.claude/gh/workflow/stages.md` (stages, lanes, transitions, owner stops) and `.claude/gh/workflow/state.md` (state, guard, rulings, done gate) and `.claude/gh/workflow/build.md` (the pipeline); they are not in your context. Read the rule packs listed in `.claude/gh/PROJECT.md` → *Rule packs* for the components the change touches; `.claude/gh/workflow/gates.md` when a gate needs explaining.

Precondition: `.claude/phase` is `build:*`, the change's `plan.md` is accepted at the plan
review (and at the contract and domain review, when the change has one), or the change is a
bug lane change prepared by `/gh-fix`. A chore lane change is built by `/gh-chore` (no RED, no
verify); it uses sections 1 and 2 only where that skill says. Otherwise stop.

You are the **orchestrator**: subagents write; you switch stages, check results against the
files, save their reports, keep `tasks.md` current and report to the owner in cards. Give each
subagent the change name, its task(s) with scenario IDs and test-plan rows, the design
sections it needs, **the profile of the component it works on**
(`.claude/gh/profiles/<profile>/architecture.md`, `test-levels.md`, `quality-keys.md` beside it), and the
documents language for its report (`owner.documents`).
Read the build mode from `test-plan.md`, the stages to run with
`python3 -I .claude/gh/scripts/trace_check.py stages --change <name>` (the `stages.*` rows of its
*Quality decisions*; the lane only set their starting values at the start of shape, so the approved rows rule:
the small lane usually has no security, autotests or load), the TDD cycle with `python3 -I
.claude/gh/scripts/gh_quality.py get process.tdd_cycle --change <name>`, and the lane's steps
with `gh_quality.py lane get steps` (`interim-demo` and `build:merge` below). Logs go to
`docs/build/<name>/` (`make -f .claude/gh/gh.mk gate-task > docs/build/<name>/gate-task-<task>.log 2>&1`); chat
gets one line per gate.

**Trust files, not reports.** Every subagent ends with a status: `DONE`; `DONE_WITH_CONCERNS`
(read the concerns before going on); `NEEDS_CONTEXT` (answer from the documents and resume it
with SendMessage, or ask the owner); `BLOCKED` (its task waits for the owner, *Questions* below). A reply with no status
that leaves work undone counts as `BLOCKED`, not done. "Done" is a claim, and
its proof is one `gate-task` run of your own (step 4, *Gate*): green → mark the task `[x]`;
red → back to the agent with the failing lines. Do not re-read the diff yourself and do not
start another agent to check it: the gate holds the tests, the tamper check and the
thresholds, and review comes once, after build.

**Watchdog: a subagent that makes no progress.** While build subagents run, keep a watch
with the Monitor tool: the command `python3 -I .claude/gh/scripts/gh_timing.py watch --minutes
10`, the longest timeout the tool allows, and a description such as "build subagents with no
progress"; start it again when it expires and a subagent still runs. It prints a line
`STALLED <agent id> <name> …` when a running subagent's transcript has not grown for 10
minutes while it waits for the model (20 while its own command runs, such as a long build).
Then stop that subagent with TaskStop (its agent ID), run `python3 -I
.claude/gh/scripts/gh_timing.py stopped <agent id>` (it frees its wave task), start the same
step again with a new agent, the same brief and "resume: read what is already on disk", and
tell the owner in one line: which agent, which task, how long it was silent. A step that
stalls a second time is `BLOCKED`: its task waits for the owner (*Questions* below).
`gh_timing.py idle` shows how long each running subagent has been silent.

**Rulings.** Small calls you make without the owner — an ambiguity a sensible builder settles
without changing what gets built, a refused review finding, an order of tasks — go one line
each into `<change dir>/notes/rulings.md` (`R<k>: <date> <stage> — <the call> — <why>`) instead
of a question. Anything that changes behaviour, the contract, the plan, a threshold or the
stack is not a ruling: ask. The rulings are listed on the acceptance card so the owner can
overturn them.

**A linter or type-checker rule that clashes with the design is a ruling, not an owner
question** (never ask the owner about rule codes). Settle it, then record it:
- *rename to satisfy the rule* when the name is not part of the contract — e.g. ruff N818
  wants an `Error` suffix on an exception the design named `InsufficientFunds` → `InsufficientFundsError`
  (rename it in `design.md` too, through *Amend* below, when a later reader would look for
  the old name);
- *a rule exception for one folder* when the rule does not fit that code — e.g. S311 for a
  seeded `random` in a simulator, S603 for `subprocess` in autotests: write an ADR
  (`openspec/adr/`, for the team: which rule, where, and why the code is right as it is; no
  ruling, guard or `suppressions.txt` in it) and a line in
  `.claude/gh/suppressions.txt` citing it (`sim/*   # ADR-0007: seeded random, not crypto`),
  then the subagent adds the inline suppression in that folder. Suppressions still need an
  ADR; there is no other way past the guard. In build both files are written through
  *Amend* below (`amend design --files openspec/adr/<n>-<slug>.md .claude/gh/suppressions.txt`);
- *the same fix in a protected interface* (the name sits in `.claude/protected-interfaces.txt`):
  the rename is still a ruling, but `implementer` may not make it — `printf
  'build:scaffold\n' > .claude/phase`, `domain-scaffolder` makes the rename only, then back
  to the stage you were in;
- *a library already in the approved stack* (`.claude/gh/PROJECT.md` → *Approved stack*, or
  already installed as a dependency of one) — e.g. reading YAML with the parser a test tool
  already pulls in — instead of adding a new one.
What changes behaviour, the contract (a renamed field or error code in `api/openapi.yaml`)
or the stack (a new dependency) still goes to the owner.

**Amend: a document fix during build.** When a ruling needs a line in `design.md`, an ADR,
`.claude/gh/suppressions.txt`, or a delta spec corrected where it contradicts the design or
itself without changing what the owner approved (a name, a typo, the same status code written
two ways), open a window for exactly those files:
`python3 -I .claude/gh/scripts/gh_phase.py amend design|spec --files <paths> --reason "<the
ruling>"` (run it as its own command). It works only from `build:*`, switches to `build:amend`,
lets you (not the subagents) write only the named files, and records the ruling itself in
`notes/rulings.md`. Make the edit, then `python3 -I .claude/gh/scripts/gh_phase.py amend done`
returns to the stage you were in. After a **design** amend check the amended files against the
delta specs and `api/openapi.yaml` yourself (and `make -f .claude/gh/gh.mk gate-contract` when
the contract changed): every mismatch (e.g. 422 in the design, 409 in the spec) is fixed before
the build goes on — by another amend, or by the owner if it changes behaviour. Documents and `.claude/phase` change only
through `gh_phase.py`, because the guard reverts shell writes into protected documents (`sed -i`, `python3 -`,
heredocs) and a stage written back to shape or design by hand; going back with the owner
(T14, T15) is `gh_phase.py set <stage> --reason "<the owner's words>"`. A change of behaviour,
the contract or the plan is never an amend: ask the owner.

**Questions: only the task waits.** A question for the owner about one task (a change of the
design or the plan, T14; a new dependency; a test fix without proof; a `NEEDS_CONTEXT` or
`BLOCKED` the documents do not settle) stops that task and the tasks behind it, not the build.
The stage stays where it is:
1. `python3 -I .claude/gh/scripts/gh_wave.py wait <task> --change <name> --question "<the
   question>"`, and one chat line with the question and your recommendation. No card yet: a
   card waits for the answer and stops all work.
2. Build the rest. `gh_wave.py waiting --change <name>` lists the tasks held behind the
   waiting one; skip them (iteratively and at-once). In waves `trace_check.py waves` marks
   them `held` and `--write` leaves them out; a held task of the wave that runs now gets no
   further agent, and `gh_wave.py merge --skip <task>` keeps it out of the merge.
3. Ask with the owner's card only when nothing else can run (every open task is held, or the
   build would go on to review); put every waiting question on that one card. An answer the
   owner types earlier in chat counts as well.
4. After the answer, at a safe point (no wave running: merged, gate green and cleared; or
   the current task done): an answer that changes the design or the plan is **T14**
   (`/gh-design`; it runs without a second card when the plan does exactly what the owner
   chose), any other answer is a ruling. Then `gh_wave.py answered <task> --change <name>`
   and build the task and those behind it.

Resume from the stage in `.claude/phase`. `$ARGUMENTS` picks the task (iteratively), else the
first unchecked task in `tasks.md`.

## 1. build:code

1. **Scaffold, once per change** — `printf 'build:scaffold\n' > .claude/phase`; run
   `domain-scaffolder` for the whole change (every interface `design.md` names). Check its
   output against `design.md`; append the interface files it lists to
   `.claude/protected-interfaces.txt` through the shell. Skip when the change adds no interface
   (the bug lane usually) and when it is already done (resume, or a fix round).

**Lookahead (drafts in the background).** Right after the scaffold, start `autotest-writer`
and `loadtest-writer` with `run_in_background` (each only if its stage is approved), and
`securitytest-writer` when `trace_check.py stages --change <name>` lists `securitytests`, brief
`draft`: they write the scenarios from the delta specs and `api/openapi.yaml` only, black-box,
and run nothing yet. The guard lets them write their paths in any build stage. Do not wait for
them; step 4 finishes and runs what they drafted. The same goes for any wait on the owner
(*Questions* above): what does not depend on the answer runs meanwhile.

Then per task (iteratively), for all tasks at once (at-once), or per wave (waves, below). With TDD cycle **`test`**
steps 2–3 run per test-plan row inside the task: `test-writer` gets one row (the guard
refuses two tests in one write) → check it fails → `implementer` makes only that test pass
(`make -f .claude/gh/gh.mk gate-fast`) → the next row; continue the same two agents with SendMessage between rows
instead of starting new ones; step 4 once at the end of the task. With **`task`** (default)
steps 2–3 run once per task:

2. **RED** — `printf 'build:red\n' > .claude/phase`; run `test-writer`. Check that every
   scenario and test-plan row of the task has a test carrying its scenario ID, and that the
   suite fails for the right reason (an assertion or the scaffold's failing stub, not import,
   compile or syntax errors). **Every new test fails**: a new test that passes at RED tests
nothing new — back to `test-writer` to fix or drop it (dropping a plan row is T14). The
machine check: `test-writer` ends RED with `make -f .claude/gh/gh.mk gate-red TASK=<id>`
(waves: plus `GH_FILES="<files>"`), which runs the tests into
`docs/build/<change>/red-<id>.log`, passes only when the run failed with failing tests named in
the log (not a crash or a compile error; output it cannot read passes with a note, then read
the log's tail) and **seals the tests** (`docs/build/<change>/tests.seal.json`). From then on
`gate-task` and `gate-verify` fail when a sealed test changed, was added or was deleted
outside RED. **UI components:** component tests, accessibility checks (axe on every screen
and state of the plan) and E2E of the flows are written here like any test and fail first.
Visual-regression baselines are the one exception (WORKFLOW.md section 3): `test-writer`
records them through `make` only for screens the owner approved (the prototype shown at the plan
review, or an interim demo), at every breakpoint of the plan, and says so in its report; it never records a
baseline of a screen that does not match the prototype yet.
3. **GREEN + REFACTOR** — `printf 'build:green\n' > .claude/phase`; run `implementer`
   (minimum code for the failing tests — over-implementation is caught by review). If it
   reports a wrong test with proof (the spec, plan row or contract it contradicts) → **test fix
   in GREEN** (WORKFLOW.md section 3): `printf '<test path>\n' > .claude/test-fix`, run
   `test-writer` with the defect and the proof, then `python3 -I .claude/gh/scripts/tamper_check.py
   seal --change <change>` (reseals only the listed test and refuses a fix that drops a test or
   an assertion), `rm .claude/test-fix`, a ruling line, then `implementer` again; a report without proof, or one that would weaken an assertion → ask the
   owner; if an interface, the contract or
   the test plan must change → the task waits for the owner's **T14** (*Questions* above).
4. **Gate** — `make -f .claude/gh/gh.mk gate-task` (for UI components the project's `test` target includes visual
   regression at the agreed breakpoints, the axe checks and the performance budgets of the
   plan — bundle size, Web Vitals in a lab run, startup or frame time — as fixed with the
   skeleton). gate-task starts with `gate-tamper` (WORKFLOW.md section 3, *Sealed tests*),
   against the base the guard recorded when the stage first entered build. A finding goes back to the agent that made it; a finding the change really needs (a test
   the plan drops after T14, a test moved and its old file removed) is accepted by a ruling:
   `python3 -I .claude/gh/scripts/tamper_check.py allow --change <change> --id <id> --reason
   "<why>"` (the main session only; listed on the acceptance card). Red → back to the agent
   that owns the failure. **Escalation:** after two red
   gate-task runs in a row on the same task where the implementer owns the failure, run
   `implementer` once more on the stronger model — the Agent tool's `model` set to
   `python3 -I .claude/gh/scripts/gh_models.py get escalation` — and add one line to
   `notes/rulings.md` (task, the two gate logs, the model). Green → mark the
   task `[x]` in `tasks.md` with the log path.

Iteratively: one line per finished task (task, gate line, next task) and continue. At-once: one
card after the single gate-task.

**Waves** (build mode `waves`: the medium and large lanes, when the plan has tasks that do not
overlap; each wave ends in `build:merge`). `python3 -I .claude/gh/scripts/trace_check.py waves --change
<change>` prints the waves: at most `build.wave_width` tasks each (`gh_quality.py get
build.wave_width`); tasks whose `Files:` overlap share a wave only when `Parallel with:` lets
them, and its `overlap:` lines name the shared files. The foundation task runs first, alone.
Per wave, its unfinished tasks only:
- `python3 -I .claude/gh/scripts/trace_check.py waves --change <change> --write <n>` writes
  `.claude/wave`. A wave of two or more tasks gets one git worktree per task: the change's
  branch is committed first (a work commit, squashed at release), and the command prints
  `worktree <task>: .claude/worktrees/<name>`. A one-task wave runs in the main checkout like a
  task of iteratively. In a worktree the guard lets each test-writer and implementer write only
  its task's `Files:`; the main checkout is closed to them while worktrees exist.
- **RED** — `build:red`; start one `test-writer` per task **in one message** (parallel). Each
  brief names its task, its files and the **absolute path of its worktree**: the agent edits
  files under that path and runs every command as `cd <worktree> && …`; it checks RED with
  `make -f .claude/gh/gh.mk gate-red TASK=<id> GH_FILES="<files>"`. Then check step 2 for
  every task of the wave.
- **GREEN** — `build:green`; one `implementer` per task in one message, the same way; a test
  fix stops only that task's agent (step 3). A wave agent that needs a new dependency stops
  with `NEEDS_CONTEXT`: its task waits for the owner (rule 5, *Questions* above); the
  dependency goes into a task of its own.
- **Merge** — `printf 'build:merge\n' > .claude/phase`; `python3 -I
  .claude/gh/scripts/gh_wave.py merge --change <change> > docs/build/<change>/merge-<n>.log
  2>&1`. It commits each worktree, then merges the branches into the change's branch in task
  order; the merge configuration of `.git/info/attributes` and the regeneration targets do
  what they can. Exit 0: every branch is in. Exit 2: a conflict; the log names the task and
  the files. Run `merger` with the change, the wave, the task, the files and the log; it
  resolves them and `git add`s them; then `gh_wave.py merge --continue`. Exit 1: the merged
  tests break the seal (a side dropped, a test count that does not add up): `merger` again
  (both sides whole), then `gh_wave.py merge` again.
- **BLOCKED** — the merger cannot merge a task reliably: `gh_wave.py merge --skip <task>`
  drops it (its seal is removed) and merges the rest. Add a ruling line; after the wave, build
  that task again in sequence in the main checkout (steps 2–4 on the merged branch). The owner
  is not asked.
- **Gate** — one `make -f .claude/gh/gh.mk gate-task` on the merged result (step 4; integration
  tests on one database run here when the project keeps them out of `gate-fast`, `PROJECT.md`
  → *Commands*). Red where each side was green (a duplicate name, a renumbered reference) →
  `merger` with the log, then the gate again; a fix that needs a behaviour or test change is
  `BLOCKED`: that task goes back to step 3 in sequence on the merged branch. Red in one task's
  own code → back to that task's implementer, in the main checkout.
- Green → `python3 -I .claude/gh/scripts/trace_check.py waves --change <change> --clear`
  (removes the worktrees and the wave's branches), mark every merged task `[x]` with the log
  path, one line (wave, tasks, gate line), then the next wave from RED. A task that needs a
  file outside its `Files:` is not worked around: fix its `Files:` line through T14
  (`design:plan`) or build it alone after the wave.

**Interim demo (a lane whose steps have `interim-demo` — the large lane; `python3 -I
.claude/gh/scripts/gh_quality.py lane get steps` — iteratively after the first task only, in
waves after the first wave only).** Stop with a short card:
what now works end to end, how to try it (one or two commands), what the next tasks add. UI
components: screenshots of the new screens next to the prototype. **game**: the playtest
demo — a build the owner plays, with what to try and the open feel questions of
`notes/gdd.md` (`.claude/gh/profiles/game/shape-additions.md`); the answers are rulings or, if they change behaviour,
T15. The
owner answers "continue", or redirects: a design change is **T14** (`/gh-design`), a spec
change **T15** (`/gh-shape`). Not an approval: nothing is recorded and no code is reviewed.
The bug, small and medium lanes, and at-once, have no interim demo.

## 2. build:review (T6): review ∥ security

All tasks `[x]` and gate-task green (waves: the last wave merged and cleared) → `printf 'build:review\n' > .claude/phase`, then start
**in one message** (parallel Agent calls, the long ones with `run_in_background`):
- `reviewer` with the change name and the diff base (the merge base with the base branch);
- `ui-reviewer` with the brief `build` when the change touches a UI component (`web`,
  `mobile`, `desktop`): it starts the app, takes screenshots of every screen and state at every breakpoint, compares
  them with the approved prototype (or Figma) and checks the UI packs;
- **security** (section 3) when `stages.security` is approved: its candidate sources start
  now, beside the reviewers, not after them.
Save the reports as `docs/build/<name>/review-<n>.md`, `docs/build/<name>/ui-review-<n>.md`
and `docs/build/<name>/security-<n>.md`.

**Check the evidence.** When the reviewers and `security-auditor` have handed back, run
`make -f .claude/gh/gh.mk gate-review > docs/build/<name>/gate-review.log 2>&1`
(`review_check.py`): every finding must quote the line it is about, and the quote must be at
its `file:line` (±3) or in the diff. It lists each must-fix as proven or **unproven** (with the
reason) and writes every finding to `docs/build/<name>/review-ledger.jsonl`. An unproven
must-fix does not block: no `R-n`, no security candidate; it stays in the ledger and is counted
on the acceptance card. The gate fails only on a report it cannot read (a bad verdict line, a count
that differs from the blocks, a missing severity, a repeated ID): continue that agent with
SendMessage to rewrite the report in the format (no new review), then run the gate again.

**One fix round for review and security, once per change.** Wait for both. Proven must-fix
review findings — including code no test or design line requires (*minimal implementation*) —
become tasks `R-n`, confirmed security findings tasks `S-n`, all appended to `tasks.md` at
once (T7) and built in **one** pass of step 1 (code → implementer, tests → test-writer; in
waves, `trace_check.py waves` groups them like any task); brief each finding with the spec
requirements and test-plan rows it touches, so the fix does not break another scenario. The
fixes are checked by the gates (`gate-task` green, the same as any task), **not by a second
review**: no new review round, no review of the fix diff. **Exception:** when
`.claude/gh/PROJECT.md` → *Rule packs* enables a `domain/fintech` or `domain/crypto` pack,
run `security-auditor` once more with the brief `fix-check` (the `S-n` findings and the diff
of their fixes only, `docs/build/<name>/security-fix-check.md`): a fix that does not close its
finding or opens a new hole becomes one more `S-n` task, checked by the gates, with no further
review. The agent checks each finding before acting and may refuse one with evidence; you
decide: accept the refusal (a ruling, the finding is closed in the report) or insist (the fix
goes ahead); a dispute you cannot settle from the documents → the owner. Should and nit stay
in the report for acceptance. **Record each outcome** in the ledger:
`python3 -I .claude/gh/scripts/review_check.py outcome --change <name> <F-k|U-k|A-k>
fixed|rejected|wontfix [--note "<R-n, ruling or reason>"]` — `fixed` when its `R-n` (or the
`S-n` of its candidate) is `[x]` with a green gate, `rejected` for a refusal you accept (with
its ruling) or a candidate fp-check proved false, `wontfix` for what is left on purpose.
**Facts decide, review only vetoes:** a green gate is never turned red by an unproven finding,
a should or a nit, and no finding turns a red gate green. When the `R-n` and `S-n` tasks are `[x]` with a green gate (and the
fix-check is clean), or neither found a must-fix (T8) → e2e if approved, else Done. A fix
round after verify (`FIX-n` tasks, T13) skips this section: review and security already ran
on the change, the gates check the fixes.

## 3. Security (in build:review, only if approved)

Runs beside the reviewers (section 2); the stage stays `build:review`. Items 1–3 need the
Trail of Bits plugins loaded: when `/insecure-defaults:audit` is not among this session's
commands, run `python3 -I .claude/gh/scripts/gh_quality.py plugins --change <name>` (it turns
them on), run item 4 and the kits first, then end the turn with a card asking the owner to type
`/reload-plugins` (the owner can type it only after your turn ends); after the reload run items
1–3. If the owner declines, write `- <id> — Skipped: plugins not loaded, owner declined` for
`insecure-defaults`, `semgrep` and `sharp-edges`: a coverage gap the acceptance card names as
"not checked". Collect candidates
`C-n` in `docs/build/<name>/security-candidates-<n>.md` from:
1. `/insecure-defaults:audit <path>`: it takes **one** path (file or directory), never a list
   or prose, so run it once per code root of `.claude/gh/paths.ini` (a `code` glob's directory
   part: `src/*` → `src`, `services/api/src/*` → `services/api/src`) that holds a file of
   `git diff --name-only <base>...HEAD`, and once per such file no code root holds. Record
   every call in the report's scope and coverage as its own line
   `- insecure-defaults — Ran: <path>: <status>` (`<status>` as the command returned it); a
   status other than `findings`, `no-findings-confirmed` or `no-candidates` is a coverage gap
   for that path;
2. `/static-analysis:semgrep-scan` with `{"target": "<abs src path>", "mode": "important-only",
   "out": "<abs path>/docs/build/<name>/semgrep-<n>"}` (if Semgrep cannot run, record a coverage
   gap);
3. the `sharp-edges` skill on the same scope;
4. the `security-auditor` agent (rules, invariants of `openspec/security-model.md`, edge cases):
   only its candidates `gate-review` lists as proven; the unproven ones, and those marked
   `Severity: low` with `Confidence: low`, stay in the ledger;
5. every kit in `.claude/gh/PROJECT.md` → *Security kits*: follow its *Run in the security step* steps from
   `.claude/gh/security-kits/run.md` (its rules first) on the change's scope, reading the vendored skill files as the
   method (never enabling them as plugins); their findings are candidates like any other.
   The baseline kit (secrets, dependencies, a security code review; CodeQL in place of Semgrep
   when CodeQL is in *Approved stack*) runs every time, also when no kit is listed.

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
format at the top of `.claude/gh/scripts/security_check.py`: scope and coverage with one line
per source, `- <id> — Ran: <result>` or `- <id> — Skipped: <reason>`, for `insecure-defaults`,
`semgrep` (or `codeql`), `sharp-edges`, `baseline` and every listed kit (a source with no line
fails the gate; prose such as "no web-api kit run" does not count); per candidate its
`Source:` (`insecure-defaults`, `semgrep`, `sharp-edges`, `security-auditor A-<k>`,
`kit:<id>/<skill>`; every proven, blocking `A-<k>` in `review-ledger.jsonl` must be the source
of a `C-n`), route, verdict, the method's sections, 7 or 13 devil's-advocate answers, the six
gates, the 13-item checklist; severity, location and fix for a true positive; exploit chains;
counts. Then
`make -f .claude/gh/gh.mk gate-security > docs/build/<name>/gate-security-<n>.log 2>&1` until it passes —
it is the only completeness check, no hook asks again. Confirmed findings → tasks `S-n` in the
fix round of section 2, together with the review's `R-n`.

## 4. build:e2e (only the approved writers)

`printf 'build:e2e\n' > .claude/phase`. Run (or, if they drafted ahead, continue with
SendMessage) `autotest-writer`, `loadtest-writer` and `securitytest-writer` **in
parallel** (one Agent call each, in one message), each only if its stage is approved
(security tests: `trace_check.py stages` lists `securitytests`, the owner's yes at the plan review), and each
reads the profile for what its stage means (`autotest-writer`: black-box through the API, or
E2E through the UI for UI profiles; `loadtest-writer`: load scenarios, or the performance
budgets for UI, game and smart-contract profiles). Then a smoke run: autotests collect and run
against the running system; load scenarios run briefly with the
invariant check; security tests run against the app started locally. No full run here — that is verify.

## Done (T11)

`printf 'verify\n' > .claude/phase`. One line in chat (tasks done, review and security
verdicts with report paths, the ledger line of `review_check.py summary --change <name>`, what e2e wrote, the rulings so far: count, file), then **go
straight on with verify**: read `.claude/skills/gh-verify/SKILL.md` and do its steps in this
session. T11 and T12 are automatic: do not stop to ask the owner anything between the last
approved build stage and the verify card, and never ask whether to commit first. Intermediate
commits on the change's branch happen only when the owner asks or at a gate; release squashes
the branch into one commit anyway (`/gh-release`).
The owner's next stop is acceptance (`/gh-release`): verify findings go to the automatic fix
round (`/gh-fix` B), and the owner is asked earlier only when a fix would change something
approved or 2 rounds did not fix it. Bug lane: what differs is in `/gh-fix` section A; chore
lane: `/gh-chore`.
