# .claude/gh/gh.mk — machine gates of the golden-harness workflow (WORKFLOW.md section 3).
# Engine file (.claude/gh/, local only: listed in .git/info/exclude, never committed). Run it as `make -f .claude/gh/gh.mk <gate>`.
# It composes the project's command targets (build, lint, types, arch, test, test-fast, mutate,
# mutate-incr, autotests, loadtests) from .claude/gh/commands.mk, filled when the skeleton is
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
SUB      := $(MAKE) --no-print-directory -f $(GH_MK)

-include .claude/gh/commands.mk

.PHONY: gate-contract gate-fast gate-task gate-plan gate-trace gate-verify gate-release gate-quality gate-security gate-autotests gate-loadtests gate-traces gh-change gh-selftest

gh-change:
	@test -n "$(CHANGE)" || { echo "gh: no active change (.claude/change is empty)"; exit 1; }

## gate-fast: unit tests of the affected code, after every edit
gate-fast:
	$(SUB) test-fast

## gate-quality: the defaults and the change's Quality decisions are valid; the lanes (lanes.ini
## and the team's own in defaults.ini) keep the irremovable minimum and the change names a known
## lane; values looser than the project default are printed as notes (the G2 card names them,
## with the lane that starts there); the agents' models match [models] of defaults.ini
gate-quality:
	$(PYTHON) .claude/gh/scripts/gh_quality.py check $(if $(CHANGE),--change $(CHANGE))
	$(PYTHON) .claude/gh/scripts/gh_models.py check

## gate-contract: api/openapi.yaml is a valid OpenAPI document and passes the contract linter
## (skipped when the project has no contract)
gate-contract:
ifneq ($(wildcard api/openapi.yaml),)
	$(SUB) contract
endif

## gate-task: end of a task (iteratively) or of build:code (at-once); no command target the
## quality decisions need is still a stub (gh_quality.py stubs; gate-verify adds mutate and the
## approved stages' autotests / loadtests)
gate-task: gh-change gate-quality gate-contract
	$(PYTHON) .claude/gh/scripts/gh_quality.py stubs --change $(CHANGE)
	$(SUB) lint types arch test
ifneq ($(GH_MUTATION),0)
	$(SUB) mutate-incr
endif
	$(OPENSPEC) validate $(CHANGE) --strict

## gate-plan: scenarios and acceptance criteria match both ways, every mandatory check has a
## test-plan row, every scenario has a test-plan row and a task, plan.md and tasks.md list the
## same tasks, every task has a Demo line, the Quality decisions table is complete and valid,
## every required test (RT:) of the enabled rule packs names its test in the plan or is marked
## n/a with a reason, the contract lints (checked before G2)
gate-plan: gh-change gate-contract
	$(PYTHON) .claude/gh/scripts/trace_check.py criteria --change $(CHANGE)
	$(PYTHON) .claude/gh/scripts/trace_check.py checks --change $(CHANGE)
	$(PYTHON) .claude/gh/scripts/trace_check.py plan --change $(CHANGE)
	$(PYTHON) .claude/gh/scripts/trace_check.py required --change $(CHANGE)

## gate-trace: every scenario has a test carrying its ID, no test carries an unknown ID or a
## required test ID (RT:), and every test the plan names for a required test exists
gate-trace: gh-change
	$(PYTHON) .claude/gh/scripts/trace_check.py tests --change $(CHANGE)

## gate-traces: no trace of the workflow in the product's own files (.claude, GH_*, RT:, gate
## names, "owner", "rule pack", ...; product_traces.py): lists every hit and fails on any.
## TRACES_PATHS limits the check to some files; false positives go to .claude/gh/traces-allow.txt
gate-traces:
	$(PYTHON) .claude/gh/scripts/product_traces.py $(TRACES_PATHS)

## gate-verify: the quality part of verify, run by the orchestrator: gate-task + every task
## closed + full domain mutation. Trace, autotests and load are run by the check-* agents in
## parallel.
gate-verify: gate-task
	$(PYTHON) .claude/gh/scripts/gh_quality.py stubs --verify --change $(CHANGE)
	$(PYTHON) .claude/gh/scripts/trace_check.py done --change $(CHANGE)
ifneq ($(GH_MUTATION),0)
	$(SUB) mutate
endif

## gate-security: the latest build:security report has every part of the fp-check method for
## every candidate (standard, or deep while a fintech or crypto pack is enabled)
gate-security: gh-change
	$(PYTHON) .claude/gh/scripts/security_check.py report --change $(CHANGE)

## gate-release: on the change's branch, against its base (BASE, default project.base, else
## main or master): gate-traces, then release_clean.py verify — nothing of the workflow tracked
## or left unignored, no secret, no oversize file, no workflow word in a changed file; then the
## tracked files, copied clean, build and pass without the workflow (build, lint, types, arch,
## test, openspec validate; the heavy checks ran in verify)
gate-release: gh-change gate-traces
	$(PYTHON) .claude/gh/scripts/release_clean.py verify $(if $(BASE),--base $(BASE))

## gate-autotests / gate-loadtests: run the project's autotests / loadtests target under its own
## Docker Compose project (COMPOSE_PROJECT_NAME, default gh-<repo>-autotests / -loadtests, so the
## two can run in parallel) and always tear it down afterwards, pass or fail: the service logs go
## to $GH_COMPOSE_LOGS first (when set), then `docker compose -p <name> down -v --remove-orphans`.
## Nothing is left running after a failed or interrupted run.
GH_COMPOSE_BASE := gh-$(shell basename "$(CURDIR)" | tr 'A-Z' 'a-z' | tr -c 'a-z0-9\n' '-')
define gh-compose-run
	@name="$${COMPOSE_PROJECT_NAME:-$(GH_COMPOSE_BASE)-$(1)}"; export COMPOSE_PROJECT_NAME="$$name"; \
	trap 'if [ -n "$$GH_COMPOSE_LOGS" ]; then docker compose -p "$$name" logs --no-color > "$$GH_COMPOSE_LOGS" 2>&1; fi; \
	      docker compose -p "$$name" down -v --remove-orphans > /dev/null 2>&1 || true' EXIT INT TERM; \
	$(SUB) $(1)
endef
gate-autotests:
	$(call gh-compose-run,autotests)
gate-loadtests:
	$(call gh-compose-run,loadtests)

## gh-selftest: tests of the workflow's own hooks and scripts
gh-selftest:
	$(PYTHON) -m unittest discover -s .claude/hooks -p 'test_*.py'
	$(PYTHON) -m unittest discover -s .claude/gh/scripts -p 'test_*.py'
