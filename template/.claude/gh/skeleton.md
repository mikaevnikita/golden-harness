# The skeleton (stage `design:skeleton`, once per repository)

For a new project (`[project] kind = new`). A repository with existing code is adopted instead:
`.claude/gh/adopt.md`.

Built by `/gh-design` right after part 1 of the first change's design, while
`.claude/gh/paths.ini` has no `code` paths. The stack is already approved (asked slice by slice
in part 1, *Approved stack* in `.claude/gh/PROJECT.md`, ADR 0001); this step turns it into a
project the machine gates can check. No owner gate: the machines check it and the result goes
in the plan review. A new tool the stack answers did not approve still needs the owner's "yes"
(WORKFLOW.md rule 5) — ask in one message, do not stop the rest.

**Who does it.** The `skeleton-builder` subagent follows this file step by step; the main
session switches the stage (the line below, and `design:plan` at the end), briefs it with the
change name and this file's path, reads its summary (about 15 lines, the full report in
`docs/build/skeleton/report.md`) and asks the owner what it reports as open. The main session
does the steps itself only when the subagent cannot run.

`printf 'design:skeleton\n' > .claude/phase`. Then:

Read the profile of every component (`.claude/gh/PROJECT.md` → *Components*,
`.claude/gh/profiles/<profile>.md` lists its section files; here *Architecture*, *Test levels*,
*Quality keys meaning*, *Try it / Demo*): its layers, test levels and tools shape every step
below.
Each component gets its own folder (its *Path*) unless the project has only one.

1. **Paths** — fill `.claude/gh/paths.ini` (examples inside) for the approved stack and layout.
   It stays **one file whose globs cover every component** (e.g. `code = services/api/src/*
   web/src/*`):
   `code` (incl. migrations), `build` (manifests, lock files, Dockerfile), `tests`,
   `autotests`, `loadtests`, `securitytests` (prompt-injection tests, only after the owner's
   yes at a plan review; default `securitytests/*`), and `config` for linter / type checker / CI configuration the
   built-in list does not know (it becomes writable only in this stage). Visual and snapshot
   baselines of UI components go in the `tests` group next to their tests. The path guard lets
   each build stage write only its group and `gate-trace` looks for scenario IDs in the three
   test groups, so a missing glob blocks build.
