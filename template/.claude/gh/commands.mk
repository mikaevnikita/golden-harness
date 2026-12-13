# .claude/gh/commands.mk — the project's commands, as the workflow gates call them (included by
# .claude/gh/gh.mk). New project: the skeleton step (after the first G2a) fills each target with
# the approved tools (and may write a team Makefile the targets call). Existing project
# (adopted): each target calls the repository's own command (`$(MAKE) -f Makefile test`,
# `npm run lint`, `./gradlew check`, ...); a target the project has no command for stays a stub
# until the owner approves one. The thresholds come from the GH_* variables gh.mk exports.

.PHONY: build lint types arch test test-fast mutate mutate-incr autotests loadtests

gh-todo = @echo "make $@: not configured yet (built with the skeleton after the first G2a)"; exit 1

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
