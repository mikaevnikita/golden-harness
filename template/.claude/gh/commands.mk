# .claude/gh/commands.mk — the project's commands, as the workflow gates call them (included by
# .claude/gh/gh.mk). New project: the skeleton step (after the first design) fills each target with
# the approved tools. Existing project (adopted): each target calls the repository's own
# command (`$(MAKE) -f Makefile test`, `npm run lint`, `./gradlew check`, ...); a target the
# project has no command for stays a stub until the owner approves one.
#
# Everything only the workflow needs lives here and nowhere else: the thresholds and switches
# (the GH_* variables gh.mk exports), the paths the workflow adds to the tree (.claude,
# openspec), and targets a developer would not run (mutate-incr, a target that only says
# "not used"). They reach the tools as command-line options, so the product's own files
# (Makefile, pyproject.toml / ruff.toml, package.json, .dockerignore, tests) never name them
# and go to the PR as they are (`make -f .claude/gh/gh.mk gate-traces`). For example (Python):
#
#   lint:
#   	ruff check --extend-exclude .claude,openspec .
#   	ruff format --check --extend-exclude .claude,openspec .
#   test:
#   	pytest $(if $(filter no,$(GH_INTEGRATION)),-m "not integration") \
#   	  --cov=src/app/domain --cov-branch --cov-fail-under=$(GH_COVERAGE_DOMAIN) \
#   	  $(if $(GH_JUNIT_DIR),--junitxml=$(GH_JUNIT_DIR)/unit.xml -o junit_family=xunit1)
#
# Test reports. `test`, `autotests` and `securitytests` write a JUnit XML report of every test
# they ran into the folder GH_JUNIT_DIR names, when it is set (gh.mk sets it per run; one or
# more `*.xml` files, any names). The gates read it to prove that each test the change's plan
# names ran and passed (`trace_check.py results`; matching rule in junit_report.py). Write the
# test file into the report where the runner can, so a test is tied to its file. Runner hints,
# to check against the stack's docs: pytest `--junitxml=<f> -o junit_family=xunit1`, vitest
# `--reporter=default --reporter=junit --outputFile.junit=<f>`, jest `jest-junit` with
# `JEST_JUNIT_OUTPUT_DIR` and `JEST_JUNIT_ADD_FILE_ATTRIBUTE=true`, Playwright
# `PLAYWRIGHT_JUNIT_OUTPUT_FILE=<f> --reporter=line,junit`, Go `gotestsum --junitfile <f>`,
# cargo-nextest `--profile ci` with `[profile.ci.junit]`, Gradle and Maven copy
# `build/test-results/` or `target/surefire-reports/`, .NET `--logger "junit;LogFilePath=<f>"`,
# phpunit `--log-junit <f>`, rspec `rspec_junit_formatter`. A stack that cannot write one is the
# owner's call at the plan review (test-plan.md -> `## Test results`), never a stub that writes nothing.
#
# Point a tool at the product's folders (`ruff check src tests`, `eslint src`) or pass the
# exclusion as a flag (`--extend-exclude`, `--ignore-pattern '.claude/**'`); never add the
# workflow's paths to the product's config. A Dockerfile copies named folders (`COPY src/ ...`),
# not `COPY . .`, so .dockerignore needs no line for .claude.
#
# The gates run lint, types, arch, test and mutate-incr (gate-verify: mutate) at the same time
# (`make -j`, any make; each output in its own log). GH_SERIAL names the targets that must not run beside the
# others: they run one by one after the rest pass. List there a mutation tool that changes the
# tree the tests run on, because `test` would test the mutants:
#   mutmut 2: writes each mutant into the source file (mutate_file in mutmut/__init__.py, 2.4.4)
#   cosmic-ray: "applies a mutation to a file on disk" (use_mutation, src/cosmic_ray/mutating.py)
#   go-mutesting: "Replace the original file with the mutation" (github.com/avito-tech/go-mutesting)
#   Stryker.NET: "replaces your system under test assembly on disk" in the build output, puts
#     it back afterwards (stryker-mutator.io/blog/2021-30-10-announcing-stryker-net-1/)
#   Stryker JS with `inPlace: true`; cargo-mutants with `--in-place` (mutants.rs/in-place.html)
# Tools that work on a copy or in memory may run beside the tests:
#   mutmut 3: mutated files in mutants/ of the project (github.com/boxed/mutmut)
#   Stryker JS: a copy in .stryker-tmp/, `inPlace: false` by default
#     (stryker-mutator.io/docs/stryker-js/configuration/)
#   cargo-mutants: a copy in a temp dir without target/, its own build (mutants.rs/how-it-works.html)
#   PIT: bytecode in memory, "never written to disk" (pitest.org/faq/)
#   Infection: mutants in its tmpDir, swapped in on load by a stream wrapper
#     (github.com/infection/include-interceptor)
#   gremlins: mutant files in a per-worker temp dir laid over the module by the go command
#     (internal/engine/workdir/workdir.go, github.com/go-gremlins/gremlins)
#   mutant (Ruby): monkeypatches in the running process (github.com/mbj/mutant docs/nomenclature.md)
# Copies inside the project (mutants/, .stryker-tmp/) must stay out of the paths lint, types and
# test read. List as well targets that share a cache or build folder: two gradle, maven or cargo
# commands of one project (build/, target/, their locks), PIT run through maven or gradle among
# them. Until the mutation tool is chosen, mutation runs after the rest; an empty GH_SERIAL
# runs everything together.
#
# Build mode waves (several test-writers or implementers at once): `test-fast` gets the task's
# files in GH_FILES (`pytest $(or $(filter tests/%,$(GH_FILES)),tests/unit)`). Integration tests
# on one database must not see each other's rows. Either each agent gets its own schema: it
# runs `GH_TEST_SCHEMA=t_<task id> make -f .claude/gh/gh.mk gate-fast ...` (`t_1_2`), test-fast
# passes it on under a product name (`TEST_DB_SCHEMA=$(GH_TEST_SCHEMA) pytest ...`) and the
# product's test fixture creates, uses and drops that schema when TEST_DB_SCHEMA is set. Or
# test-fast leaves integration tests out (`-m "not integration"`) and the wave's single
# gate-task runs them, one by one. skeleton.md says which the skeleton chose.
# An optional `wave-setup` target runs once in each new worktree of a wave (installing what a
# worktree needs beyond the linked node_modules / .venv / venv); a target named by a
# `gh-regen=<target>` attribute in .git/info/attributes regenerates that generated file after a
# wave's merge (`lock: ; npm install --package-lock-only`).