2. **Layout** — package layout per WORKFLOW.md section 2 and each profile's *Architecture* (the
   layer table of the component), and the architecture contracts (the layer rules as a
   machine check, per component); `openspec/architecture.md` (components, layout, layers,
   conventions) and `openspec/security-model.md` (trust boundaries, invariants `INV-n`) from
   the approved design. Check that `.claude/gh/PROJECT.md` → *Rule packs* has the `` `@rules/<path>.md` `` line
   of every pack that applies (each profile's *Default rule packs*; `.claude/gh/rules/README.md`).
3. **Commands** — two files with different readers. The product's own build (a `Makefile`,
   `package.json` scripts, gradle tasks: what the stack uses) is for developers and goes to
   the PR: plain targets that do something real (build, lint, types, test, run), with the
   team's standing settings in the tools' own config files. It names nothing of the workflow:
   no `GH_*` variable, no threshold switch, no `.claude` or `openspec` exclusion, no comment
   about gates or the test plan, no target that does nothing (`mutate`, `loadtests` stubs).
   `.claude/gh/commands.mk` is the workflow's: fill every target (build, lint, contract, types,
   arch, test, test-fast, mutate, mutate-incr, autotests, loadtests, securitytests) by calling the tools, or
   the product's target, with the workflow's options on the command line — the thresholds
   from the `GH_*` variables `.claude/gh/gh.mk` exports (`GH_COVERAGE_DOMAIN`,
   `GH_COVERAGE_OTHER`, `GH_MUTATION`, `GH_TEST_SCOPE`, `GH_INTEGRATION`; decided at the plan review of
   each change, never written as numbers), the integration switch as a selection
   (`pytest -m "not integration"`), the workflow's folders as an exclusion flag
   (`ruff check --extend-exclude .claude,openspec .`) or by naming the product's folders
   (`ruff check src tests`). A scanner that can exit 0 on findings runs with its failing flag
   (`semgrep --error`), and its own crash fails the target
   (`.claude/gh/rules/common/security-baseline.md` rule 12). A product config may exclude `docs/` only when the product
   itself needs it. A Dockerfile copies named folders, not `COPY . .`, so `.dockerignore`
   needs no line for `.claude` (examples in the header of `commands.mk`). Set `GH_SERIAL` there
   for the chosen tools (the gates run the checks at the same time; a mutation tool that
   changes the source in place, or tools sharing a build folder, run alone). Make `test-fast`
   ready for parallel agents (build mode `waves`): it narrows the run to the files in
   `GH_FILES` when set, and integration tests on one database are kept apart — either a schema
   per agent (`GH_TEST_SCHEMA` passed on as a product-named variable such as `TEST_DB_SCHEMA`,
   which the test fixture uses to create and drop its own schema) or no integration tests in
   `test-fast`, so they run one by one in the wave's gate-task; write the choice in
   `.claude/gh/PROJECT.md` → *Commands*. Make `test`, `autotests` and `securitytests` write a
   JUnit XML report of the tests they ran into the folder `GH_JUNIT_DIR` names, when it is set
   (one or more `*.xml` files): the gates read it to prove that every test the plan names ran
   and passed. Use the runner's own JUnit output and tie each test to its file where the
   runner can (a `file` attribute, or a class or suite name made from the path); the header
   of `commands.mk` lists flags of common runners as hints, to check against the stack's docs.
   A stack whose runner cannot write one is the owner's call at the plan review, never a target that
   writes nothing. For a `desktop` or `mobile` component, give the tests on the owner's real
   OS resources (keychain, clipboard, real windows, sound devices, permission prompts) a group
   the runner selects by a rule, not by a list of tests (a test binary or folder, a tag or
   marker, a name prefix), and make the local `test` and `test-fast` leave that group out
   unless `CI` is set, e.g. `$(if $(CI),,-E 'not binary(/^os_/)')` for nextest or
   `$(if $(CI),,-m "not real_os")` for pytest; CI runs the product's own `test` with
   everything. Write the group's rule in `.claude/gh/PROJECT.md` → *Commands*. Fill the table in
   `.claude/gh/PROJECT.md` → *Commands* as well. Also fill: the scenario ID marker for tests (any
   form that puts the literal ID in the test file: marker, annotation, comment or test-name
   suffix; required tests `RT:` are never marked in tests, the test plan maps them), the local start and how to try each component (the "Try it" of acceptance is built from it; the
   profile's *Try it / Demo*; keep the switches that make a run deterministic — seed, simulated
   failure rate, fixed clock — so "Try it" can reproduce a spec example), for UI components the visual-regression, axe and performance
   budget checks inside `test` (or `loadtests` when `stages.load` holds the budgets),
   *Autotests* and *Load tests* (how the service starts in Docker from a clean state;
   topology) and *Release exclusions* (project-specific paths, the file size limit). A tool
   for a stage nobody has turned on yet (mutation, load) may wait until a plan review turns it on.

   **Merge configuration** (build mode `waves`: a wave's task branches are merged by git before
   any agent sees them). Look at the files several tasks are likely to touch (the profile's
   *Waves* hints are examples) and say how each merges, in local files only, never committed:
   `.git/info/attributes` with `merge=union` for line lists whose order does not matter, a
   custom driver registered in `.git/config` (`git config merge.<name>.driver …`) where the
   stack has one, `-merge` for files that must never be text-merged, and
   `gh-regen=<target>` for generated files (lock files, generated clients), with that
   `<target>` in `commands.mk` regenerating the file from its sources. An optional
   `wave-setup` target installs what a new worktree needs beyond the linked `node_modules`,
   `.venv` and `venv`. A repository that will not run waves needs none of it.
4. **CI** — copy `.claude/gh/ci/ci.yml` to `.github/workflows/ci.yml` and complete it (project
   checks; it stays in PRs). Nothing of the workflow is committed, so it gets no CI of its
   own: `ci.yml` runs the product's own commands only. If the repository already has CI, extend it instead of adding a
   second one.
