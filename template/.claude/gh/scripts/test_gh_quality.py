"""Tests for gh_quality.py. Run: python3 -I -m unittest discover -s scripts -p 'test_*.py'"""
import contextlib
import io
import os
import shutil
import sys
import re
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gh_quality  # noqa: E402

# The installed .claude/gh/ next to this script. In a project its defaults.ini is recorded at
# the plan review and its commands.mk is filled by the skeleton, so the tests never use their values.
GH_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
# The template's commands.mk as shipped (same targets, same `$(gh-todo)` stub).
STUB_COMMANDS = """.PHONY: build lint types arch test test-fast mutate mutate-incr autotests loadtests securitytests

gh-todo = @echo "make $@: not configured yet (built with the skeleton after the first design)"; exit 1

build:        ## build the service image
\t$(gh-todo)
lint:         ## lint + format check
\t$(gh-todo)
types:        ## type check
\t$(gh-todo)
arch:         ## architecture (layer) contracts
\t$(gh-todo)
test:         ## all tests; coverage per layer, domain 100 % line + branch
\t$(gh-todo)
test-fast:    ## unit tests of the affected code
\t$(gh-todo)
mutate:       ## mutation testing of the whole domain, score >= 60 %
\t$(gh-todo)
mutate-incr:  ## mutation testing of changed domain files, score >= 60 %
\t$(gh-todo)
autotests:    ## service in Docker from a clean state + black-box autotests
\t$(gh-todo)
loadtests:    ## production-like topology + load scenarios + invariant check
\t$(gh-todo)
securitytests:  ## the app started locally + prompt-injection security tests
\t$(gh-todo)
"""


def pristine_defaults():
    """The installed defaults.ini with every value emptied: its sections, keys and comments as
    shipped, without what /gh-setup, the first /gh-shape and the plan review have recorded since,
    and without the team's own lanes (`[lane.<name>]`, written by `gh_quality.py lane define`)."""
    with open(os.path.join(GH_DIR, "defaults.ini"), encoding="utf-8") as f:
        text = f.read()
    text = re.sub(r"^\[lane\.[^\]\n]*\](?:\n(?!\[).*)*\n?", "", text, flags=re.M)
    return re.sub(r"^([A-Za-z0-9_-]+\s*=)[^;\n]*", r"\1 ", text, flags=re.M)
FULL = """## Quality decisions

| Key | Value | Why |
|---|---|---|
| process.tdd_cycle | test | owner wants it |
| tests.scope | domain | |
| tests.coverage_domain | 100 | |
| tests.coverage_other | 70 | |
| tests.mutation | 40 | prototype |
| tests.integration | yes | |
| stages.security | no | internal tool |
| stages.autotests | yes | |
| stages.load | no | no numbers in NFR |

## Build mode
iteratively
"""


class QualityTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root)
        os.makedirs(os.path.join(self.root, ".claude/gh"))
        self.write(gh_quality.DEFAULTS_FILE, pristine_defaults())

    def write(self, rel, text):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def run_cmd(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = gh_quality.main([*args, "--root", self.root])
        return code, out.getvalue().strip()

    def plan(self, text):
        self.write("openspec/changes/ch/test-plan.md", text)

    def test_template_is_valid_and_unrecorded(self):
        self.assertEqual(self.run_cmd("check"), (0, ""))
        self.assertFalse(gh_quality.load(self.root)[2])
        self.assertIn("| stages.load | no | built-in default |", self.run_cmd("table")[1])

    def test_missing_file_means_built_in_values(self):
        os.remove(os.path.join(self.root, gh_quality.DEFAULTS_FILE))
        self.assertEqual(self.run_cmd("get", "tests.mutation"), (0, "60"))

    def test_bad_values_fail_check(self):
        self.write(gh_quality.DEFAULTS_FILE, "[quality]\nmutation = lots\n[owner]\nchannel = fax\n")
        code, out = self.run_cmd("check")
        self.assertEqual(code, 1)
        self.assertIn("whole percentage", out)
        self.assertIn("plannotator, terminal", out)

    def test_change_table_overrides_defaults(self):
        self.plan(FULL)
        self.assertEqual(self.run_cmd("check", "--change", "ch")[0], 0)
        self.assertEqual(self.run_cmd("get", "process.tdd_cycle", "--change", "ch")[1], "test")
        self.assertEqual(self.run_cmd("stages", "--change", "ch")[1], "autotests")
        env = self.run_cmd("env", "--change", "ch")[1]
        self.assertIn("GH_MUTATION=40", env)
        self.assertIn("GH_COVERAGE_OTHER=70", env)

    def test_a_test_plan_without_a_full_table_fails(self):
        self.plan("## Tests\n")
        code, out = self.run_cmd("check", "--change", "ch")
        self.assertEqual(code, 1)
        self.assertIn("stages.load is missing", out)

    def test_unknown_duplicate_and_bad_rows_fail(self):
        self.plan(FULL.replace("| stages.load | no |", "| stages.load | maybe |")
                  + "## Quality decisions\n")
        self.assertIn("one of no, yes", self.run_cmd("check", "--change", "ch")[1])
        self.plan(FULL.replace("| tests.scope | domain |", "| tests.flaky | yes |"))
        self.assertIn("tests.flaky is not a quality key", self.run_cmd("check", "--change", "ch")[1])
        self.plan(FULL.replace("| tests.scope | domain |", "| tests.mutation | 50 |"))
        self.assertIn("appears twice", self.run_cmd("check", "--change", "ch")[1])

    def test_no_test_plan_yet_is_not_a_problem(self):
        self.assertEqual(self.run_cmd("check", "--change", "ch"), (0, ""))

    def test_looser_than_recorded_default_is_a_note_not_a_failure(self):
        self.assertEqual(self.run_cmd("set", "tests.mutation", "60")[0], 0)
        self.assertEqual(self.run_cmd("set", "stages.security", "yes")[0], 0)
        self.plan(FULL)
        code, out = self.run_cmd("check", "--change", "ch")
        self.assertEqual(code, 0)
        self.assertIn("note: tests.mutation = 40 is looser than the project default (60): "
                      "prototype", out)
        self.assertIn("stages.security = no is looser", out)
        self.assertNotIn("coverage_other", out)  # 70 > 0: stricter

    def test_no_notes_before_defaults_are_recorded(self):
        self.plan(FULL)
        self.assertNotIn("note", self.run_cmd("check", "--change", "ch")[1])

    def test_record_copies_the_table_and_keeps_comments(self):
        self.plan(FULL)
        self.assertEqual(self.run_cmd("record", "--change", "ch")[0], 0)
        values, problems, recorded = gh_quality.load(self.root)
        self.assertTrue(recorded)
        self.assertEqual(problems, [])
        self.assertEqual(values["tests.mutation"], "40")
        self.assertEqual(values["stages.security"], "no")
        with open(os.path.join(self.root, gh_quality.DEFAULTS_FILE), encoding="utf-8") as f:
            text = f.read()
        self.assertIn("mutation = 40  ; % mutation score", text)
        self.assertEqual(text.count("mutation ="), 1)

    def test_record_refuses_an_incomplete_table(self):
        self.plan("## Quality decisions\n\n| tests.mutation | 40 | |\n")
        self.assertEqual(self.run_cmd("record", "--change", "ch")[0], 1)
        self.assertFalse(gh_quality.load(self.root)[2])

    def test_set_owner_keys(self):
        self.assertEqual(self.run_cmd("set", "owner.chat", "ru")[0], 0)
        self.assertEqual(self.run_cmd("set", "owner.channel", "terminal")[0], 0)
        self.assertEqual(self.run_cmd("get", "owner.chat")[1], "ru")
        self.assertEqual(self.run_cmd("set", "owner.channel", "fax")[0], 1)

    def test_wave_width_defaults_to_four_and_is_checked(self):
        self.assertEqual(gh_quality.wave_width(self.root), 4)
        self.assertEqual(self.run_cmd("set", "build.wave_width", "2")[0], 0)
        self.assertEqual(gh_quality.wave_width(self.root), 2)
        self.assertEqual(self.run_cmd("set", "build.wave_width", "0")[0], 1)
        self.assertEqual(self.run_cmd("set", "build.wave_width", "wide")[0], 1)
        self.write(gh_quality.DEFAULTS_FILE, "[build]\nwave_width = 40\n")
        self.assertEqual(self.run_cmd("check")[0], 1)
        self.assertEqual(gh_quality.wave_width(self.root), 4)  # the default; `check` reports it

    def test_set_into_a_missing_file_creates_the_section(self):
        os.remove(os.path.join(self.root, gh_quality.DEFAULTS_FILE))
        self.run_cmd("set", "owner.documents", "en")
        self.assertEqual(self.run_cmd("get", "owner.documents")[1], "en")

    def test_project_kind_and_base_are_set_and_exported(self):
        self.assertEqual(self.run_cmd("set", "project.kind", "adopted")[0], 0)
        self.assertEqual(self.run_cmd("set", "project.base", "main")[0], 0)
        self.assertEqual(self.run_cmd("set", "project.base", "main; rm -rf x")[0], 1)
        self.assertEqual(self.run_cmd("set", "project.kind", "legacy")[0], 1)
        env = self.run_cmd("env")[1]
        self.assertIn("GH_PROJECT_KIND=adopted", env)
        self.assertIn("GH_BASE_BRANCH=main", env)

    PACKS = ("# .claude/gh/PROJECT.md\n\n## Rule packs\n\n@rules/common/observability.md\n"
             "@rules/backend/http-api.md\n{extra}\n## Approved stack\n"
             "@rules/domain/crypto/addresses.md mentioned outside the section\n")

    def test_enabled_packs_reads_import_lines_and_code_spans(self):
        self.write(".claude/gh/PROJECT.md", self.PACKS.format(
            extra="`@rules/domain/fintech/payments.md` (path-scoped)\n"
                  "<!-- @rules/game/saves.md -->\n"))
        self.assertEqual(gh_quality.enabled_packs(self.root),
                         ["backend/http-api", "common/observability", "domain/fintech/payments"])

    def test_fintech_pack_requires_security_in_the_change(self):
        self.write(".claude/gh/PROJECT.md", self.PACKS.format(extra="@rules/domain/fintech/money-ledger.md\n"))
        self.plan(FULL)  # stages.security = no
        code, out = self.run_cmd("check", "--change", "ch")
        self.assertEqual(code, 1)
        self.assertIn("stages.security must be yes", out)
        self.assertIn("domain/fintech/money-ledger", out)
        self.plan(FULL.replace("| stages.security | no | internal tool |",
                               "| stages.security | yes | money |"))
        self.assertEqual(self.run_cmd("check", "--change", "ch")[0], 0)

    def test_crypto_pack_requires_security_in_recorded_defaults(self):
        self.write(".claude/gh/PROJECT.md", self.PACKS.format(extra="@rules/domain/crypto/chain-amounts.md\n"))
        self.assertEqual(self.run_cmd("check")[0], 0)  # built-in default is yes
        self.run_cmd("set", "stages.security", "no")
        code, out = self.run_cmd("check")
        self.assertEqual(code, 1)
        self.assertIn("defaults.ini: stages.security must be yes", out)

    def test_security_may_be_no_without_domain_packs(self):
        self.write(".claude/gh/PROJECT.md", self.PACKS.format(extra=""))
        self.plan(FULL)
        self.assertEqual(self.run_cmd("check", "--change", "ch")[0], 0)

    def test_change_name_must_be_kebab_case(self):
        with self.assertRaises(SystemExit):
            with contextlib.redirect_stderr(io.StringIO()):
                gh_quality.main(["check", "--change", "../x"])


    REAL = """gh-todo = @echo "make $@: not configured yet"; exit 1
build lint types arch:
\t$(MAKE) -f Makefile $@
test:  ## all tests
\t$(MAKE) -f Makefile test
test-fast:
\t@echo "fast"
\tpytest -q tests/unit
mutate-incr:
\t$(gh-todo)
mutate:
\t@true
autotests:
\t@echo "autotests: not used, ADR-0004"
loadtests:
\t$(gh-todo)
securitytests:
\t$(gh-todo)
"""

    def test_stubs_lists_needed_targets_that_do_nothing(self):
        self.write(gh_quality.COMMANDS_FILE, self.REAL)
        code, out = self.run_cmd("stubs")
        self.assertEqual(code, 1)
        self.assertIn("make mutate-incr is still a stub", out)
        self.assertNotIn("make test-fast", out)
        self.assertNotIn("make mutate ", out)  # only with --verify
        code, out = self.run_cmd("stubs", "--verify")
        self.assertIn("make mutate is still a stub", out)
        self.assertNotIn("make autotests", out)  # an echo naming an ADR is a decision
        self.assertNotIn("make loadtests", out)  # stages.load = no
        self.write(gh_quality.COMMANDS_FILE, self.REAL.replace("mutate-incr:\n\t$(gh-todo)",
                                                               "mutate-incr:\n\tmutmut run"))
        self.assertEqual(self.run_cmd("stubs")[0], 0)

    def test_stubs_follow_the_change_and_the_contract(self):
        self.write(gh_quality.COMMANDS_FILE, self.REAL.replace("\t$(gh-todo)\nmutate:",
                                                               "\tmutmut run\nmutate:"))
        self.plan(FULL.replace("| stages.load | no | no numbers in NFR |",
                               "| stages.load | yes | NFR |"))
        out = self.run_cmd("stubs", "--change", "ch", "--verify")[1]
        self.assertIn("make loadtests", out)
        self.write("api/openapi.yaml", "openapi: 3.1.0\n")
        self.assertIn("make contract", self.run_cmd("stubs")[1])

    def test_any_contract_under_api_needs_the_contract_target(self):
        self.write(gh_quality.COMMANDS_FILE, self.REAL)
        self.write("api/README.md", "contracts live here\n")
        self.write("api/.gitkeep", "")
        self.assertNotIn("make contract", self.run_cmd("stubs")[1])
        self.assertEqual(gh_quality.contract_files(self.root), [])
        self.write("api/events/order-placed.json", "{}\n")
        self.write("api/proto/orders.proto", 'syntax = "proto3";\n')
        self.assertIn("make contract", self.run_cmd("stubs")[1])
        self.assertEqual(gh_quality.contract_files(self.root),
                         ["api/events/order-placed.json", "api/proto/orders.proto"])
        self.assertEqual(self.run_cmd("contracts")[1].split(),
                         ["api/events/order-placed.json", "api/proto/orders.proto"])

    def test_template_commands_are_all_stubs(self):
        self.write(gh_quality.COMMANDS_FILE, STUB_COMMANDS)
        out = self.run_cmd("stubs")[1]
        for t in ("build", "lint", "types", "arch", "test", "test-fast", "mutate-incr"):
            self.assertIn(f"make {t} is", out)

    def test_installed_commands_define_every_stub_target(self):
        with open(os.path.join(GH_DIR, "commands.mk"), encoding="utf-8") as f:
            installed = gh_quality.recipes(f.read())
        targets = {t for t in gh_quality.recipes(STUB_COMMANDS) if not t.startswith(".")}
        self.assertLessEqual(targets, set(installed))

    def test_fintech_values_below_built_in_are_noted_before_recording(self):
        self.write(".claude/gh/PROJECT.md", self.PACKS.format(extra="@rules/domain/fintech/money-ledger.md\n"))
        self.plan(FULL.replace("| stages.security | no | internal tool |",
                               "| stages.security | yes | money |"))
        code, out = self.run_cmd("check", "--change", "ch")
        self.assertEqual(code, 0)
        self.assertIn("note: tests.mutation = 40 is below the built-in default (60)", out)
        self.assertNotIn("coverage_domain", out)


    LLM_KIT = "## Security kits\n\n<!-- e.g. - `web-api` -->\n- `llm` — owner, 2026-12-15\n"

    def test_security_tests_are_off_unless_the_owner_says_yes(self):
        self.write(gh_quality.COMMANDS_FILE, STUB_COMMANDS)
        self.plan(FULL)
        # neither the llm kit nor an llm-app pack: no decision asked, nothing turned on
        self.assertEqual(gh_quality.security_tests(self.root, "ch"), (None, []))
        self.assertEqual(gh_quality.llm_on(self.root), [])
        self.write(".claude/gh/PROJECT.md", self.LLM_KIT)
        self.assertEqual(gh_quality.llm_on(self.root), ["kit llm"])
        decision, problems = gh_quality.security_tests(self.root, "ch")
        self.assertIsNone(decision)
        self.assertIn("Security tests is missing: kit llm is on", problems[0])
        self.plan(FULL + "\n## Security tests\n\nDecision: no — not in this change\n")
        self.assertEqual(gh_quality.security_tests(self.root, "ch"), (False, []))
        self.assertEqual(self.run_cmd("stages", "--change", "ch")[1], "autotests")
        self.plan(FULL + "\n## Security tests\n\nDecision: **yes** — \"test the chat\", owner\n")
        self.assertEqual(gh_quality.security_tests(self.root, "ch"), (True, []))
        self.assertEqual(self.run_cmd("stages", "--change", "ch")[1], "autotests securitytests")
        self.assertIn("make securitytests is still a stub",
                      self.run_cmd("stubs", "--change", "ch", "--verify")[1])
        self.assertNotIn("securitytests", self.run_cmd("stubs", "--change", "ch")[1])

    def test_security_tests_decision_problems(self):
        self.write(".claude/gh/PROJECT.md", "## Rule packs\n\n@rules/llm-app/untrusted-input.md\n")
        self.assertEqual(gh_quality.llm_on(self.root), ["llm-app/untrusted-input"])
        self.plan(FULL + "\n## Security tests\n\nDecision: yes\n")
        self.assertIn("no owner's words", gh_quality.security_tests(self.root, "ch")[1][0])
        self.plan(FULL + "\n## Security tests\n\nmaybe later\n")
        self.assertIn("`Decision: yes|no", gh_quality.security_tests(self.root, "ch")[1][0])
        # yes while neither the kit nor a pack is on is refused, and turns nothing on
        self.write(".claude/gh/PROJECT.md", "## Rule packs\n")
        self.plan(FULL + "\n## Security tests\n\nDecision: yes — owner, plan review\n")
        self.assertIn("neither the `llm` security kit", gh_quality.security_tests(self.root, "ch")[1][0])
        self.assertFalse(gh_quality.security_tests_on(self.root, "ch"))
        # a lane without design (bug) is not asked: a missing decision counts as no
        self.write(".claude/gh/PROJECT.md", self.LLM_KIT)
        self.plan(FULL)
        self.write("openspec/changes/ch/proposal.md", "## Lane\n\nS\n")
        self.assertEqual(gh_quality.security_tests(self.root, "ch"), (None, []))

    def test_branch_pattern(self):
        self.assertIsNone(gh_quality.validate("project.branch", "feature/<name>"))
        self.assertIn("<name>", gh_quality.validate("project.branch", "feature/x"))
        self.assertIsNotNone(gh_quality.validate("project.branch", "feat/../<name>"))
        self.assertEqual(gh_quality.pr_branch({}, "add-pay"), "feature/add-pay")
        self.assertEqual(gh_quality.pr_branch({"project.branch": "feat/<name>"}, "add-pay"),
                         "feat/add-pay")


PROPOSAL = "## Why\nx\n\n## Lane\n\n<!-- S | Q | M | L -->\n\nM - new behaviour\n\n## Impact\nx\n"
SETUP = ("\n## Setup\n\n| Key | Value | Why |\n|---|---|---|\n"
         "| stages.security | yes | touches login |\n| build.mode | waves | |\n"
         "| review.contract | yes | a new public API |\n")


class LaneTest(unittest.TestCase):
    """The lanes: lanes.ini, the team's own in defaults.ini, the change's lane."""
    setUp = QualityTest.setUp
    write = QualityTest.write
    run_cmd = QualityTest.run_cmd

    def proposal(self, text=PROPOSAL):
        self.write("openspec/changes/ch/proposal.md", text)
        self.write(".claude/change", "ch\n")

    def test_built_in_lanes_are_valid_and_keep_the_minimum(self):
        known, problems = gh_quality.lanes(self.root)
        self.assertEqual(problems, [])
        self.assertEqual(list(known), ["bug", "small", "medium", "large", "chore"])
        for name, lane in known.items():
            self.assertEqual(gh_quality.lane_problems(name, lane), [], name)

    def test_list_shows_steps_stops_size_and_fit(self):
        code, out = self.run_cmd("lane", "list")
        self.assertEqual(code, 0)
        self.assertIn("small — a small feature", out)
        self.assertIn("owner stops: plan review, acceptance; steps: plan-review red-green", out)
        self.assertIn("size: 1-3 tasks", out)
        self.assertNotIn("hour", out)
        self.assertNotRegex(out, r"\bG[1-4]s?\b|\bC1\b")
        self.assertIn("plan-checker: off; verify: trace", out)
        self.assertIn("build:merge interim-demo review", out)

    def test_get_reads_the_proposal_and_falls_back_to_m(self):
        self.assertEqual(self.run_cmd("lane", "get"), (0, ""))
        self.assertEqual(self.run_cmd("lane", "get", "verify"), (0, "full"))
        self.proposal()  # the old letter M of a change started before 3.4
        self.assertEqual(self.run_cmd("lane", "get"), (0, "medium"))
        self.proposal(PROPOSAL.replace("M - new", "large - new"))
        self.assertEqual(self.run_cmd("lane", "get"), (0, "large"))
        self.write("openspec/changes/ch/proposal.md", "## Why\nx\n")
        self.write("openspec/changes/ch/.openspec.yaml", "schema: tdd-clean\nskip_specs: true\n")
        self.assertEqual(self.run_cmd("lane", "get", "--change", "ch"), (0, "bug"))

    def test_build_mode_waves_is_valid_and_an_unknown_word_fails(self):
        self.write("openspec/changes/ch/test-plan.md", FULL.replace("iteratively", "waves"))
        self.assertEqual(gh_quality.effective(self.root, "ch")[1], [])
        self.assertEqual(gh_quality.build_mode(self.root, "ch"), "waves")
        self.write("openspec/changes/ch/test-plan.md", FULL.replace("iteratively", "parallel"))
        self.assertIn("Build mode: one of iteratively, at-once, waves expected, not 'parallel'",
                      gh_quality.effective(self.root, "ch")[1])

    def test_get_build_mode_from_the_plan_else_the_setup_else_the_lane(self):
        self.assertEqual(self.run_cmd("get", "build.mode"), (0, "waves"))  # medium, no change
        self.proposal(PROPOSAL.replace("M - new behaviour", "small - a tweak") + SETUP)
        self.assertEqual(self.run_cmd("get", "build.mode", "--change", "ch"), (0, "waves"))
        self.proposal(PROPOSAL.replace("M - new behaviour", "small - a tweak"))
        self.assertEqual(self.run_cmd("get", "build.mode", "--change", "ch"), (0, "at-once"))
        self.proposal(PROPOSAL.replace("M - new behaviour", "L - a new project"))
        self.assertEqual(self.run_cmd("lane", "get", "build_mode"), (0, "waves"))
        self.assertEqual(self.run_cmd("get", "build.mode", "--change", "ch"), (0, "waves"))
        self.write("openspec/changes/ch/test-plan.md", FULL.replace("iteratively", "at-once"))
        self.assertEqual(self.run_cmd("get", "build.mode", "--change", "ch"), (0, "at-once"))
        self.assertIn("build mode: waves", self.run_cmd("lane", "list")[1])

    def test_set_small_rewrites_the_lane_line_and_its_settings_follow(self):
        self.proposal()
        self.assertEqual(self.run_cmd("lane", "set", "Q", "a small tweak")[0], 0)  # old letter
        with open(os.path.join(self.root, "openspec/changes/ch/proposal.md"), encoding="utf-8") as f:
            text = f.read()
        self.assertIn("small — a small tweak\n", text)
        self.assertNotIn("M - new behaviour", text)
        self.assertIn("<!-- S | Q | M | L -->", text)
        self.assertEqual(self.run_cmd("lane", "get", "verify")[1], "trace")
        self.assertEqual(self.run_cmd("lane", "get", "plan_checker")[1], "off")
        self.assertEqual(self.run_cmd("lane", "get", "mutation")[1], "0")
        self.assertEqual(self.run_cmd("lane", "get", "stages.security")[1], "no")
        self.assertIn("| tests.mutation | 0 | lane small starting value |",
                      self.run_cmd("table", "--change", "ch")[1])
        self.assertEqual(self.run_cmd("lane", "set", "X")[0], 1)

    def test_a_security_pack_keeps_security_on_in_lane_q(self):
        self.proposal(PROPOSAL.replace("M - new", "Q - new"))
        self.write(gh_quality.PROJECT_FILE, "## Rule packs\n@rules/domain/fintech/money-ledger.md\n")
        self.assertEqual(self.run_cmd("lane", "get", "security")[1], "yes")
        self.assertIn("| stages.security | yes | lane small",
                      self.run_cmd("table", "--change", "ch")[1])

    def test_define_saves_an_own_lane_that_is_offered_next_time(self):
        code, out = self.run_cmd("lane", "define", "spike", "from=Q", "time=two hours",
                                 "fits=a throwaway experiment", "load=no")
        self.assertEqual(code, 0, out)
        self.assertIn("[lane.spike]", gh_quality.read(os.path.join(self.root, gh_quality.DEFAULTS_FILE)))
        self.assertIn("spike — a small feature", self.run_cmd("lane", "list")[1])
        self.assertIn("from = small", gh_quality.read(os.path.join(self.root, gh_quality.DEFAULTS_FILE)))
        self.assertNotIn("two hours", gh_quality.read(os.path.join(self.root, gh_quality.DEFAULTS_FILE)))
        self.assertEqual(self.run_cmd("check"), (0, ""))
        self.proposal()
        self.assertEqual(self.run_cmd("lane", "set", "spike")[0], 0)
        self.assertEqual(self.run_cmd("lane", "get", "fits")[1], "a throwaway experiment")
        self.assertEqual(self.run_cmd("lane", "get", "verify")[1], "trace")
        # defined again: replaced, not duplicated
        self.assertEqual(self.run_cmd("lane", "define", "spike", "verify=full")[0], 0)
        self.assertEqual(self.run_cmd("lane", "get", "verify")[1], "full")
        self.assertEqual(self.run_cmd("get", "tests.mutation")[0], 0)

    def test_a_lane_that_drops_the_minimum_is_refused(self):
        for steps, dropped in (
                ("shape red-green gate-task review acceptance branch-check", "plan-review"),
                ("shape plan-review red-green gate-task review branch-check", "acceptance"),
                ("shape G2 gate-task review acceptance branch-check", "red-green"),
                ("shape plan-review red-green review G4 branch-check", "gate-task"),
                ("shape plan-review red-green gate-task acceptance branch-check", "review"),
                ("shape plan-review red-green gate-task review acceptance", "branch-check")):
            code, out = self.run_cmd("lane", "define", "fast", f"steps={steps}")
            self.assertEqual(code, 1)
            self.assertIn(f"lane fast drops {dropped}", out)
            self.assertIn("irremovable minimum", out)
        self.assertFalse(gh_quality.lanes(self.root)[0].get("fast"))

    def test_chore_keeps_its_own_minimum_without_plan_review_or_red(self):
        known = gh_quality.lanes(self.root)[0]
        self.assertEqual(known["chore"]["steps"],
                         "guard gate-task review acceptance branch-check")
        self.assertEqual(gh_quality.lane_problems("chore", known["chore"]), [])
        code, out = self.run_cmd("lane", "define", "deps", "from=chore", "fits=dependency bumps")
        self.assertEqual(code, 0, out)
        for steps, dropped in (("gate-task review acceptance branch-check", "guard"),
                               ("guard review acceptance branch-check", "gate-task"),
                               ("guard gate-task acceptance branch-check", "review"),
                               ("guard gate-task review branch-check", "acceptance")):
            code, out = self.run_cmd("lane", "define", "deps2", "from=chore", f"steps={steps}")
            self.assertEqual(code, 1)
            self.assertIn(f"lane deps2 drops {dropped}", out)
        # a lane not from chore still needs the plan review and RED
        code, out = self.run_cmd("lane", "define", "fast",
                                 "steps=guard gate-task review acceptance branch-check")
        self.assertEqual(code, 1)
        self.assertIn("lane fast drops plan-review", out)

    def test_a_chore_change_reads_as_chore_with_verify_off(self):
        self.proposal(PROPOSAL.replace("M - new behaviour", "chore - bump the linter"))
        self.write("openspec/changes/ch/.openspec.yaml", "schema: tdd-clean\nskip_specs: true\n")
        self.assertEqual(self.run_cmd("lane", "get"), (0, "chore"))
        self.assertEqual(self.run_cmd("lane", "get", "verify"), (0, "off"))
        self.assertEqual(self.run_cmd("lane", "get", "approvals"), (0, "acceptance"))
        self.assertTrue(gh_quality.chore_change(self.root, "ch"))
        self.proposal()
        self.assertFalse(gh_quality.chore_change(self.root, "ch"))
        self.assertFalse(gh_quality.chore_change(self.root, "missing"))

    def test_bad_definitions_are_refused(self):
        self.assertIn("built-in lane", self.run_cmd("lane", "define", "Q", "fits=x")[1])
        self.assertIn("built-in lane", self.run_cmd("lane", "define", "small", "fits=x")[1])
        self.assertIn("unknown key", self.run_cmd("lane", "define", "x", "speed=fast")[1])
        self.assertIn("one of full, trace", self.run_cmd("lane", "define", "x", "verify=half")[1])
        self.assertIn("unknown step", self.run_cmd(
            "lane", "define", "x",
            "steps=plan-review acceptance red-green gate-task review branch-check deploy")[1])

    def test_a_hand_written_lane_that_drops_the_minimum_fails_check(self):
        with open(os.path.join(self.root, gh_quality.DEFAULTS_FILE), "a", encoding="utf-8") as f:
            f.write("\n[lane.yolo]\nsteps = shape red-green gate-task\n")
        code, out = self.run_cmd("check")
        self.assertEqual(code, 1)
        self.assertIn("lane yolo drops plan-review", out)

    def test_check_names_an_unknown_lane_in_the_proposal(self):
        self.proposal(PROPOSAL.replace("M - new", "turbo - new"))
        code, out = self.run_cmd("check", "--change", "ch")
        self.assertEqual(code, 1)
        self.assertIn("names no known lane", out)

    def test_old_team_lanes_keep_working(self):
        with open(os.path.join(self.root, gh_quality.DEFAULTS_FILE), "a", encoding="utf-8") as f:
            f.write("\n[lane.hotfix]\nfrom = S\ntime = 30 minutes\nscenario_budget = 3\n"
                    "steps = G2s red-green gate-task review verify G4 branch-check\n"
                    "\n[lane.big]\nfrom = L\nsteps = shape G1 design G2 scaffold red-green "
                    "gate-task C1 review verify G4 branch-check\n")
        known, problems = gh_quality.lanes(self.root)
        self.assertEqual(problems, [])
        self.assertEqual(known["hotfix"]["steps"],
                         "plan-review red-green gate-task review verify acceptance branch-check")
        self.assertEqual(known["hotfix"]["plan_checker"], "off")  # from bug
        self.assertNotIn("time", known["hotfix"])
        self.assertIn("interim-demo", known["big"]["steps"])
        self.assertEqual(known["big"]["build_mode"], "waves")
        self.assertEqual(self.run_cmd("check"), (0, ""))

    def test_setup_starts_the_quality_decisions_and_the_contract_review(self):
        self.proposal(PROPOSAL + SETUP)
        out = self.run_cmd("table", "--change", "ch")[1]
        self.assertIn("| stages.security | yes | chosen at the start: touches login |", out)
        self.assertEqual(self.run_cmd("get", "review.contract", "--change", "ch"), (0, "yes"))
        self.proposal()
        self.assertEqual(self.run_cmd("get", "review.contract", "--change", "ch"), (0, "no"))
        self.proposal(PROPOSAL + SETUP.replace("| review.contract | yes", "| review.contract | maybe"))
        code, out = self.run_cmd("check", "--change", "ch")
        self.assertEqual(code, 1)
        self.assertIn("proposal.md ## Setup: review.contract = 'maybe'", out)
        self.proposal(PROPOSAL + SETUP + "| tests.speed | 9 | |\n")
        self.assertIn("tests.speed is not a setup key", self.run_cmd("check", "--change", "ch")[1])

    def test_record_leaves_the_lane_starting_values_out(self):
        self.proposal(PROPOSAL.replace("M - new", "Q - new"))
        self.write("openspec/changes/ch/test-plan.md", FULL.replace(
            "| tests.mutation | 40 | prototype |", "| tests.mutation | 0 | lane Q |"))
        code, out = self.run_cmd("record", "--change", "ch")
        self.assertEqual(code, 0, out)
        self.assertIn("left out", out)
        self.assertEqual(self.run_cmd("get", "tests.mutation")[1], "60")
        self.assertEqual(self.run_cmd("get", "tests.coverage_other")[1], "70")


COMPONENTS = """## Components

| Name | Path | Profile | Rule packs |
|---|---|---|---|
| api | `services/api/` | backend | common/* |
| web | `web/` | web | web/a11y |
"""


class UiAutotestsTest(unittest.TestCase):
    """UI E2E: a change touching a web, mobile or desktop component starts with autotests on."""
    setUp = QualityTest.setUp
    write = QualityTest.write
    run_cmd = QualityTest.run_cmd
    proposal = LaneTest.proposal

    def setUp(self):
        QualityTest.setUp(self)
        # a recorded project default of no, as after a backend-only first change
        self.assertIsNone(gh_quality.set_key(self.root, "stages.autotests", "no"))
        self.write(gh_quality.PROJECT_FILE, COMPONENTS)

    def row(self, *args):
        out = self.run_cmd("table", "--change", "ch", *args)[1]
        return [l for l in out.splitlines() if l.startswith("| stages.autotests |")][0]

    def test_a_change_touching_a_ui_component_starts_with_autotests_on(self):
        self.assertEqual(gh_quality.load(self.root)[0]["stages.autotests"], "no")
        self.proposal(PROPOSAL + "\n## Components\n\n- web: the checkout screen\n")
        self.assertEqual(self.row(), "| stages.autotests | yes | UI E2E: the change touches web |")

    def test_a_backend_only_change_keeps_the_project_default(self):
        self.proposal(PROPOSAL + "\n## Components\n\n- api\n")
        self.assertEqual(self.row(), "| stages.autotests | no | project default |")

    def test_without_a_components_section_every_component_counts(self):
        self.proposal()
        self.assertEqual(gh_quality.change_components(self.root, "ch"),
                         [("api", "backend"), ("web", "web")])
        self.assertIn("| yes | UI E2E", self.row())

    def test_mobile_and_desktop_count_and_placeholder_rows_do_not(self):
        self.write(gh_quality.PROJECT_FILE, COMPONENTS.replace("| web | `web/` | web |",
                                                               "| app | `app/` | mobile |")
                   + "| tool | `desk/` | desktop | |\n| <name> | <path> | <profile> | |\n")
        self.proposal()
        self.assertEqual(gh_quality.ui_components(self.root, "ch"), ["app", "tool"])

    def test_lanes_s_and_q_start_with_autotests_off_and_l_on(self):
        for lane, value in (("bug", "no"), ("Q", "no"), ("large", "yes")):
            self.proposal(PROPOSAL.replace("M - new", f"{lane} - new"))
            name = gh_quality.lane_name(lane)
            self.assertEqual(self.row(), f"| stages.autotests | {value} | lane {name} starting value |")

    def test_the_owner_turns_it_off(self):
        self.assertEqual(self.run_cmd("set", "project.ui_autotests", "off")[0], 0)
        self.assertEqual(self.run_cmd("set", "project.ui_autotests", "maybe")[0], 1)
        self.proposal()
        self.assertEqual(self.row(), "| stages.autotests | no | project default |")
        self.assertEqual(self.run_cmd("check"), (0, ""))

    def test_deciding_no_on_a_ui_change_is_a_note_for_g2(self):
        self.proposal()
        self.write("openspec/changes/ch/test-plan.md", FULL.replace(
            "| stages.autotests | yes | |", "| stages.autotests | no | a copy change only |"))
        code, out = self.run_cmd("check", "--change", "ch")
        self.assertEqual(code, 0, out)
        self.assertIn("note: stages.autotests = no while the change touches UI component(s) web "
                      "(UI E2E starts on): a copy change only", out)
        self.proposal(PROPOSAL.replace("M - new", "Q - new"))
        self.assertNotIn("UI component", self.run_cmd("check", "--change", "ch")[1])
        self.proposal(PROPOSAL + "\n## Components\n\napi\n")
        self.assertNotIn("UI component", self.run_cmd("check", "--change", "ch")[1])

    def test_record_leaves_the_ui_starting_value_out(self):
        self.proposal()
        self.write("openspec/changes/ch/test-plan.md", FULL)
        code, out = self.run_cmd("record", "--change", "ch")
        self.assertEqual(code, 0, out)
        self.assertIn("stages.autotests (UI E2E: the change touches web)", out)
        self.assertEqual(self.run_cmd("get", "stages.autotests")[1], "no")


class PluginsTest(unittest.TestCase):
    """`plugins`: the security plugins follow stages.security, the read-by-path ones stay off."""
    write, run_cmd, plan = QualityTest.write, QualityTest.run_cmd, QualityTest.plan

    def setUp(self):
        QualityTest.setUp(self)
        self.write(gh_quality.INSTALL_FILE, "[install]\nmode = local\n")
        self.write(".claude/settings.local.json",
                   '{"enabledPlugins": {"sharp-edges@trailofbits-vendored": true, '
                   '"mattpocock@mattpocock-vendored": true, "other@elsewhere": true}}')

    def plugins(self):
        import json
        with open(os.path.join(self.root, ".claude/settings.local.json"), encoding="utf-8") as f:
            return json.load(f)["enabledPlugins"]

    def test_off_without_security_and_read_by_path_plugins_off(self):
        code, out = self.run_cmd("plugins")
        self.assertEqual(code, 0)
        self.assertIn("plugins: security off", out)
        self.assertIn("/reload-plugins", out)
        found = self.plugins()
        for name in gh_quality.SECURITY_PLUGINS + gh_quality.READ_BY_PATH_PLUGINS:
            self.assertFalse(found[name], name)
        self.assertTrue(found["other@elsewhere"])
        self.assertNotIn("/reload-plugins", self.run_cmd("plugins")[1])

    def test_on_when_the_change_decides_security(self):
        self.plan(FULL.replace("| stages.security | no | internal tool |",
                               "| stages.security | yes | money |"))
        code, out = self.run_cmd("plugins", "--change", "ch")
        self.assertEqual(code, 0)
        self.assertIn("security on (change ch", out)
        self.assertTrue(all(self.plugins()[n] for n in gh_quality.SECURITY_PLUGINS))

    def test_on_from_the_start_screen_before_the_test_plan(self):
        self.write("openspec/changes/ch/proposal.md",
                   "## Setup\n\n| Key | Value | Why |\n|---|---|---|\n"
                   "| stages.security | yes | access |\n")
        self.write(".claude/change", "ch\n")
        self.assertIn("security on", self.run_cmd("plugins")[1])

    def test_on_with_a_fintech_pack(self):
        self.write(gh_quality.PROJECT_FILE,
                   "## Rule packs\n\n@rules/domain/fintech/money-ledger.md\n")
        self.assertIn("security on (pack domain/fintech/money-ledger)", self.run_cmd("plugins")[1])


class InstalledFilesTest(unittest.TestCase):
    """The tests pass in a project whose defaults.ini is recorded (with a team lane) and whose
    commands.mk is filled."""

    def test_quality_tests_ignore_the_projects_filled_files(self):
        gh = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, gh)
        with open(os.path.join(GH_DIR, "defaults.ini"), encoding="utf-8") as f:
            recorded = f.read()
        for key, value in (("chat", "ru"), ("kind", "new"), ("mutation", "40"),
                           ("security", "no"), ("load", "yes"), ("preset", "economy")):
            recorded = re.sub(rf"^{key}\s*=", f"{key} = {value}", recorded, count=1, flags=re.M)
        recorded += "\n[lane.lean]\nfrom = small\nmutation = 0\nsecurity = no\n"
        with open(os.path.join(gh, "defaults.ini"), "w", encoding="utf-8") as f:
            f.write(recorded)
        with open(os.path.join(gh, "commands.mk"), "w", encoding="utf-8") as f:
            f.write(QualityTest.REAL.replace("$(gh-todo)", "pytest -q"))
        result = unittest.TestResult()
        with mock.patch(f"{__name__}.GH_DIR", gh):
            for case in (QualityTest, LaneTest):
                unittest.defaultTestLoader.loadTestsFromTestCase(case).run(result)
        self.assertEqual([str(t) for t, _ in result.failures + result.errors], [])
        self.assertGreater(result.testsRun, 10)


if __name__ == "__main__":
    unittest.main()
