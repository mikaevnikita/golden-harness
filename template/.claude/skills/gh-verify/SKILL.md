---
name: gh-verify
description: Stage verify - three checkers in parallel (check-acceptance, check-autotests, check-perf; only the approved ones; check-autotests once more for security tests when the owner turned them on), ui-reviewer on the E2E evidence when a UI component changed, plus the full quality gate, report in docs/verify/<change>/round-N/; meanwhile a subagent drafts the release texts in docs/release/<change>/drafts/. PASS goes to release; findings go to an automatic fix round (/gh-fix B, at most 2).
disable-model-invocation: true
---

**First**, read `.claude/gh/workflow/stages.md` (stages, lanes, transitions, owner stops) and `.claude/gh/workflow/state.md` (state, guard, rulings, done gate); they are not in your context. `.claude/gh/workflow/gates.md` when a gate needs explaining.

Precondition: `.claude/phase` is `verify` and every task in `tasks.md` is `[x]`. Otherwise stop.

`/gh-build` runs these steps itself right after the last approved build stage (T11), so the
owner normally never types `/gh-verify`; it is here for a resume or a rerun. Never ask the
owner whether to commit before verifying: release squashes the change's branch into one commit.

1. N = the next free `docs/verify/<name>/round-N/`. Record the commit
   (`git rev-parse --short HEAD`, plus "dirty" if the tree has changes).
2. Approved stages: `python3 -I .claude/gh/scripts/trace_check.py stages --change <name>`. Read the
   profile of every component the change touches (`.claude/gh/profiles/<profile>.md` → *Test
   levels*, *Quality keys meaning*) and pass its name to each checker: for UI components
   `check-autotests` runs the E2E suite through the UI (with the visual-regression and axe
   checks of the plan) and `check-perf` measures the performance budgets (bundle size, Web
   Vitals, startup, frame time, gas) instead of load on several instances.
3. Launch **in one message** (parallel Agent calls), each writing its own file in the round
   directory:
   - `check-acceptance` → `acceptance.md` (always);
   - `check-autotests` → `autotests.md` (if `autotests` approved);
   - `check-perf` → `perf.md` (if `load` approved);
   - `check-autotests`, brief `securitytests` → `securitytests.md` (when `stages` lists
     `securitytests`: the change's `test-plan.md` → `## Security tests` says `Decision: yes`;
     its own Docker Compose project name);
   - `ui-reviewer`, brief `verify`, the round directory → `ui-review.md` (when the change
     touches a UI component: `web`, `mobile`, `desktop`). With `autotests` approved it reads
     the E2E evidence that `check-autotests` writes to `<round>/evidence/`, so start it as soon
     as `check-autotests` hands back, not in this message; without autotests it starts here
     and takes the screenshots itself (its report says so).
   For a stage not approved, write its file yourself: `skipped by owner at the plan review` (security tests: only when the change was asked about them, else no file).
   **Fast verify** (the change's lane has `verify = trace` — `python3 -I
   .claude/gh/scripts/gh_quality.py lane get verify`, the small lane — or the owner chose it at
   `/gh-release`): no checkers, no
   `ui-reviewer` and no `gate-verify`; run `make -f .claude/gh/gh.mk gate-verify-fast` into
   `trace.log`: the quality and tamper checks, every task `[x]`, every scenario has a test, and
   the planned tests ran and passed in the JUnit reports of a fresh test run (`trace_check.py
   results`). Write each other file as `skipped by owner, fast verify` (small lane: `skipped,
   the small lane verifies by trace and test results`), and say so on top of `summary.md`.
   Autotests, security tests and load use separate Docker Compose project names so they do not collide. A
   perf target missed while autotests were running is rerun alone before it counts as FAIL.
4. **Release drafts, in the same message** (one more Agent call, `general-purpose` with
   `run_in_background`; skip it in the bug lane and for a fast verify). Brief it with paths: the
   change, `.claude/skills/gh-release/SKILL.md` steps 1 and 4 as the method, the languages
   (`owner.commits`, `owner.documents`), and the rule that it writes **only**
   `docs/release/<name>/drafts/` (the guard refuses anything else in verify) and runs nothing
   that changes code:
   - `README.md` — the whole README as it should read after the change (or `README.diff.md`
     with the sections to change, when the README is long);
   - `CHANGELOG.md` — the entry for this change;
   - `pr.md` — the commit and the PR description by `.claude/gh/pr-template.md` (no "Try it":
     `/gh-release` runs the commands itself);
   - `living-docs.md` — what from `design.md` merges into `openspec/architecture.md` and
     `openspec/security-model.md`, as the text to insert and where.
   It hands back a few lines (files, open points). On PASS `/gh-release` starts from these
   files; on findings they wait for the fix round (`/gh-fix` B) and are updated by the next
   verify's drafting run. A re-run of verify on the same commit keeps them.
5. Meanwhile run the quality gate yourself: `make -f .claude/gh/gh.mk gate-verify` (gate-task + the full domain
   mutation) into `quality.log`; it is the `quality` row of the summary.
   It also checks that every task is `[x]` (`trace_check.py done`); mutation runs only when the
   change's `tests.mutation` is above 0. Last, every test the plan names ran and passed in the
   run's JUnit reports (`trace results`); `NOT CHECKED` there (the owner's `none` at the plan review) is "not
   checked" on the cards, never clean.
   It starts with `gate-tamper` (the change's diff hides no skipped, deleted or weakened test,
   no ignored failure, lowered threshold or new ignore; the sealed tests unchanged): a finding
   with no ruling is a `V-N-k` finding of the `quality` row.
6. Write `summary.md`: one row per check (PASS / FAIL / skipped, report link; `ui-review`:
   `clean` is PASS, any must-fix is FAIL), then the findings with IDs `V-N-k` (check, scenario
   ID, evidence, first guess of the cause; a UI finding names its screenshot path), conclusion
   on top and a final summary line at the bottom. When `<round>/evidence/` exists, link
   `evidence/index.md` under the table (`python3 -I .claude/gh/scripts/evidence_index.py build
   <round>/evidence`, if no checker built it yet).

PASS (every check that ran) → **T12**: wait for the release drafts if they are still running,
`printf 'release\n' > .claude/phase`, card (one line: the release drafts are ready), next
command `/gh-release`.

The rulings made along the way (`notes/rulings.md`) are not a card here: the acceptance card
lists them, so the owner can overturn any of them.

FAIL → no owner stop: a short chat line (the failing checks, must-fix findings by ID, the
report path), then run `/gh-fix` section B on all open findings at once. The fix round runs
by itself, at most 2 rounds (`.claude/fix-round`), checked by the gates. The owner is asked
only when a fix would change something approved (criteria, contract, a design decision, a
threshold) or when 2 rounds did not fix it; that card shows the failing checks, the must-fix
findings by ID (should and nit as counts; a UI finding with its screenshot path), the report
path, for UI changes the link to `evidence/index.md` and at most 3 key screenshots inline
(`evidence_index.py key <round>/evidence`: failed steps first). The acceptance card later
says "verify found N, fixed in K rounds" from the rounds' `summary.md` files.