5. **Green skeleton** — the minimal code of every component (with the approved logging set up
   as its profile's *Observability* says: for a backend structured lines, a request id per
   request, the health endpoint, the metrics endpoint and tracing when they were approved; for
   a client app error and crash reporting; one empty screen that builds) and one domain test so that the gates have something
   real to check. Run and save logs to `docs/build/skeleton/`: `make -f .claude/gh/gh.mk gh-selftest`,
   `make -f .claude/gh/gh.mk lint types arch test`, `make -f .claude/gh/gh.mk gate-quality`, `make -f .claude/gh/gh.mk gate-contract`,
   `make -f .claude/gh/gh.mk gate-traces` (no workflow word in the product's files),
   `openspec validate --all --strict`. All must be green; a red check is fixed in the code or
   in this setup, never by loosening the check.
   A red `gh-selftest` is a defect of the workflow, not of the product, and never a question
   to the owner (no "accept and go on?" card). Run it once more; still red → hand back
   `DONE_WITH_CONCERNS` with one line "workflow defect: <failing tests>, log
   `docs/build/skeleton/gh-selftest.log`; fix: `/gh-setup update`, else report it to
   golden-harness", and go on with the other checks. The card states it as a fact.
   Test files and tests are named for the behaviour they check (`test_request_id.py`,
   `test_health.py`), never for the workflow (`test_required_tests.py`, `test_skeleton.py`).
6. **Gate canaries** — a green gate proves nothing until it has been seen red. Write one small
   canary per configured target into `.claude/gh/canaries/` (workflow-local, never in the
   product), in the stack's language, that must make exactly that target fail: `lint.patch`
   an unused import or a style violation; `types.patch` a type error; `arch.patch` an import
   from the domain into an outer layer; `test.patch` a failing assertion; `coverage.patch` an
   uncovered branch in the domain (target `test`); `mutate.patch` a domain test weakened so a
   mutant survives (unless `mutation = 0`); `contract.patch` an invalid contract file in `api/` (when there is one);
   `autotests` / `securitytests` a broken expectation, only when those stages are on;
   `junit.patch` a planned test kept out of the run (a skip marker, a deselecting option, the
   test renamed), with a `planned: <path>::<test name>` line naming that test of the
   skeleton: the clean run's report must show it passed, the run with the canary in must not
   (this proves the report is written and ties the test to its file). A
   canary is a unified diff against the skeleton (`<gate>.patch`) or a whole file
   (`<gate>.file` with a `path:` line); header lines first (`why:`, optional `target:`), a
   blank line, then the body (`.claude/gh/scripts/gate_canary.py` describes the format).
   The `coverage`, `mutate` and `arch` canaries also need `expect: <regex>`: the tool's own
   message for the rule they break (the coverage fail-under line, the surviving-mutant or
   score line, the broken layer contract), found in the target's output. Without a match a
   failing target counts as **broke for another reason** (the canary broke the build or the
   test collection, not the rule): fix the canary or the command so the rule itself fails.
   Run `make -f .claude/gh/gh.mk gate-canary > docs/build/skeleton/canary.log 2>&1`: it
   applies each canary in a temporary `git worktree` (never this working tree), expects its
   target to fail and the clean tree to pass, and writes `canary-*.log` beside it and
   `canary-summary.log` (the hash of `commands.mk`, then PASS or FAIL). A gate that
   does **not catch** its canary is a configuration fault: fix the command in `commands.mk`
   (wrong folder, threshold not passed, empty layer contract) and run it again; when it cannot
   be fixed with the approved tools, it is a question for the owner. Ignored folders the
   commands need beyond `node_modules`, `.venv` and `venv`: `CANARY_LINKS="<dir> …"`.
   With a merge configuration (step 3), add a merge canary `merge-<what>.patch`: two diffs of
   the same file, separated by a line `=== second change ===`, that git alone would leave in
   conflict (two entries added at one place of a union list, two changes to a dependency
   manifest whose lock file is regenerated). It must report `merges`.
7. **The design's names against the linter** — so a rule clash surfaces now, not in build.
   Write a throwaway stub from `design.md`: every exception or error type, class, function
   and method it names, with the signatures as designed and empty bodies, plus one line per
   call the design plans that a linter or a rule pack may forbid (`random`, `subprocess`,
   `eval`, `pickle`, a raw SQL string, `print`). Give each stub the path its code will have,
   so per-folder settings apply: either the stack's stdin-filename option (`ruff check
   --stdin-filename src/sim/engine.py - < .scratch/design-names.py`) or a file in that folder
   deleted right after. Run the project's lint and type check on it and save the output
   to `docs/build/skeleton/design-names.log`. Each finding is a **ruling** settled the way
   `/gh-build` → *Rulings* says, recorded in the change's `notes/rulings.md`: rename (and fix
   the name in `design.md`) when the name is not in the contract; one folder's rule exception →
   an ADR and its line in `.claude/gh/suppressions.txt`; a name in `api/openapi.yaml` → a
   question to the owner on the next card. No stub stays in the repository; the next
   card lists the rulings in one line.

Then `printf 'design:plan\n' > .claude/phase` and go on with part 2 of `/gh-design`. In the plan
review: one line "skeleton: green" with the log paths and what CI runs, and one line "gate
canaries: N of N caught". `gate-plan` fails until the last full `gate-canary` run passed
against the current `commands.mk`, so after the owner changes `commands.mk` later, run
`gate-canary` again (`GATES="lint types"` checks some gates while fixing them; `gate-plan`
needs a full run); it is never part of a task's gates. Propose a commit of the
skeleton separately from the change.
