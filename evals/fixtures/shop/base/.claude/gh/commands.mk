# Commands of the eval fixture: one Python package, stdlib unittest, no linters.
test test-fast:
	python3 -m unittest discover -s tests -t . -q

build lint types arch contract mutate mutate-incr autotests loadtests:
	@echo "$@: not used in this fixture"
