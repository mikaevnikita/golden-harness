# The skeleton (stage `design:skeleton`, once per repository)

For a new project (`[project] kind = new`). A repository with existing code is adopted instead:
`.claude/gh/adopt.md`.

Built by `/gh-design` right after the first G2a, while `.claude/gh/paths.ini` has no `code`
paths. The stack is already approved (G2a, *Approved stack* in `.claude/gh/PROJECT.md`, ADR 0001); this
step turns it into a project the machine gates can check. No owner gate: the machines check it
and the result goes on the G2b card. A new tool that G2a did not approve still needs the
owner's "yes" (WORKFLOW.md rule 5) — ask in one message, do not stop the rest.

`printf 'design:skeleton\n' > .claude/phase`. Then:

Read the profile of every component (`.claude/gh/PROJECT.md` → *Components*,
`.claude/gh/profiles/<profile>.md`): its layers, test levels and tools shape every step below.
Each component gets its own folder (its *Path*) unless the project has only one.

1. **Paths** — fill `.claude/gh/paths.ini` (examples inside) for the approved stack and layout.
   It stays **one file whose globs cover every component** (e.g. `code = services/api/src/*
   web/src/*`):
   `code` (incl. migrations), `build` (manifests, lock files, Dockerfile), `tests`,
   `autotests`, `loadtests`, and `config` for linter / type checker / CI configuration the
   built-in list does not know (it becomes writable only in this stage). Visual and snapshot
   baselines of UI components go in the `tests` group next to their tests. The path guard lets
   each build stage write only its group and `gate-trace` looks for scenario IDs in the three
   test groups, so a missing glob blocks build.
2. **Layout** — package layout per WORKFLOW.md section 2 and each profile's *Architecture* (the
   layer table of the component), and the architecture contracts (the layer rules as a
   machine check, per component); `openspec/architecture.md` (components, layout, layers,
   conventions) and `openspec/security-model.md` (trust boundaries, invariants `INV-n`) from
   the approved design. Check that `.claude/gh/PROJECT.md` → *Rule packs* has the `@rules/<path>.md` line
   of every pack that applies (each profile's *Default rule packs*; `.claude/gh/rules/README.md`).
3. **Commands** — write the project's own `Makefile` (build, lint, contract, types, arch,
   test, test-fast, mutate, mutate-incr, autotests, loadtests: what a developer runs without the
   workflow; it stays in PRs), then point every target of `.claude/gh/commands.mk` at it
   (`$(MAKE) -f Makefile test`), and fill the table in `.claude/gh/PROJECT.md` →
   *Commands*: build, lint, contract, types, arch, test, test-fast, mutate / mutate-incr,
   autotests, loadtests. `test` and `mutate*` take their thresholds from the `GH_*` variables
   that `.claude/gh/gh.mk` exports (`GH_COVERAGE_DOMAIN`, `GH_COVERAGE_OTHER`, `GH_MUTATION`,
   `GH_TEST_SCOPE`, `GH_INTEGRATION`), never from numbers written into the Makefile: the
   values are decided at G2b of each change (the project `Makefile` reads them with a default,
   `GH_COVERAGE_DOMAIN ?= 100`, so it runs without the workflow too). Also fill: the scenario ID marker for tests (any
   form that puts the literal ID in the test file: marker, annotation, comment or test-name
   suffix), the local start and how to try each component (G4 "Try it" is built from it; the
   profile's *Try it / Demo*; keep the switches that make a run deterministic — seed, simulated
   failure rate, fixed clock — so "Try it" can reproduce a spec example), for UI components the visual-regression, axe and performance
   budget checks inside `test` (or `loadtests` when `stages.load` holds the budgets),
   *Autotests* and *Load tests* (how the service starts in Docker from a clean state;
   topology) and *Release exclusions* (project-specific paths, the file size limit). A tool
   for a stage nobody has turned on yet (mutation, load) may wait until a G2b turns it on.
4. **CI** — copy `.claude/gh/ci/ci.yml` to `.github/workflows/ci.yml` and complete it (project
   checks; it stays in PRs). In `shared` mode (`.claude/gh/install.ini`) also copy
   `.claude/gh/ci/gh.yml` to `.github/workflows/gh.yml` (set `OPENSPEC_VERSION` to the pinned
   version and the runtime setup); in `local` mode nothing of the workflow is committed, so it
   gets no CI of its own. If the repository already has CI, extend it instead of adding a
   second one.
5. **Green skeleton** — the minimal code of every component (with the approved logging set up
   as its profile's *Observability* says: for a backend structured lines, a request id per
   request, the health endpoint, the metrics endpoint and tracing when they were approved; for
   a client app error and crash reporting; one empty screen that builds) and one domain test so that the gates have something
   real to check. Run and save logs to `docs/build/skeleton/`: `make -f .claude/gh/gh.mk gh-selftest`,
   `make -f .claude/gh/gh.mk lint types arch test`, `make -f .claude/gh/gh.mk gate-quality`, `make -f .claude/gh/gh.mk gate-contract`,
   `openspec validate --all --strict`. All must be green; a red check is fixed in the code or
   in this setup, never by loosening the check.

Then `printf 'design:plan\n' > .claude/phase` and go on with part 2 of `/gh-design`. On the G2b
card: one line "skeleton: green" with the log paths and what CI runs. Propose a commit of the
skeleton separately from the change.
