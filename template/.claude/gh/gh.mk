# .claude/gh/gh.mk — machine gates of the golden-harness workflow (WORKFLOW.md section 3).
# Engine file (.claude/gh/, local only: listed in .git/info/exclude, never committed). Run it as `make -f .claude/gh/gh.mk <gate>`.
# It composes the project's command targets (build, lint, types, arch, test, test-fast, mutate,
# mutate-incr, autotests, loadtests, securitytests) from .claude/gh/commands.mk, filled when the skeleton is
# built (new project) or adopted from the repository's own build (existing project): a target
# there may call the project's own Makefile, npm script, gradle task, ... The repository's own
# build files are never changed by the workflow.
#
# The quality decisions in force (the active change's `## Quality decisions` in test-plan.md,
# else the project defaults in .claude/gh/defaults.ini) are exported to those targets:
# GH_COVERAGE_DOMAIN, GH_COVERAGE_OTHER, GH_MUTATION (percent; 0 = off), GH_TEST_SCOPE
# (domain | all), GH_INTEGRATION (yes | no), GH_TDD_CYCLE. Only commands.mk reads them and
# turns them into command-line options (`--cov-fail-under=$(GH_COVERAGE_DOMAIN)`,
# `-m "not integration"`): the product's own files (its Makefile, linter configs,
# .dockerignore, tests) never name a GH_* variable or a workflow path (gate-traces).
#
# An adopted project (existing code; [project] kind = adopted in defaults.ini, .claude/gh/adopt.md)
# also gets GH_PROJECT_KIND = adopted and GH_BASE, the commit the work started from (merge-base
# of HEAD and GH_BASE_BRANCH): its commands measure coverage, lint and types on the files
# changed since GH_BASE (`git diff --name-only --diff-filter=ACMR $GH_BASE`), not on old code.

CHANGE   ?= $(shell cat .claude/change 2>/dev/null)
OPENSPEC ?= openspec
PYTHON   ?= python3 -I
BASE     ?=
QUALITY_ENV := $(shell $(PYTHON) .claude/gh/scripts/gh_quality.py env $(if $(CHANGE),--change $(CHANGE)) 2>/dev/null)
$(foreach v,$(QUALITY_ENV),$(eval export $(v)))
GH_MUTATION ?= 60
ifeq ($(GH_PROJECT_KIND),adopted)
export GH_BASE := $(shell git merge-base HEAD $(GH_BASE_BRANCH) 2>/dev/null)
endif
GH_MK    := .claude/gh/gh.mk
# Test reports: the test targets of commands.mk write JUnit XML into $(GH_JUNIT_DIR) (one
# folder per run: test, autotests, securitytests); `trace_check.py results` reads them back
# to prove that every test the change's plan names ran and passed.
GH_JUNIT_ROOT := docs/build/$(or $(CHANGE),skeleton)/junit
export GH_JUNIT_DIR ?= $(CURDIR)/$(GH_JUNIT_ROOT)/test
gh-junit-clear = $(PYTHON) .claude/gh/scripts/junit_report.py clear
SUB      := $(MAKE) --no-print-directory -f $(GH_MK)
GH_SERIAL ?=

-include .claude/gh/commands.mk

# The checks of a gate (lint, types, arch, test, mutation) run at the same time with any make
# (the GNU make 3.81 of macOS too): `make -j<n>`, one job slot per check, so a project command
# that calls its own make stays sequential inside. Each check writes its output to its own log
# in a temporary folder; when all have ended the logs are printed whole in a fixed order, each
# failed check is named, and the gate fails if any failed. GH_SERIAL (commands.mk) names the
# checks that must not run beside the others (a mutation tool that rewrites the source in
# place, tools that share one cache or build folder): they run one by one after the group
# passes. GH_PARALLEL=no runs every check one by one.
GH_PARALLEL ?= yes
gh-group = $(filter-out $(GH_SERIAL),$(1))
define gh-checks
$(if $(filter no,$(GH_PARALLEL)),@echo "gh: GH_PARALLEL=no: the checks run one by one")
$(if $(filter no,$(GH_PARALLEL)),$(foreach t,$(call gh-group,$(1)),$(SUB) $(t)
),$(if $(call gh-group,$(1)),$(call gh-parallel,$(call gh-group,$(1)))))
$(foreach t,$(filter $(GH_SERIAL),$(1)),$(SUB) $(t)
)
endef
gh-parallel = @d=$$(mktemp -d "$${TMPDIR:-/tmp}/gh-checks.XXXXXX") && trap 'rm -rf "$$d"' EXIT && \
  { $(SUB) -j$(words $(1)) GH_LOGS="$$d" $(addprefix gh-log-,$(1)); rc=0; \
    for t in $(1); do echo "gh: --- $$t ---"; cat "$$d/$$t.log"; \
      if [ -f "$$d/$$t.failed" ]; then echo "gh: $$t failed (exit $$(cat "$$d/$$t.failed"))"; rc=1; fi; \
    done; exit $$rc; }
