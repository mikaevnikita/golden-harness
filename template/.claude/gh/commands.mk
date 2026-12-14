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
#   	  --cov=src/app/domain --cov-branch --cov-fail-under=$(GH_COVERAGE_DOMAIN)
#
# Point a tool at the product's folders (`ruff check src tests`, `eslint src`) or pass the
# exclusion as a flag (`--extend-exclude`, `--ignore-pattern '.claude/**'`); never add the
# workflow's paths to the product's config. A Dockerfile copies named folders (`COPY src/ ...`),
# not `COPY . .`, so .dockerignore needs no line for .claude.

.PHONY: build lint types arch test test-fast mutate mutate-incr autotests loadtests

gh-todo = @echo "make $@: not configured yet (built with the skeleton after the first design)"; exit 1

build:        ## build the service image
	$(gh-todo)
lint:         ## lint + format check
	$(gh-todo)
types:        ## type check
	$(gh-todo)
arch:         ## architecture (layer) contracts
	$(gh-todo)
test:         ## all tests; coverage per layer, domain 100 % line + branch
	$(gh-todo)
test-fast:    ## unit tests of the affected code
	$(gh-todo)
mutate:       ## mutation testing of the whole domain, score >= 60 %
	$(gh-todo)
mutate-incr:  ## mutation testing of changed domain files, score >= 60 %
	$(gh-todo)
autotests:    ## service in Docker from a clean state + black-box autotests
	$(gh-todo)
loadtests:    ## production-like topology + load scenarios + invariant check
	$(gh-todo)