GH_SERIAL = mutate-incr mutate

.PHONY: build lint contract types arch test test-fast mutate mutate-incr autotests loadtests securitytests

gh-todo = @echo "make $@: not configured yet (built with the skeleton after the first design)"; exit 1

build:        ## build the service image
	$(gh-todo)
lint:         ## lint + format check
	$(gh-todo)
# contract: one approved linter per kind of contract in api/, e.g. redocly or spectral for
# OpenAPI and AsyncAPI, a JSON Schema validator (check-jsonschema) for message schemas, buf lint
# for .proto; gate-contract runs it once api/ holds a contract file
contract:     ## validate and lint every contract file in api/
	$(gh-todo)
types:        ## type check
	$(gh-todo)
arch:         ## architecture (layer) contracts
	$(gh-todo)
test:         ## all tests; coverage per layer, domain 100 % line + branch
	$(gh-todo)
test-fast:    ## unit tests of the affected code; GH_FILES (a wave's task files) narrows them
	$(gh-todo)
mutate:       ## mutation testing of the whole domain, score >= 60 %
	$(gh-todo)
mutate-incr:  ## mutation testing of changed domain files, score >= 60 %
	$(gh-todo)
autotests:    ## service in Docker from a clean state + black-box autotests
	$(gh-todo)
loadtests:    ## production-like topology + load scenarios + invariant check
	$(gh-todo)
securitytests:  ## the app started locally + prompt-injection security tests (only when turned on)
	$(gh-todo)