gh-log-%:
	@$(SUB) $* > "$(GH_LOGS)/$*.log" 2>&1 || echo $$? > "$(GH_LOGS)/$*.failed"
gh-mutate-incr = $(if $(filter-out 0,$(GH_MUTATION)),mutate-incr)
gh-mutate      = $(if $(filter-out 0,$(GH_MUTATION)),mutate)

.PHONY: gate-contract gate-fast gate-task gate-plan gate-trace gate-verify gate-verify-fast gate-guard gate-release gate-quality gate-security gate-review gate-autotests gate-loadtests gate-securitytests gate-traces gate-living gate-red gate-tamper gate-canary gh-change gh-selftest

gh-change:
	@test -n "$(CHANGE)" || { echo "gh: no active change (.claude/change is empty)"; exit 1; }

## gate-fast: unit tests of the affected code, after every edit. In a wave each agent passes its
## task's files: `make -f .claude/gh/gh.mk gate-fast GH_FILES="<its Files: paths>"` (exported;
## commands.mk's test-fast narrows the run to them, else runs the affected tests as usual)
gate-fast:
	$(SUB) test-fast $(if $(GH_FILES),GH_FILES="$(GH_FILES)")

## gate-red: the machine check of RED for task TASK (test-writer, at the end of build:red): runs
## RED_TARGET (default test-fast, GH_FILES passed on) into docs/build/<change>/red-<task>.log and
## passes only when it failed for the right reason (a failing test named in the log, not a
## crash or a compile error; tamper_check.py red), then seals the tests
RED_TARGET ?= test-fast
gate-red: gh-change
	@test -n "$(TASK)" || { echo "gh: gate-red needs TASK=<task id>"; exit 1; }
	@mkdir -p docs/build/$(CHANGE); log=docs/build/$(CHANGE)/red-$(TASK).log; \
	  $(SUB) $(RED_TARGET) $(if $(GH_FILES),GH_FILES="$(GH_FILES)") > $$log 2>&1; code=$$?; \
	  $(PYTHON) .claude/gh/scripts/tamper_check.py red --change $(CHANGE) --task $(TASK) \
	    --exit $$code --log $$log

## gate-guard: the start of a refactor (/gh-fix, kind refactor) or a chore (/gh-chore); no RED.
## Runs the checks in GUARD_CHECKS (make targets, e.g. "build lint"), then RED_TARGET with the
## guard tests the plan names (GH_FILES; skipped with GUARD_TESTS=no when no test covers a
## docs-only chore) into docs/build/<change>/guard.log; passes only when all are green before
## the change (tamper_check.py guard), then seals the tests, so gate-tamper fails on any later
## change to them
GUARD_CHECKS ?=
GUARD_TESTS ?= yes
gate-guard: gh-change
	@mkdir -p docs/build/$(CHANGE); log=docs/build/$(CHANGE)/guard.log; : > $$log; code=0; \
	  for t in $(GUARD_CHECKS); do echo "gh: guard check $$t" >> $$log; \
	    $(SUB) $$t >> $$log 2>&1 || { code=$$?; echo "gh: guard check $$t failed" >> $$log; }; done; \
	  if [ "$(GUARD_TESTS)" != no ]; then \
	    $(SUB) $(RED_TARGET) $(if $(GH_FILES),GH_FILES="$(GH_FILES)") >> $$log 2>&1 || code=$$?; fi; \
	  $(PYTHON) .claude/gh/scripts/tamper_check.py guard --change $(CHANGE) \
	    --exit $$code --log $$log $(if $(strip $(GUARD_CHECKS)),--checks "$(GUARD_CHECKS)") \
	    $(if $(filter no,$(GUARD_TESTS)),--no-tests)

## gate-tamper: the change's diff against its base (recorded when build starts) hides no failure:
## no skipped or deleted test, no removed or weakened assertion, no `|| true` / `exit 0` /
## `continue-on-error` in build or CI files, no lowered threshold, no new lint or type ignore,
## and the tests sealed at RED unchanged (tamper_check.py check); a finding the change needs is
## accepted by a ruling (tamper_check.py allow)
gate-tamper: gh-change
	$(PYTHON) .claude/gh/scripts/tamper_check.py check --change $(CHANGE)

## gate-quality: the defaults and the change's Quality decisions are valid; the lanes (lanes.ini
## and the team's own in defaults.ini) keep the irremovable minimum and the change names a known
## lane; values looser than the project default are printed as notes (the plan review names
## them, with the lane that starts there); the agents' models match [models] of defaults.ini
gate-quality:
	$(PYTHON) .claude/gh/scripts/gh_quality.py check $(if $(CHANGE),--change $(CHANGE))
	$(PYTHON) .claude/gh/scripts/gh_models.py check

## gate-contract: every contract file in api/ (OpenAPI, AsyncAPI, message schemas, .proto, ABI)
## is valid and passes its linter (skipped when api/ holds none: gh_quality.py contracts)
gate-contract:
	@found=$$($(PYTHON) .claude/gh/scripts/gh_quality.py contracts) || exit 1; \
	if [ -n "$$found" ]; then $(SUB) contract; else echo "gate-contract: no contract file in api/ (skipped)"; fi

## gate-task: end of a task (iteratively), of a wave (waves) or of build:code (at-once); no command target the
## quality decisions need is still a stub (gh_quality.py stubs; gate-verify adds mutate and the
## approved stages' autotests / loadtests / securitytests); gate-tamper; lint, types, arch, test and mutate-incr (unless
## GH_MUTATION = 0) run at the same time, except those in GH_SERIAL (gh-checks above)
gate-task: gh-change gate-quality gate-contract gate-tamper
	$(PYTHON) .claude/gh/scripts/gh_quality.py stubs --change $(CHANGE)
	$(gh-junit-clear) "$(GH_JUNIT_DIR)"
	$(call gh-checks,lint types arch test $(gh-mutate-incr))
	$(OPENSPEC) validate $(CHANGE) --strict

## gate-plan: scenarios and acceptance criteria match both ways, every mandatory check has a
## test-plan row, every scenario has a test-plan row and a task, plan.md and tasks.md list the
## same tasks, every task has a Demo line and is wired in by a Wires line, the Quality
## decisions table is complete and valid,
## the owner's yes/no on security tests is recorded when the llm kit or an llm-app pack is on,
## every required test (RT:) of the enabled rule packs names its test in the plan or is marked
## n/a with a reason, the tasks form waves (no dependency cycle or unknown blocker; with build
## mode waves every task names its `Files:`), the contract lints, the last full gate-canary run
## passed against the current commands.mk (gate_canary.py --check), and review.md, once
## assembled, has its sections in order and is not older than its sources (checked before the
## plan review and again after the owner's comments are applied)
gate-plan: gh-change gate-contract
	$(PYTHON) .claude/gh/scripts/trace_check.py criteria --change $(CHANGE)
	$(PYTHON) .claude/gh/scripts/trace_check.py checks --change $(CHANGE)
	$(PYTHON) .claude/gh/scripts/trace_check.py plan --change $(CHANGE)
	$(PYTHON) .claude/gh/scripts/trace_check.py required --change $(CHANGE)
	$(PYTHON) .claude/gh/scripts/trace_check.py waves --change $(CHANGE)
	$(PYTHON) .claude/gh/scripts/gate_canary.py --check --change $(CHANGE)
	$(PYTHON) .claude/gh/scripts/trace_check.py review --change $(CHANGE)

## gate-trace: every scenario has a test carrying its ID, no test carries an unknown ID or a
## required test ID (RT:), and every test the plan names for a required test exists
gate-trace: gh-change
	$(PYTHON) .claude/gh/scripts/trace_check.py tests --change $(CHANGE)

## gate-traces: no trace of the workflow in the product's own files (.claude, GH_*, RT:, gate
## names, "owner", "rule pack", ...; product_traces.py): lists every hit and fails on any.
## TRACES_PATHS limits the check to some files; false positives go to .claude/gh/traces-allow.txt
gate-traces:
	$(PYTHON) .claude/gh/scripts/product_traces.py $(TRACES_PATHS)

## gate-canary: each configured gate catches a known violation. The canaries in
## .claude/gh/canaries/ (one per gate, written with the skeleton or the adoption) are applied one
## by one in a temporary git worktree of HEAD plus the uncommitted work (never the working tree;
## removed afterwards, also on a failure or an interrupt): the gate's target must fail with the
## canary and pass on the clean tree, and a coverage, mutate or arch canary's `expect:` regex
## must match the target's output (gate_canary.py). Once per skeleton or adoption (T4s, the
## baseline) and after commands.mk changes, not per task: gate-plan fails until the last full run
## passed against the current commands.mk. GATES="lint types" runs only those (not enough for gate-plan);
## CANARY_LINKS names ignored folders the commands need (node_modules, .venv and venv are linked)
CANARY_LINKS ?=
gate-canary:
	$(PYTHON) .claude/gh/scripts/gate_canary.py $(if $(CHANGE),--change $(CHANGE)) \
	  $(if $(GATES),--only $(GATES)) $(foreach l,$(CANARY_LINKS),--link $(l))

## gate-living: the living docs still match the code, over the whole repository: every scenario
## of openspec/specs has a test carrying its ID and no test carries the ID of a gone scenario
## (trace_check.py living; the active change's delta is applied first, as archive will), and
## the ADRs' Status / Covers lines hold (adr_check.py). Warnings only; STRICT=1 fails on any.
## Run by gate-release.
GH_STRICT = $(if $(filter 1 yes,$(STRICT)),--strict)
gate-living:
	$(PYTHON) .claude/gh/scripts/trace_check.py living $(if $(CHANGE),--change $(CHANGE)) $(GH_STRICT)
	$(PYTHON) .claude/gh/scripts/adr_check.py $(GH_STRICT)

## gate-verify: the quality part of verify, run by the orchestrator: gate-task with the full
## domain mutation in place of the incremental one (it covers the changed files) + every task
## closed; lint, types, arch, test and mutate run at the same time, except those in GH_SERIAL;
## then every planned test of the `tests` group ran and passed in the JUnit reports of that run
## (trace_check.py results; NOT CHECKED when the owner accepted no report at the plan review).
## Trace, autotests, security tests and load are run by the check-* agents in parallel.
gate-verify: gh-change gate-quality gate-contract gate-tamper
	$(PYTHON) .claude/gh/scripts/gh_quality.py stubs --verify --change $(CHANGE)
	$(PYTHON) .claude/gh/scripts/trace_check.py done --change $(CHANGE)
	$(gh-junit-clear) "$(GH_JUNIT_DIR)"
	$(call gh-checks,lint types arch test $(gh-mutate))
	$(PYTHON) .claude/gh/scripts/trace_check.py results --change $(CHANGE) --group tests --junit "$(GH_JUNIT_DIR)"
	$(OPENSPEC) validate $(CHANGE) --strict

## gate-verify-fast: the fast verify of a lane with `verify = trace` (small): every task closed,
## no tampering, every scenario has a test carrying its ID, and the planned tests of the `tests`
## group ran and passed in the JUnit reports of a fresh test run (trace_check.py results), so a
## small change cannot pass without proof that its tests ran
gate-verify-fast: gh-change gate-quality gate-tamper
	$(PYTHON) .claude/gh/scripts/trace_check.py done --change $(CHANGE)
	$(PYTHON) .claude/gh/scripts/trace_check.py tests --change $(CHANGE)
	$(gh-junit-clear) "$(GH_JUNIT_DIR)"
	$(call gh-checks,test)
	$(PYTHON) .claude/gh/scripts/trace_check.py results --change $(CHANGE) --group tests --junit "$(GH_JUNIT_DIR)"

## gate-security: the latest security report (build:review) has every part of the fp-check method for
## every candidate (standard, or deep while a fintech or crypto pack is enabled)
gate-security: gh-change
	$(PYTHON) .claude/gh/scripts/security_check.py report --change $(CHANGE)

## gate-review: the reports of build:review (review-<n>.md, ui-review-<n>.md,
## security-auditor-<n>.md) follow the finding format; a must-fix whose quote is not found at
## its file:line (+-3) or in the diff from BASE (default: the merge-base with project.base) is
## listed as unproven and does not block; every finding goes to review-ledger.jsonl
gate-review: gh-change
	$(PYTHON) .claude/gh/scripts/review_check.py report --change $(CHANGE) $(if $(BASE),--base $(BASE))

## gate-release: on the change's branch, against its base (BASE, default project.base, else
## main or master): gate-traces, gate-living (warnings), then release_clean.py verify — nothing of the workflow tracked
## or left unignored, no secret, no oversize file, no workflow word in a changed file; then the
## tracked files, copied clean, build and pass without the workflow (build, lint, types, arch,
## test, openspec validate when the copy has specs or changes; the heavy checks ran in verify).
## release_clean.py runs these one by one in the clean copy (not in parallel)
gate-release: gh-change gate-traces gate-living
	$(PYTHON) .claude/gh/scripts/release_clean.py verify $(if $(BASE),--base $(BASE))

## gate-autotests / gate-loadtests / gate-securitytests: run the project's autotests / loadtests /
## securitytests target under its own Docker Compose project (COMPOSE_PROJECT_NAME, default
## gh-<repo>-autotests / -loadtests / -securitytests, so they can run in parallel) and always tear it down afterwards, pass or fail: the service logs go
## to $GH_COMPOSE_LOGS first (when set), then `docker compose -p <name> down -v --remove-orphans`.
## Nothing is left running after a failed or interrupted run. The target writes its JUnit
## reports into its own GH_JUNIT_DIR (docs/build/<change>/junit/<stage>); with an active change,
## gate-autotests and gate-securitytests then check that every planned test of their group ran
## and passed (trace_check.py results). Load scenarios are checked by check-perf, not here.
gh-results = $(if $(CHANGE),$(if $(filter-out loadtests,$(1)), && $(PYTHON) .claude/gh/scripts/trace_check.py results --change $(CHANGE) --group $(1) --junit "$(GH_JUNIT_ROOT)/$(1)"))
GH_COMPOSE_BASE := gh-$(shell basename "$(CURDIR)" | tr 'A-Z' 'a-z' | tr -c 'a-z0-9\n' '-')
define gh-compose-run
	@name="$${COMPOSE_PROJECT_NAME:-$(GH_COMPOSE_BASE)-$(1)}"; export COMPOSE_PROJECT_NAME="$$name"; \
	trap 'if [ -n "$$GH_COMPOSE_LOGS" ]; then docker compose -p "$$name" logs --no-color > "$$GH_COMPOSE_LOGS" 2>&1; fi; \
	      docker compose -p "$$name" down -v --remove-orphans > /dev/null 2>&1 || true' EXIT INT TERM; \
	$(gh-junit-clear) "$(GH_JUNIT_ROOT)/$(1)" && \
	$(SUB) $(1) GH_JUNIT_DIR="$(CURDIR)/$(GH_JUNIT_ROOT)/$(1)" $(call gh-results,$(1))
endef
gate-autotests:
	$(call gh-compose-run,autotests)
gate-loadtests:
	$(call gh-compose-run,loadtests)
gate-securitytests:
	$(call gh-compose-run,securitytests)

## gh-selftest: tests of the workflow's own hooks and scripts
gh-selftest:
	$(PYTHON) -m unittest discover -s .claude/hooks -p 'test_*.py'
	$(PYTHON) -m unittest discover -s .claude/gh/scripts -p 'test_*.py'
