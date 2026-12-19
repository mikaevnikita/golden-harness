"""Tests for guard_paths.py. Run: python3 -I -m unittest discover -s .claude/hooks -p 'test_*.py'"""
import datetime
import json
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guard_paths  # noqa: E402
from guard_paths import ALLOWED  # noqa: E402

CH = "add-payments"
C = f"openspec/changes/{CH}"
PY = {"code": ["src/*", "migrations/*"], "build": ["pyproject.toml", "Makefile"],
      "tests": ["tests/*"], "autotests": ["autotests/*"], "loadtests": ["loadtests/*"]}
GO = {"code": ["cmd/*", "internal/*"], "build": ["go.mod", "go.sum"],
      "tests": ["*_test.go"], "autotests": ["autotests/*"], "loadtests": ["loadtests/*"]}


def decide(rel, phase, change, protected=(), readonly=(), paths=PY):
    return guard_paths.decide(rel, phase, change, protected, readonly, paths)


class StageMapTests(unittest.TestCase):
    """One allowed and one blocked path for every stage."""

    CASES = {
        "init": ("openspec/config.yaml", "api/openapi.yaml"),
        "idle": (None, "src/app/main.py"),
        "shape": (f"{C}/proposal.md", f"{C}/design.md"),
        "design": ("api/openapi.yaml", f"{C}/test-plan.md"),
        "design:skeleton": (".claude/gh/gh.mk", "api/openapi.yaml"),
        "design:plan": (f"{C}/test-plan.md", "openspec/adr/0002-x.md"),
        "build:scaffold": ("src/domain/order.py", "tests/test_order.py"),
        "build:red": ("tests/domain/test_order.py", "src/domain/order.py"),
        "build:green": ("src/domain/order.py", "tests/test_order.py"),
        "build:merge": (f"docs/build/{CH}/merge-1.md", "api/openapi.yaml"),
        "build:review": (f"docs/build/{CH}/review.md", "src/domain/order.py"),
        "build:e2e": ("autotests/test_pay.py", "src/domain/order.py"),
        "build:amend": (f"{C}/tasks.md", f"{C}/design.md"),
        "verify": (f"docs/verify/{CH}/round-1/acceptance.md", "autotests/test_pay.py"),
        "release": ("README.md", "src/domain/order.py"),
    }

    def test_every_stage_has_a_case(self):
        self.assertEqual(set(self.CASES), set(ALLOWED))

    def test_allowed_and_blocked_per_stage(self):
        for phase, (ok, bad) in self.CASES.items():
            with self.subTest(phase=phase):
                if ok:
                    self.assertIsNone(decide(ok, phase, CH))
                self.assertIsNotNone(decide(bad, phase, CH))


class RuleTests(unittest.TestCase):
    def test_unknown_stage_blocks_everything(self):
        self.assertIn("unknown stage", decide("README.md", "prd", CH))

    def test_invalid_change_name_blocks(self):
        self.assertIn("invalid change", decide(f"{C}/proposal.md", "shape", "../x"))

    def test_state_files_are_always_blocked(self):
        for path in (".claude/phase", ".claude/change", ".claude/fix-round",
                     ".claude/protected-interfaces.txt", ".claude/gh/vendor/mattpocock/x.md",
                     "openspec/specs/pay/spec.md", "openspec/changes/archive/old/tasks.md"):
            for phase in ALLOWED:
                with self.subTest(path=path, phase=phase):
                    self.assertIsNotNone(decide(path, phase, CH))

    def test_explanations_are_writable_in_every_stage(self):
        for phase in ALLOWED:
            for change in (CH, ""):
                with self.subTest(phase=phase, change=change):
                    self.assertIsNone(decide("docs/explain/2026-12-12-payments.md", phase, change))
        self.assertIsNotNone(decide("docs/explain/x.md", "idle", "", readonly=["docs/explain/x.md"]))

    def test_amend_window_opens_only_the_named_files(self):
        window = (f"{C}/design.md", ".claude/gh/suppressions.txt")
        for rel in window:
            self.assertIsNone(guard_paths.decide(rel, "build:amend", CH, window=window))
        for rel in (f"{C}/specs/pay/spec.md", "api/openapi.yaml", "src/domain/order.py",
                    "openspec/adr/0007-x.md", ".claude/amend", ".claude/phase-log"):
            with self.subTest(rel=rel):
                self.assertIsNotNone(guard_paths.decide(rel, "build:amend", CH, paths=PY,
                                                        agent="", window=window))
        self.assertIsNotNone(decide(f"{C}/design.md", "build:green", CH))

    def test_readonly_files_are_always_blocked(self):
        self.assertIsNotNone(decide("docs/task.md", "design:skeleton", CH, readonly=["docs/task.md"]))

    def test_tasks_of_active_change_writable_in_every_stage(self):
        for phase in ALLOWED:
            with self.subTest(phase=phase):
                self.assertIsNone(decide(f"{C}/tasks.md", phase, CH))

    def test_rulings_of_active_change_writable_in_every_stage(self):
        for phase in ALLOWED:
            with self.subTest(phase=phase):
                self.assertIsNone(decide(f"{C}/notes/rulings.md", phase, CH))

    def test_tasks_not_writable_without_active_change(self):
        self.assertIsNotNone(decide(f"{C}/tasks.md", "shape", None))

    def test_other_change_is_blocked(self):
        reason = decide("openspec/changes/other/proposal.md", "shape", CH)
        self.assertIn("only the active change", reason)

    def test_contract_only_in_design(self):
        self.assertIsNone(decide("api/openapi.yaml", "design", CH))
        for phase in set(ALLOWED) - {"design"}:
            with self.subTest(phase=phase):
                self.assertIsNotNone(decide("api/openapi.yaml", phase, CH))

    def test_protected_interface_blocked_in_green_only(self):
        prot = ["src/application/ports.py"]
        self.assertIn("protected interface",
                      decide("src/application/ports.py", "build:green", CH, protected=prot))
        self.assertIsNone(decide("src/application/ports.py", "build:scaffold", CH, protected=prot))

    def test_change_scoped_reports_need_active_change(self):
        self.assertIsNotNone(decide(f"docs/build/{CH}/review.md", "build:review", None))
        self.assertIsNotNone(decide("docs/build/other/review.md", "build:review", CH))


class StackPathTests(unittest.TestCase):
    """Stack paths come from paths.ini, so the guard works for any language."""

    def test_go_tests_next_to_code_belong_to_red_only(self):
        self.assertIsNone(decide("internal/wallet/wallet_test.go", "build:red", CH, paths=GO))
        self.assertIn("belongs to tests",
                      decide("internal/wallet/wallet_test.go", "build:green", CH, paths=GO))
        self.assertIsNone(decide("internal/wallet/wallet.go", "build:green", CH, paths=GO))
        self.assertIsNone(decide("go.mod", "build:green", CH, paths=GO))

    def test_autotests_win_over_a_broad_tests_glob(self):
        self.assertIsNone(decide("autotests/pay_test.go", "build:e2e", CH, paths=GO))
        self.assertIsNotNone(decide("autotests/pay_test.go", "build:red", CH, paths=GO))

    def test_skeleton_writes_every_group(self):
        for path in ("internal/x.go", "go.mod", "internal/x_test.go", "autotests/a_test.go"):
            with self.subTest(path=path):
                self.assertIsNone(decide(path, "design:skeleton", CH, paths=GO))

    def test_living_docs_live_in_openspec(self):
        for rel in ("openspec/glossary.md", "openspec/architecture.md", "openspec/adr/0002-x.md"):
            with self.subTest(rel=rel):
                self.assertIsNone(decide(rel, "design", CH))
        self.assertIsNone(decide("openspec/glossary.md", "shape", CH))
        self.assertIsNotNone(decide("docs/adr/0002-x.md", "design", CH))

    def test_unconfigured_paths_say_so_but_reports_still_pass(self):
        self.assertIn("filled when the skeleton is built", decide("src/x.py", "build:green", CH, paths={}))
        self.assertIsNone(decide(f"docs/build/{CH}/red.log", "build:red", CH, paths={}))


class ContentTests(unittest.TestCase):
    """Deterministic content rules: they judge only what a write adds."""

    def content(self, rel, old, new, phase="build:red", paths=PY, ok=(), cycle="task"):
        return guard_paths.check_content(rel, phase, old, new, paths, ok, cycle)

    def test_skip_and_focus_markers_in_tests_block(self):
        for line in ("it.only('pays', () => {})", "describe.skip('x', f)", "xit('x', f)",
                     "t.Skip(\"later\")", "#[ignore]", "@pytest.mark.skip(reason='x')",
                     "@pytest.mark.xfail", "@Disabled"):
            with self.subTest(line=line):
                self.assertIn("skipped or focused", self.content("tests/test_x.py", "", line))

    def test_skip_markers_of_other_languages_block(self):
        cases = {
            "spec/pay_spec.rb": ['skip "later"', "  pending", 'xit "pays" do', 'xcontext "x" do'],
            "tests/PayTests.cs": ['[Fact(Skip = "flaky")]', "[Ignore]", '[Ignore("x")]',
                                  "[Explicit]"],
            "tests/PayTest.php": ["$this->markTestSkipped('x');",
                                  "$this->markTestIncomplete();"],
            "Tests/PayTests.swift": ['throw XCTSkip("x")', "try XCTSkipIf(true)",
                                     '@Test(.disabled("x")) func pays() {}'],
            "test/pay_test.dart": ["test('pays', () {}, skip: true);"],
            "tests/PayTest.java": ["@Disabled", '@DisabledOnOs(OS.MAC)', '@DisabledIf("x")',
                                   "assumeTrue(false);", "@Test(enabled = false)"],
            "tests/PayTest.kt": ['xtest("pays") {}', 'xshould("pay") {}',
                                 'test("pays").config(enabled = false) {}'],
        }
        paths = {"tests": ["spec/*", "tests/*", "Tests/*", "test/*"]}
        for rel, lines in cases.items():
            for line in lines:
                with self.subTest(line=line):
                    self.assertIn("skipped or focused",
                                  self.content(rel, "", line, paths=paths))

    def test_ordinary_test_code_is_not_a_skip_marker(self):
        paths = {"tests": ["spec/*", "tests/*"]}
        for rel, text in (("spec/a_spec.rb", 'it "skips weekends" do\n  expect(skip_days).to eq 2\nend\n'),
                          ("tests/A.cs", "var pending = orders.Where(o => o.Pending);\n"),
                          ("tests/test_a.py", "skipped = [x for x in xs if x.skip]\n"),
                          ("tests/PayTest.kt", 'val enabled = flags.isEnabled("x")\n'),
                          ("tests/PayTest.java", "assertTrue(paid);\n")):
            with self.subTest(rel=rel):
                self.assertIsNone(self.content(rel, "", text, paths=paths))

    def test_existing_marker_does_not_block_an_unrelated_edit(self):
        old = "@pytest.mark.skip\ndef test_a(): ...\n"
        self.assertIsNone(self.content("tests/test_x.py", old, old + "\n# note\n"))

    def test_suppressions_block_unless_listed(self):
        for line in ("x = f()  # noqa: E501", "y: int = g()  # type: ignore",
                     "// eslint-disable-next-line", "// @ts-ignore", "x := 1 //nolint",
                     "if x:  # pragma: no cover"):
            with self.subTest(line=line):
                self.assertIn("suppression", self.content("src/a.py", "", line, "build:green"))
        self.assertIsNone(self.content("src/gen/a.py", "", "# noqa", "build:green",
                                       ok=["src/gen/*"]))

    def test_suppressions_of_other_languages_block(self):
        for rel, line in (("lib/pay.rb", "x = 1 # rubocop:disable Style/Foo"),
                          ("lib/pay.rb", "# :nocov:"),
                          ("src/Pay.cs", "#pragma warning disable CS8618"),
                          ("src/Pay.cs", '[SuppressMessage("x", "y")]'),
                          ("src/Pay.cs", "[ExcludeFromCodeCoverage]"),
                          ("src/Pay.cs", "#nullable disable"),
                          ("src/Pay.php", "/** @phpstan-ignore-next-line */"),
                          ("src/Pay.php", "/** @psalm-suppress MixedAssignment */"),
                          ("src/Pay.php", "// phpcs:ignore"),
                          ("src/Pay.swift", "// swiftlint:disable force_cast"),
                          ("lib/pay.dart", "// ignore: avoid_print"),
                          ("src/lib.rs", "#![allow(dead_code)]"),
                          ("contracts/src/Pay.sol", "// slither-disable-next-line reentrancy-eth"),
                          ("contracts/src/Pay.sol", "// solhint-disable-next-line"),
                          ("src/main/Pay.kt", '@file:Suppress("unused")'),
                          ("src/main/Pay.kt", '@Suppress("MagicNumber")'),
                          ("src/main/Pay.kt", "// ktlint-disable"),
                          ("src/main/Pay.java", "int x = 1; // NOSONAR"),
                          ("src/main/Pay.java", "int x = 1; // NOPMD"),
                          ("src/main/Pay.java", "// CHECKSTYLE:OFF"),
                          ("src/main/Pay.java", '@SuppressFBWarnings("EI_EXPOSE_REP")'),
                          ("src/main/Pay.java", '@SuppressWarnings("unchecked")'),
                          ("src/main/Pay.kt", '@SuppressLint("NewApi")'),
                          ("src/main/Pay.java", "@lombok.Generated"),
                          ("src/main/Pay.java", "@Generated")):
            with self.subTest(line=line):
                self.assertIn("suppression", self.content(rel, "", line, "build:green"))

    SCANNER_AND_MUTATION_MARKERS = (
        ("src/pay.py", "q = run(sql)  # nosemgrep: python.sqlalchemy.raw-query"),
        ("src/pay.ts", "// nosem"),
        ("src/pay.ts", "// biome-ignore lint/suspicious/noExplicitAny: legacy"),
        ("src/pay.ts", 'const key = "abc"; // gitleaks:allow'),
        ("src/pay.ts", "// Stryker disable next-line all"),
        ("src/Pay.cs", "// Stryker disable all"),
        ("src/pay.py", "if x:  # pragma: no mutate"),
        ("src/pay.py", "if x:  # pragma: no branch"),
        ("src/pay.py", 'TOKEN = "x"  # pragma: allowlist secret'),
        ("src/pay.py", "# pragma: allowlist nextline secret"),
        ("src/pay.py", 'TOKEN = "x"  # trufflehog:ignore'),
        ("src/pay.js", "eval(x); // lgtm[js/code-injection]"),
        ("src/pay.js", "eval(x); // codeql[js/code-injection]"),
        ("src/lib.rs", "#[mutants::skip]"),
        ("src/Pay.php", "/** @infection-ignore-all */"),
        ("src/pay.py", "# ruff: noqa: E501"),
        ("src/pay.py", "# flake8: noqa"),
        ("src/pay.py", "# mypy: ignore-errors"),
        ("src/pay.py", "x = f()  # pyre-ignore[6]"),
        ("src/pay.py", "x = f()  # pytype: disable=attribute-error"),
        ("src/pay.ts", "// deno-lint-ignore no-explicit-any"),
        ("src/pay.ts", "// oxlint-disable-next-line no-console"),
        ("src/pay.css", "/* stylelint-disable color-no-hex */"),
        ("src/pay.go", "//lint:ignore SA1019 the old API is still needed"),
        ("src/run.sh", "# shellcheck disable=SC2086"),
        ("src/Dockerfile", "# hadolint ignore=DL3008"),
        ("src/main.tf", "#checkov:skip=CKV_AWS_20:public bucket"),
        ("src/main.tf", "#tfsec:ignore:aws-s3-enable-bucket-logging"),
        ("src/main.tf", "#trivy:ignore:AVD-AWS-0089"),
    )

    def test_scanner_mutation_and_newer_linter_markers_block_unless_listed(self):
        for rel, line in self.SCANNER_AND_MUTATION_MARKERS:
            with self.subTest(line=line):
                self.assertIn("suppression", self.content(rel, "", line, "build:green"))
                self.assertIsNone(self.content(rel, "", line, "build:green", ok=["src/*"]))

    def test_words_near_the_new_markers_do_not_block(self):
        for line in ("nosemantic = 1", "codeql_db = load()", "lgtm = True",
                     "stryker = Config()", "mutants = []"):
            with self.subTest(line=line):
                self.assertIsNone(self.content("src/pay.py", "", line, "build:green"))

    def test_set_up_stages_and_workflow_files_are_exempt(self):
        self.assertIsNone(self.content("src/a.py", "", "# noqa", "design:skeleton"))
        self.assertIsNone(self.content(".claude/gh/scripts/x.py", "", "# noqa", "build:green"))
        self.assertIsNone(self.content(".claude/gh/canaries/test.patch", "",
                                       "+@pytest.mark.skip", "design:skeleton"))

    def test_one_test_per_write_when_cycle_is_test(self):
        two = "def test_a():\n    pass\n\ndef test_b():\n    pass\n"
        self.assertIsNone(self.content("tests/test_x.py", "", two))
        self.assertIn("adds 2 tests", self.content("tests/test_x.py", "", two, cycle="test"))
        one_more = "def test_a():\n    pass\n"
        self.assertIsNone(self.content("tests/test_x.py", one_more, two, cycle="test"))
        js = "it('a', () => {})\nit(\"b\", () => {})\n"
        self.assertIn("adds 2 tests", self.content("test/a.test.ts", "", js,
                                                   paths={"tests": ["test/*"]}, cycle="test"))

    def test_one_test_per_write_in_other_languages(self):
        paths = {"tests": ["spec/*", "tests/*", "Tests/*", "test/*"]}
        two = {
            "spec/pay_spec.rb": 'it "pays" do\nend\nit "refunds" do\nend\n',
            "tests/pay_test.rb": "def test_pays\nend\ndef test_refunds\nend\n",
            "tests/PayTests.cs": "[Fact]\npublic void Pays() {}\n[Theory]\n[InlineData(1)]\npublic void Refunds(int x) {}\n",
            "tests/PayTests.java": "@Test\nvoid pays() {}\n@Test\nvoid refunds() {}\n",
            "tests/PayParamTests.java": "@ParameterizedTest\n@ValueSource(ints = {1})\nvoid pays(int x) {}\n@RepeatedTest(3)\nvoid refunds() {}\n",
            "tests/PayFactoryTests.kt": "@TestFactory\nfun pays() = listOf()\n@Test\nfun `refunds`() {}\n",
            "tests/PaySpec.kt": 'class PaySpec : StringSpec({\n    "pays" {\n    }\n    "refunds" {\n    }\n})\n',
            "tests/PayShould.kt": 'should("pay") {}\nshould("refund") {}\n',
            "tests/PayTest.php": "public function testPays(): void {}\npublic function testRefunds(): void {}\n",
            "Tests/PayTests.swift": "    func testPays() {}\n    func testRefunds() {}\n",
            "test/pay_test.dart": "test('pays', () {});\ntestWidgets('refunds', (t) async {});\n",
        }
        for rel, text in two.items():
            with self.subTest(rel=rel):
                self.assertIn("adds 2 tests", self.content(rel, "", text, paths=paths,
                                                           cycle="test"))
        go = "func TestPays(t *testing.T) {}\nfunc testHelper() {}\n"
        self.assertIsNone(self.content("tests/pay_test.go", "", go, paths=paths, cycle="test"))

    def test_baselines_are_exempt_from_content_rules_only(self):
        ts = {"tests": ["src/*.test.tsx", "src/**/__snapshots__/*", "e2e/*"],
              "autotests": ["e2e/*"]}
        snap = ("exports[`list renders 1`] = `\n<li>test(\"a\")</li>\n<li>it('b')</li>\n"
                "<li>x.only(1)</li>`;\n")
        for rel in ("src/list/__snapshots__/list.test.tsx.snap", "e2e/orders.spec.ts-snapshots/a.png",
                    "e2e/__screenshots__/orders.png", "ios/Tests/__Snapshots__/OrdersTests/a.png",
                    "test/goldens/orders.png"):
            with self.subTest(rel=rel):
                self.assertIsNone(self.content(rel, "", snap, paths=ts, cycle="test"))
        self.assertIn("adds 2 tests", self.content("src/list.test.tsx", "",
                                                   "it('a', f)\nit('b', f)\n", paths=ts,
                                                   cycle="test"))
        # The path rules still apply: a baseline in a test group is written by its owner only.
        self.assertIn("belongs to tests",
                      guard_paths.decide("src/list/__snapshots__/a.snap", "build:green", "ch",
                                         paths={"tests": ["src/**/__snapshots__/*"]}))

    def test_lint_and_ci_config_only_when_setting_up(self):
        for rel in (".eslintrc.json", "ruff.toml", ".golangci.yml", ".github/workflows/ci.yml",
                    ".rubocop.yml", "Directory.Build.props", ".globalconfig", "phpstan.neon",
                    ".swiftlint.yml", "analysis_options.yaml", "clippy.toml"):
            with self.subTest(rel=rel):
                self.assertIn("configures the linter", decide(rel, "build:green", CH))
                self.assertIn("configures the linter", decide(rel, "design", CH))
                self.assertIsNone(decide(rel, "design:skeleton", CH))
        paths = dict(PY, config=["pyproject.toml"])
        self.assertIn("configures the linter", decide("pyproject.toml", "build:green", CH,
                                                      paths=paths))

    def test_no_verify_commands_block(self):
        for cmd in ("git commit --no-verify -m x", "git commit -nm x", "git push --no-verify",
                    "git -c core.hooksPath=/dev/null commit -m x", "HUSKY=0 git commit -m x"):
            with self.subTest(cmd=cmd):
                self.assertIn("skips git hooks", guard_paths.check_command(cmd))
        for cmd in ("git commit -m 'fix'", "git commit --amend", "ls -n && git status"):
            with self.subTest(cmd=cmd):
                self.assertIsNone(guard_paths.check_command(cmd))


    def test_a_subagent_does_not_park_a_task_or_drop_a_running_agent(self):
        for cmd in ("python3 -I .claude/gh/scripts/gh_wave.py wait 1.2 --change ch --question x",
                    "python3 -I .claude/gh/scripts/gh_wave.py answered 1.2 --change ch",
                    "python3 -I .claude/gh/scripts/gh_timing.py stopped a1",
                    "echo {} > .claude/waiting.json"):
            with self.subTest(cmd=cmd):
                self.assertIn("state files", guard_paths.check_command(cmd, "implementer"))
                self.assertIsNone(guard_paths.check_command(cmd))
        self.assertIsNone(guard_paths.check_command(
            "python3 -I .claude/gh/scripts/gh_wave.py waiting --change ch", "implementer"))
        self.assertIn("never edited by tools",
                      guard_paths.decide(".claude/waiting.json", "build:red", CH))

class AgentTests(unittest.TestCase):
    """Rule 11: in build:* stages each stack group is written by its own subagent."""

    def test_each_group_has_its_writer(self):
        cases = [("build:scaffold", "src/domain/order.py", "domain-scaffolder", "test-writer"),
                 ("build:red", "tests/test_order.py", "test-writer", "implementer"),
                 ("build:green", "pyproject.toml", "implementer", "test-writer"),
                 ("build:e2e", "autotests/test_pay.py", "autotest-writer", "loadtest-writer"),
                 ("build:e2e", "loadtests/pay.js", "loadtest-writer", "autotest-writer")]
        for phase, rel, ok, bad in cases:
            with self.subTest(rel=rel):
                self.assertIsNone(guard_paths.decide(rel, phase, CH, paths=PY, agent=ok))
                self.assertIn(f"not {bad}", guard_paths.decide(rel, phase, CH, paths=PY, agent=bad))
                self.assertIn("rule 11", guard_paths.decide(rel, phase, CH, paths=PY, agent=""))

    def test_plugin_scoped_names_and_go_tests_inside_code(self):
        self.assertIsNone(guard_paths.decide("internal/pay.go", "build:green", CH, paths=GO,
                                             agent="gh:implementer"))
        self.assertIn("test-writer", guard_paths.decide("internal/pay_test.go", "build:green", CH,
                                                        paths=GO, agent="implementer"))

    def test_black_box_writers_draft_ahead_once_their_stage_is_approved(self):
        rel = "autotests/test_pay.py"
        self.assertIsNotNone(guard_paths.decide(rel, "build:green", CH, paths=PY,
                                                agent="autotest-writer"))
        self.assertIsNone(guard_paths.decide(rel, "build:green", CH, paths=PY,
                                             agent="autotest-writer", drafts=("autotests",)))
        self.assertIsNotNone(guard_paths.decide("loadtests/a.js", "build:red", CH, paths=PY,
                                                agent="loadtest-writer", drafts=("autotests",)))
        self.assertIsNotNone(guard_paths.decide(rel, "design:plan", CH, paths=PY,
                                                agent="autotest-writer", drafts=("autotests",)))

    def test_security_tests_need_the_owners_yes(self):
        paths = dict(PY, securitytests=["securitytests/*"])
        rel = "securitytests/test_injection.py"
        on = ("securitytests",)
        # off by default: no stage and no subagent writes them, the skeleton neither
        for phase, agent in (("build:e2e", "securitytest-writer"), ("design:skeleton", "")):
            with self.subTest(phase=phase):
                self.assertIn("Decision: yes", guard_paths.decide(rel, phase, CH, paths=paths,
                                                                  agent=agent))
        self.assertIsNone(guard_paths.decide(rel, "build:e2e", CH, paths=paths,
                                             agent="securitytest-writer", drafts=on))
        self.assertIsNone(guard_paths.decide(rel, "build:green", CH, paths=paths,
                                             agent="securitytest-writer", drafts=on))
        self.assertIn("not autotest-writer", guard_paths.decide(
            rel, "build:e2e", CH, paths=paths, agent="autotest-writer", drafts=on))
        self.assertIn("not securitytest-writer", guard_paths.decide(
            "autotests/test_pay.py", "build:e2e", CH, paths=paths, agent="securitytest-writer",
            drafts=on))
        self.assertIn("only securitytest-writer", guard_paths.decide(
            rel, "build:green", CH, paths=paths, agent="test-writer", drafts=on))
        self.assertIsNotNone(guard_paths.decide(rel, "verify", CH, paths=paths, drafts=on))

    def test_document_stages_are_written_by_their_subagent_or_the_main_session(self):
        cases = [("design:skeleton", "src/app.py", "skeleton-builder"),
                 ("design:skeleton", ".claude/gh/paths.ini", "skeleton-builder"),
                 ("design:skeleton", ".github/workflows/ci.yml", "skeleton-builder"),
                 ("design:skeleton", ".claude/gh/canaries/lint.patch", "skeleton-builder"),
                 ("design:plan", f"{C}/test-plan.md", "planner"),
                 ("design:plan", f"{C}/plan.md", "planner"),
                 ("design:plan", f"{C}/tasks.md", "planner")]
        for phase, rel, writer in cases:
            with self.subTest(rel=rel):
                self.assertIsNone(guard_paths.decide(rel, phase, CH, paths=PY, agent=writer))
                self.assertIsNone(guard_paths.decide(rel, phase, CH, paths=PY,
                                                     agent="gh:" + writer))
                self.assertIsNone(guard_paths.decide(rel, phase, CH, paths=PY, agent=""))
        self.assertIn("only planner", guard_paths.decide(f"{C}/plan.md", "design:plan", CH,
                                                         paths=PY, agent="implementer"))
        self.assertIn("only skeleton-builder", guard_paths.decide(
            "src/app.py", "design:skeleton", CH, paths=PY, agent="general-purpose"))
        # each writer only in its own stage
        self.assertIsNotNone(guard_paths.decide(f"{C}/plan.md", "design:skeleton", CH,
                                                paths=PY, agent="planner"))
        self.assertIsNotNone(guard_paths.decide("src/app.py", "design:plan", CH, paths=PY,
                                                agent="skeleton-builder"))
        self.assertIsNotNone(guard_paths.decide("src/app.py", "build:green", CH, paths=PY,
                                                agent="skeleton-builder"))

    def test_skeleton_builder_builds_ahead_in_design(self):
        for rel in ("src/app.py", ".claude/gh/paths.ini", ".github/workflows/ci.yml",
                    "Makefile", "tests/test_smoke.py", "ruff.toml"):
            with self.subTest(rel=rel):
                self.assertIsNone(guard_paths.decide(rel, "design", CH, paths=PY,
                                                     agent="skeleton-builder"))
                self.assertIsNone(guard_paths.decide(rel, "design", CH, paths=PY,
                                                     agent="gh:skeleton-builder"))
        # only skeleton-builder: not the main session, not another subagent
        for agent in ("", "planner", "general-purpose", None):
            with self.subTest(agent=agent):
                self.assertIsNotNone(guard_paths.decide("src/app.py", "design", CH, paths=PY,
                                                        agent=agent))
        # it follows design:skeleton's rules: the contract stays the main session's
        self.assertIsNotNone(guard_paths.decide("api/openapi.yaml", "design", CH, paths=PY,
                                                agent="skeleton-builder"))
        self.assertIsNone(guard_paths.decide("api/openapi.yaml", "design", CH, paths=PY,
                                             agent=""))
        # design.md is the main session's while it writes design: renames go to a note
        design = f"openspec/changes/{CH}/design.md"
        reason = guard_paths.decide(design, "design", CH, paths=PY, agent="skeleton-builder")
        self.assertIn("notes/skeleton-renames.md", reason)
        self.assertIsNone(guard_paths.decide(f"openspec/changes/{CH}/notes/skeleton-renames.md",
                                             "design", CH, paths=PY, agent="skeleton-builder"))
        self.assertIsNotNone(guard_paths.decide(f"openspec/changes/{CH}/notes/interview.md",
                                                "design", CH, paths=PY, agent="skeleton-builder"))
        self.assertIsNone(guard_paths.decide(design, "design", CH, paths=PY, agent=""))
        self.assertIsNone(guard_paths.decide(design, "design:skeleton", CH, paths=PY,
                                             agent="skeleton-builder"))
        self.assertEqual(guard_paths.acting_stage("design", "skeleton-builder"), "design:skeleton")
        self.assertEqual(guard_paths.acting_stage("design", ""), "design")
        self.assertEqual(guard_paths.acting_stage("design:plan", "skeleton-builder"), "design:plan")

    def test_drafts_are_written_in_the_stage_before_their_documents(self):
        # shape: drafts of design and of the test plan go to notes/drafts/, by any subagent
        for agent in ("", "planner", "general-purpose"):
            self.assertIsNone(guard_paths.decide(f"{C}/notes/drafts/design.md", "shape", CH,
                                                 paths=PY, agent=agent))
        self.assertIsNotNone(guard_paths.decide(f"{C}/design.md", "shape", CH, paths=PY,
                                                agent="planner"))
        # verify: the release drafts, nothing else of release
        for rel in ("README.md", "CHANGELOG.md", "pr.md", "living-docs.md"):
            self.assertIsNone(guard_paths.decide(f"docs/release/{CH}/drafts/{rel}", "verify",
                                                 CH, paths=PY, agent="general-purpose"))
        for rel in ("README.md", "CHANGELOG.md", f"docs/release/{CH}/pr.md",
                    "openspec/architecture.md", f"docs/release/other/drafts/pr.md"):
            with self.subTest(rel=rel):
                self.assertIsNotNone(guard_paths.decide(rel, "verify", CH, paths=PY,
                                                        agent="general-purpose"))

    def test_review_and_security_share_build_review(self):
        for agent in ("reviewer", "ui-reviewer", "security-auditor", ""):
            self.assertIsNone(guard_paths.decide(f"docs/build/{CH}/security-1.md",
                                                 "build:review", CH, paths=PY, agent=agent))
        # review of a finished wave while the next one builds: reports only
        self.assertIsNone(guard_paths.decide(f"docs/build/{CH}/review-1.md", "build:green",
                                             CH, paths=PY, agent="reviewer"))
        self.assertIsNotNone(guard_paths.decide("src/app.py", "build:green", CH, paths=PY,
                                                agent="reviewer"))

    def test_timing_state_is_never_edited(self):
        self.assertIn("never edited", guard_paths.decide(".claude/timing.json", "idle", None))

    def test_skeleton_and_reports_are_not_agent_bound(self):
        self.assertIsNone(guard_paths.decide("src/app.py", "design:skeleton", CH, paths=PY, agent=""))
        self.assertIsNone(guard_paths.decide(f"docs/build/{CH}/r.md", "build:review", CH,
                                             paths=PY, agent=""))


class ChoreTests(unittest.TestCase):
    """A chore change: the implementer changes configuration and docs in build:green."""

    def test_the_implementer_writes_config_and_docs_in_a_chore_only(self):
        for rel in ("ruff.toml", ".github/workflows/ci.yml", "README.md", "docs/setup.md"):
            with self.subTest(rel=rel):
                self.assertIsNone(guard_paths.decide(rel, "build:green", CH, paths=GO, agent="implementer",
                                         chore=True))
                self.assertIsNotNone(guard_paths.decide(rel, "build:green", CH, paths=GO,
                                            agent="implementer"))
                self.assertIn("brief it", guard_paths.decide(rel, "build:green", CH, paths=GO, agent="",
                                                 chore=True))
                self.assertIsNotNone(guard_paths.decide(rel, "build:red", CH, paths=GO, agent="implementer",
                                            chore=True))

    def test_a_chore_still_keeps_workflow_files_contract_and_tests(self):
        for rel in (".claude/gh/WORKFLOW.md", f"{C}/proposal.md", "openspec/glossary.md",
                    "api/README.md", f"docs/verify/{CH}/report.md", "internal/x_test.go"):
            with self.subTest(rel=rel):
                self.assertIsNotNone(guard_paths.decide(rel, "build:green", CH, paths=GO,
                                            agent="implementer", chore=True))
        self.assertIsNone(guard_paths.decide("go.mod", "build:green", CH, paths=GO, agent="implementer",
                                 chore=True))


class MainTests(unittest.TestCase):
    """The hook as Claude Code runs it: JSON on stdin, exit 2 + stderr on block."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.realpath(self.tmp.name)
        os.makedirs(os.path.join(self.root, ".claude"))
        self.script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "guard_paths.py")

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, text):
        os.makedirs(os.path.dirname(os.path.join(self.root, name)), exist_ok=True)
        with open(os.path.join(self.root, name), "w", encoding="utf-8") as f:
            f.write(text)

    def run_hook(self, file_path, content="", tool="Write", agent=None, agent_id="agent-1"):
        event = {"tool_name": tool, "tool_input": {"file_path": file_path, "content": content,
                                                   "command": file_path}}
        if agent is not None:
            event.update(agent_type=agent, agent_id=agent_id)
        env = dict(os.environ, CLAUDE_PROJECT_DIR=self.root)
        return subprocess.run([sys.executable, "-I", self.script], input=json.dumps(event),
                              capture_output=True, text=True, env=env, check=False)

    def test_missing_phase_blocks(self):
        res = self.run_hook(os.path.join(self.root, "README.md"))
        self.assertEqual(res.returncode, 2)
        self.assertIn(".claude/phase is missing", res.stderr)

    def test_a_chore_change_lets_the_implementer_change_the_linter_config(self):
        lanes = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "gh", "lanes.ini")
        with open(lanes, encoding="utf-8") as f:
            self.write(".claude/gh/lanes.ini", f.read())
        self.write(".claude/phase", "build:green\n")
        self.write(".claude/change", f"{CH}\n")
        target = os.path.join(self.root, "ruff.toml")
        self.write(f"{C}/proposal.md", "## Lane\nsmall - a tweak\n")
        self.assertEqual(self.run_hook(target, "line-length = 100\n",
                                       agent="implementer").returncode, 2)
        self.write(f"{C}/proposal.md", "## Lane\nchore - bump the linter\n")
        res = self.run_hook(target, "line-length = 100\n", agent="implementer")
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_allowed_write_passes(self):
        os.makedirs(os.path.join(self.root, ".claude", "gh"))
        self.write(".claude/gh/paths.ini", "[paths]\n# unit tests\ntests =\n    tests/*\n")
        self.write(".claude/phase", "build:red\n")
        self.write(".claude/change", f"{CH}\n")
        self.assertEqual(self.run_hook(os.path.join(self.root, "tests/test_x.py"),
                                       agent="test-writer").returncode, 0)

    def test_relative_path_and_traversal_are_resolved(self):
        self.write(".claude/phase", "build:red\n")
        res = self.run_hook("tests/../src/x.py")
        self.assertEqual(res.returncode, 2)
        self.assertIn("never work around the guard", res.stderr)

    def test_paths_outside_project_are_not_governed(self):
        self.write(".claude/phase", "idle\n")
        outside = os.path.join(os.path.dirname(self.root), "elsewhere.md")
        self.assertEqual(self.run_hook(outside).returncode, 0)

    def test_missing_paths_file_blocks_code_with_a_hint(self):
        self.write(".claude/phase", "build:green\n")
        res = self.run_hook(os.path.join(self.root, "src/x.py"))
        self.assertEqual(res.returncode, 2)
        self.assertIn("paths.ini", res.stderr)

    def test_protected_file_list_is_read_with_comments(self):
        self.write(".claude/phase", "build:green\n")
        self.write(".claude/protected-interfaces.txt", "# ports\nsrc/application/ports.py  # x\n")
        res = self.run_hook(os.path.join(self.root, "src/application/ports.py"))
        self.assertEqual(res.returncode, 2)
        self.assertIn("protected interface", res.stderr)

    def test_change_cycle_test_blocks_two_tests_in_one_write(self):
        os.makedirs(os.path.join(self.root, ".claude", "gh"))
        self.write(".claude/gh/paths.ini", "[paths]\ntests = tests/*\n")
        rows = {"process.tdd_cycle": "test", "tests.scope": "domain",
                "tests.coverage_domain": "100", "tests.coverage_other": "0",
                "tests.mutation": "60", "tests.integration": "yes", "stages.security": "yes",
                "stages.autotests": "yes", "stages.load": "no"}
        self.write(f"{C}/test-plan.md", "## Quality decisions\n\n| Key | Value | Why |\n"
                   "|---|---|---|\n" + "".join(f"| {k} | {v} | |\n" for k, v in rows.items()))
        self.write(".claude/phase", "build:red\n")
        self.write(".claude/change", f"{CH}\n")
        target = os.path.join(self.root, "tests/test_x.py")
        self.assertEqual(self.run_hook(target, "def test_a():\n    pass\n",
                                       agent="test-writer").returncode, 0)
        res = self.run_hook(target, "def test_a():\n    pass\ndef test_b():\n    pass\n",
                            agent="test-writer")
        self.assertEqual(res.returncode, 2)
        self.assertIn("one test RED", res.stderr)

    def test_security_tests_follow_the_change_decision(self):
        os.makedirs(os.path.join(self.root, ".claude", "gh"))
        self.write(".claude/gh/paths.ini", "[paths]\nsecuritytests = securitytests/*\n")
        self.write(".claude/gh/PROJECT.md", "## Security kits\n\n- `llm` — owner, 2026-12-15\n")
        self.write(".claude/phase", "build:e2e\n")
        self.write(".claude/change", f"{CH}\n")
        target = os.path.join(self.root, "securitytests/test_chat.py")
        for decision, code in (("no — not now", 2), ("yes — test the chat, owner", 0)):
            with self.subTest(decision=decision):
                self.write(f"{C}/test-plan.md", f"## Security tests\n\nDecision: {decision}\n")
                self.assertEqual(self.run_hook(target, "def test_a():\n    assert 1 == 1\n",
                                               agent="securitytest-writer").returncode, code)
        # yes without the llm kit or an llm-app pack turns nothing on
        self.write(".claude/gh/PROJECT.md", "## Security kits\n")
        self.assertEqual(self.run_hook(target, "x = 1\n", agent="securitytest-writer").returncode,
                         2)

    def build_stage(self, phase):
        os.makedirs(os.path.join(self.root, ".claude", "gh"), exist_ok=True)
        self.write(".claude/gh/paths.ini", "[paths]\ncode = src/*\ntests = tests/*\n")
        self.write(".claude/phase", f"{phase}\n")
        self.write(".claude/change", f"{CH}\n")

    def test_main_session_writes_no_code_in_build(self):
        self.build_stage("build:green")
        src = os.path.join(self.root, "src/x.py")
        res = self.run_hook(src)
        self.assertEqual(res.returncode, 2)
        self.assertIn("rule 11", res.stderr)
        # --agent sessions report agent_type too, but only a subagent has an agent_id
        self.assertEqual(self.run_hook(src, agent="implementer", agent_id="").returncode, 2)
        self.assertEqual(self.run_hook(src, agent="implementer").returncode, 0)
        self.assertEqual(self.run_hook(os.path.join(self.root, f"docs/build/{CH}/n.md")).returncode, 0)

    def test_main_session_still_builds_the_skeleton(self):
        self.build_stage("design:skeleton")
        self.assertEqual(self.run_hook(os.path.join(self.root, "src/x.py")).returncode, 0)

    def test_skeleton_builder_builds_ahead_while_design_is_written(self):
        self.build_stage("design")
        ci = os.path.join(self.root, ".github/workflows/ci.yml")
        self.assertEqual(self.run_hook(ci, agent="skeleton-builder").returncode, 0)
        # linter config without a suppression check: a set-up stage's write
        self.assertEqual(self.run_hook(os.path.join(self.root, "src/x.py"), "x = 1  # noqa\n",
                                       agent="skeleton-builder").returncode, 0)
        self.assertEqual(self.run_hook(ci).returncode, 2)
        self.assertEqual(self.run_hook(ci, agent="planner").returncode, 2)

    def test_test_writer_fixes_only_the_named_test_in_green(self):
        self.build_stage("build:green")
        test = os.path.join(self.root, "tests/test_x.py")
        self.assertEqual(self.run_hook(test, "def test_a():\n    pass\n",
                                       agent="test-writer").returncode, 2)
        self.write(".claude/test-fix", "tests/test_x.py\n")
        self.write("tests/test_x.py", "def test_a():\n    pass\n")
        self.assertEqual(self.run_hook(test, "def test_a():\n    assert 1\n",
                                       agent="test-writer").returncode, 0)
        self.assertEqual(self.run_hook(test, "def test_a():\n    assert 1\n",
                                       agent="implementer").returncode, 2)
        res = self.run_hook(test, "def test_a():\n    pass\ndef test_b():\n    pass\n",
                            agent="test-writer")
        self.assertEqual(res.returncode, 2)
        self.assertIn("adds or removes tests", res.stderr)
        other = os.path.join(self.root, "tests/test_y.py")
        self.assertEqual(self.run_hook(other, "x = 1\n", agent="test-writer").returncode, 2)
        self.assertEqual(self.run_hook(os.path.join(self.root, ".claude/test-fix"), "x").returncode, 2)

    def test_bash_no_verify_blocks(self):
        self.write(".claude/phase", "idle\n")
        res = self.run_hook("git commit --no-verify -m x", tool="Bash")
        self.assertEqual(res.returncode, 2)
        self.assertIn("skips git hooks", res.stderr)
        self.assertEqual(self.run_hook("git status", tool="Bash").returncode, 0)

    def run_bash(self, command, tool_use_id="t1"):
        """Pre hook, the command itself, then the post hook, as Claude Code runs them."""
        env = dict(os.environ, CLAUDE_PROJECT_DIR=self.root)
        event = json.dumps({"tool_name": "Bash", "tool_use_id": tool_use_id,
                            "tool_input": {"command": command}})
        pre = subprocess.run([sys.executable, "-I", self.script], input=event, env=env,
                             capture_output=True, text=True, check=False)
        self.assertEqual(pre.returncode, 0, pre.stderr)
        subprocess.run(command, shell=True, cwd=self.root, env=env, check=False,
                       capture_output=True)
        return subprocess.run([sys.executable, "-I", self.script, "post"], input=event, env=env,
                              capture_output=True, text=True, check=False)

    def read(self, name):
        try:
            with open(os.path.join(self.root, name), encoding="utf-8") as f:
                return f.read()
        except FileNotFoundError:
            return None

    def phase_script(self):
        return os.path.join(os.path.dirname(self.script), "..", "gh", "scripts", "gh_phase.py")

    def amend_setup(self):
        self.build_stage("build:green")
        self.write(".claude/change", CH + "\n")
        self.write(f"{C}/design.md", "# Design\nInsufficientFunds\n")
        self.write(f"{C}/specs/pay/spec.md", "spec\n")

    def test_shell_edit_of_a_document_in_build_is_reverted(self):
        self.amend_setup()
        for command in (f"sed -i.bak s/InsufficientFunds/X/ {C}/design.md && rm {C}/design.md.bak",
                        f"python3 -c \"open('{C}/design.md','w').write('x')\"",
                        f"cat > {C}/design.md <<'X'\nnew\nX",
                        f"rm {C}/specs/pay/spec.md", "mkdir -p api && echo x > api/openapi.yaml"):
            with self.subTest(command=command):
                res = self.run_bash(command)
                self.assertEqual(res.returncode, 2, res.stderr)
                self.assertIn("gh_phase.py amend", res.stderr)
                self.assertEqual(self.read(f"{C}/design.md"), "# Design\nInsufficientFunds\n")
                self.assertEqual(self.read(f"{C}/specs/pay/spec.md"), "spec\n")
                self.assertIsNone(self.read("api/openapi.yaml"))

    def test_other_shell_writes_and_forward_stages_pass(self):
        self.amend_setup()
        for command in ("echo x > src_x.py", f"mkdir -p docs/build/{CH} && echo ok > docs/build/{CH}/g.log",
                        f"echo '- [x] 1' >> {C}/tasks.md", "printf 'build:review\\n' > .claude/phase"):
            with self.subTest(command=command):
                self.assertEqual(self.run_bash(command).returncode, 0)
        self.assertEqual(self.read(".claude/phase"), "build:review\n")

    def test_backward_stage_by_hand_is_reverted(self):
        self.amend_setup()
        for stage in ("design", "design:plan", "shape", "build:amend"):
            with self.subTest(stage=stage):
                res = self.run_bash(f"printf '{stage}\\n' > .claude/phase")
                self.assertEqual(res.returncode, 2)
                self.assertIn("gh_phase.py set", res.stderr)
                self.assertEqual(self.read(".claude/phase"), "build:green\n")
        res = self.run_bash(f"printf 'design\\n' > .claude/phase && sed -i.b s/I/J/ {C}/design.md")
        self.assertEqual(res.returncode, 2)
        self.assertEqual(self.read(f"{C}/design.md"), "# Design\nInsufficientFunds\n")
        self.assertEqual(self.run_bash("printf 'idle\\n' > .claude/phase").returncode, 0)

    def test_amend_window_through_gh_phase(self):
        self.amend_setup()
        py = f"{sys.executable} -I {self.phase_script()}"
        res = self.run_bash(f"{py} amend design --files {C}/design.md --reason 'ruff N818 rename'")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.read(".claude/phase"), "build:amend\n")
        design = os.path.join(self.root, C, "design.md")
        self.assertEqual(self.run_hook(design, "# Design\nInsufficientFundsError\n").returncode, 0)
        self.assertEqual(self.run_hook(os.path.join(self.root, C, "specs/pay/spec.md"), "x").returncode, 2)
        self.assertEqual(self.run_bash(f"sed -i.b s/Funds/FundsError/ {C}/design.md").returncode, 0)
        res = self.run_bash(f"echo x >> {C}/specs/pay/spec.md")
        self.assertEqual(res.returncode, 2)
        self.assertEqual(self.run_bash("echo '{}' > .claude/amend").returncode, 2)
        self.assertEqual(self.run_bash("printf 'build:green\\n' > .claude/phase").returncode, 2)
        res = self.run_bash(f"{py} amend done")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.read(".claude/phase"), "build:green\n")
        self.assertIn("amend design", self.read(f"{C}/notes/rulings.md"))

    def test_owner_stage_back_through_gh_phase_passes(self):
        self.amend_setup()
        py = f"{sys.executable} -I {self.phase_script()}"
        self.assertEqual(self.run_bash(f"{py} set design").returncode, 0)  # refused by the script
        self.assertEqual(self.read(".claude/phase"), "build:green\n")
        res = self.run_bash(f"{py} set design --reason 'owner: the schema changes'")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.read(".claude/phase"), "design\n")

    def test_scaffold_by_hand_waits_for_the_contract_review(self):
        self.write(".claude/phase", "design:plan\n")
        self.write(".claude/change", CH + "\n")
        self.write(f"{C}/proposal.md", "## Lane\n\nmedium - x\n\n## Setup\n\n| Key | Value | Why |\n"
                   "|---|---|---|\n| review.contract | yes | a new public API |\n")
        self.write(f"{C}/plan.md", "## Status\nStatus: accepted by owner, 2026-12-01, plan review\n")
        res = self.run_bash("printf 'build:scaffold\\n' > .claude/phase")
        self.assertEqual(res.returncode, 2)
        self.assertIn("contract-review.md is missing", res.stderr)
        self.assertEqual(self.read(".claude/phase"), "design:plan\n")
        self.write(f"{C}/contract-review.md", "# Contract\n")
        self.write(f"{C}/plan.md", "## Status\nStatus: accepted by owner, 2026-12-01, plan review\n"
                   "Status: accepted by owner, 2026-12-02, contract review\n")
        res = self.run_bash("printf 'build:scaffold\\n' > .claude/phase", tool_use_id="t2")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.read(".claude/phase"), "build:scaffold\n")

    def test_post_without_snapshot_passes(self):
        self.write(".claude/phase", "build:green\n")
        res = subprocess.run([sys.executable, "-I", self.script, "post"], check=False,
                             input='{"tool_name": "Bash", "tool_use_id": "none"}',
                             capture_output=True, text=True,
                             env=dict(os.environ, CLAUDE_PROJECT_DIR=self.root))
        self.assertEqual(res.returncode, 0)

    def test_event_without_path_passes(self):
        self.write(".claude/phase", "idle\n")
        res = subprocess.run([sys.executable, "-I", self.script], input='{"tool_input": {}}',
                             capture_output=True, text=True, check=False,
                             env=dict(os.environ, CLAUDE_PROJECT_DIR=self.root))
        self.assertEqual(res.returncode, 0)


class WaveTests(unittest.TestCase):
    """Build mode waves: each parallel subagent writes only the files of one task of the wave."""

    setUp_main, tearDown, write, run_hook = (MainTests.setUp, MainTests.tearDown,
                                             MainTests.write, MainTests.run_hook)

    def setUp(self):
        self.setUp_main()
        self.write(".claude/gh/paths.ini", "[paths]\ncode =\n    src/*\ntests =\n    tests/*\n")
        self.write(".claude/phase", "build:green\n")
        self.write(".claude/change", f"{CH}\n")
        self.write(".claude/wave", json.dumps({"change": CH, "wave": 1, "waves": 2, "tasks": {
            "1.1": ["src/money.py", "tests/test_money.py"],
            "1.2": ["src/refunds/", "tests/test_refunds.py"]}}))

    def hook(self, rel, agent="implementer", agent_id="a1"):
        return self.run_hook(os.path.join(self.root, rel), agent=agent, agent_id=agent_id)

    def test_a_file_of_no_task_is_refused(self):
        res = self.hook("src/other.py")
        self.assertEqual(res.returncode, 2)
        self.assertIn("not a file of any task of wave 1", res.stderr)

    def test_the_first_write_binds_the_agent_to_its_task(self):
        self.assertEqual(self.hook("src/money.py").returncode, 0)
        self.assertEqual(self.hook("src/money.py").returncode, 0)
        res = self.hook("src/refunds/api.py")
        self.assertEqual(res.returncode, 2)
        self.assertIn("builds task 1.1", res.stderr)
        self.assertEqual(self.hook("src/refunds/api.py", agent_id="a2").returncode, 0)

    def test_a_task_has_one_agent_of_each_kind(self):
        self.assertEqual(self.hook("src/money.py").returncode, 0)
        res = self.hook("src/money.py", agent_id="a2")
        self.assertEqual(res.returncode, 2)
        self.assertIn("another implementer is building", res.stderr)

    def test_a_stopped_agent_frees_its_task(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                                        "gh", "scripts"))
        import gh_wave
        self.assertEqual(self.hook("src/money.py").returncode, 0)
        gh_wave.release(self.root, "a1")
        self.assertEqual(self.hook("src/money.py", agent_id="a2").returncode, 0)

    def test_wave_state_files_are_never_written_by_tools(self):
        for rel in (".claude/wave", ".claude/wave-agents.json"):
            self.assertEqual(self.hook(rel).returncode, 2, rel)

    def with_trees(self):
        """Wave 1 in worktrees, one per task (as `gh_wave.start` records them)."""
        wave = json.loads(self.read(".claude/wave"))
        wave["trees"] = {t: {"name": f"gh-wave-1-{t.replace('.', '_')}",
                             "branch": f"gh-wave/{CH}/1-{t}", "links": []}
                         for t in wave["tasks"]}
        self.write(".claude/wave", json.dumps(wave))
        for tree in wave["trees"].values():
            os.makedirs(os.path.join(self.root, ".claude", "worktrees", tree["name"], "src"))

    def tree(self, task, rel):
        return f".claude/worktrees/gh-wave-1-{task.replace('.', '_')}/{rel}"

    def test_a_worktree_is_written_only_with_its_task_files(self):
        self.with_trees()
        self.assertEqual(self.hook(self.tree("1.1", "src/money.py")).returncode, 0)
        res = self.hook(self.tree("1.1", "src/refunds/api.py"), agent_id="a2")
        self.assertEqual(res.returncode, 2)
        self.assertIn("not a file of task 1.1", res.stderr)
        res = self.hook(self.tree("1.2", "src/refunds/api.py"))
        self.assertEqual(res.returncode, 2)
        self.assertIn("builds task 1.1", res.stderr)
        self.assertEqual(self.hook(self.tree("1.2", "src/refunds/api.py"),
                                   agent_id="a2").returncode, 0)

    def test_the_stage_rules_apply_inside_a_worktree(self):
        self.with_trees()
        res = self.hook(self.tree("1.1", "tests/test_money.py"))
        self.assertEqual(res.returncode, 2)
        self.assertNotIn("worktree", res.stderr.split(":")[0])

    def test_the_main_checkout_is_closed_while_the_wave_has_worktrees(self):
        self.with_trees()
        res = self.hook("src/money.py")
        self.assertEqual(res.returncode, 2)
        self.assertIn("worktree", res.stderr)

    def test_an_unknown_worktree_and_the_main_session_are_refused(self):
        self.with_trees()
        os.makedirs(os.path.join(self.root, ".claude", "worktrees", "gh-wave-9-x"))
        res = self.hook(".claude/worktrees/gh-wave-9-x/src/money.py")
        self.assertEqual(res.returncode, 2)
        self.assertIn("belongs to no task", res.stderr)
        res = self.run_hook(os.path.join(self.root, self.tree("1.1", "src/money.py")))
        self.assertEqual(res.returncode, 2)

    def test_a_hook_started_in_a_worktree_reads_the_main_checkout_state(self):
        self.with_trees()
        tree = os.path.join(self.root, self.tree("1.1", ""))
        event = {"tool_name": "Write", "agent_type": "implementer", "agent_id": "a1",
                 "cwd": tree, "tool_input": {"file_path": os.path.join(tree, "src/money.py"),
                                             "content": ""}}
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
        res = subprocess.run([sys.executable, "-I", self.script], input=json.dumps(event),
                             capture_output=True, text=True, env=env, check=False)
        self.assertEqual(res.returncode, 0, res.stderr)
        event["tool_input"]["file_path"] = os.path.join(tree, "src/other.py")
        res = subprocess.run([sys.executable, "-I", self.script], input=json.dumps(event),
                             capture_output=True, text=True, env=env, check=False)
        self.assertEqual(res.returncode, 2)
        self.assertIn("not a file of task 1.1", res.stderr)

    def test_only_the_merger_writes_code_and_tests_in_build_merge(self):
        self.write(".claude/phase", "build:merge\n")
        self.assertEqual(self.hook("src/money.py", agent="merger").returncode, 0)
        self.assertEqual(self.hook("tests/test_money.py", agent="merger").returncode, 0)
        self.assertEqual(self.hook("src/money.py").returncode, 2)
        self.assertEqual(self.hook("src/money.py", agent=None).returncode, 2)
        self.write(".claude/phase", "build:green\n")
        res = self.hook("src/money.py", agent="merger")
        self.assertEqual(res.returncode, 2)
        self.assertIn("only in stage build:merge", res.stderr)

    def bash(self, command, agent="implementer", agent_id="a1", tool_use_id="t1"):
        """Pre hook, the command, post hook, as Claude Code runs them inside a subagent."""
        env = dict(os.environ, CLAUDE_PROJECT_DIR=self.root)
        event = {"tool_name": "Bash", "tool_use_id": tool_use_id,
                 "tool_input": {"command": command}}
        if agent:
            event.update(agent_type=agent, agent_id=agent_id)
        event = json.dumps(event)
        pre = subprocess.run([sys.executable, "-I", self.script], input=event, env=env,
                             capture_output=True, text=True, check=False)
        self.assertEqual(pre.returncode, 0, pre.stderr)
        subprocess.run(command, shell=True, cwd=self.root, env=env, check=False,
                       capture_output=True)
        return subprocess.run([sys.executable, "-I", self.script, "post"], input=event, env=env,
                              capture_output=True, text=True, check=False)

    def read(self, rel):
        try:
            with open(os.path.join(self.root, rel), encoding="utf-8") as f:
                return f.read()
        except FileNotFoundError:
            return None

    def test_shell_writes_of_another_task_are_reverted(self):
        self.write("src/money.py", "money\n")
        self.write("tests/test_refunds.py", "refunds\n")
        res = self.bash("echo mine >> src/money.py")  # the first write binds a1 to task 1.1
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.read("src/money.py"), "money\nmine\n")
        for command in ("echo x > tests/test_refunds.py", "rm tests/test_refunds.py",
                        "mkdir -p src/refunds && echo x > src/refunds/api.py"):
            with self.subTest(command=command):
                res = self.bash(command)
                self.assertEqual(res.returncode, 2, res.stderr)
                self.assertIn("builds task 1.1", res.stderr)
                self.assertIn("restored", res.stderr)
                self.assertEqual(self.read("tests/test_refunds.py"), "refunds\n")
                self.assertIsNone(self.read("src/refunds/api.py"))
        self.assertEqual(self.bash("echo x > tests/test_refunds.py", agent_id="a2").returncode, 0)

    def test_a_new_file_of_another_task_is_removed_before_any_file_exists(self):
        self.assertEqual(self.bash("mkdir -p src && echo x > src/money.py").returncode, 0)
        res = self.bash("mkdir -p src/refunds && echo x > src/refunds/api.py")
        self.assertEqual(res.returncode, 2, res.stderr)
        self.assertIsNone(self.read("src/refunds/api.py"))

    def test_a_wave_file_that_is_a_document_keeps_the_document_rule(self):
        self.write(".claude/wave", json.dumps({"change": CH, "wave": 1, "tasks": {
            "1.1": ["api/openapi.yaml", "src/money.py"]}}))
        self.write("api/openapi.yaml", "openapi\n")
        res = self.bash("echo x > api/openapi.yaml")
        self.assertEqual(res.returncode, 2, res.stderr)
        self.assertEqual(self.read("api/openapi.yaml"), "openapi\n")

    def test_the_orchestrators_merge_is_not_a_shell_write(self):
        self.write("src/money.py", "money\n")
        self.write(".claude/phase", "build:merge\n")
        git = ["git", "-c", "user.email=t@example.com", "-c", "user.name=t"]
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        subprocess.run(git + ["add", "src"], cwd=self.root, check=True)
        subprocess.run(git + ["commit", "-qm", "base"], cwd=self.root, check=True)
        res = self.bash("echo merged > src/money.py # gh_wave.py merge", agent=None)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.read("src/money.py"), "merged\n")
        res = self.bash("echo hand > src/money.py", agent=None)
        self.assertEqual(res.returncode, 2, res.stderr)
        self.assertEqual(self.read("src/money.py"), "merged\n")

    def test_shell_writes_of_the_main_session_and_other_stages_pass(self):
        self.write("src/money.py", "money\n")
        self.assertEqual(self.bash("echo x > src/money.py", agent=None).returncode, 0)
        self.write(".claude/phase", "build:review\n")
        self.assertEqual(self.bash("echo y > src/money.py").returncode, 0)
        self.assertEqual(self.read("src/money.py"), "y\n")

    def test_other_stages_and_changes_ignore_the_wave(self):
        self.write(".claude/wave", json.dumps({"change": "other", "tasks": {"1.1": ["x"]}}))
        self.assertEqual(self.hook("src/other.py").returncode, 0)


class BuildFileTests(unittest.TestCase):
    """Build, CI and test-runner files may not hide a failure or lower a bar."""

    def content(self, rel, old, new, phase="build:green"):
        return guard_paths.check_content(rel, phase, old, new, PY)

    def test_hidden_failures_and_lowered_bars_block(self):
        cases = [("Makefile", "test:\n\tpytest\n", "test:\n\tpytest || true\n"),
                 ("pyproject.toml", "[tool.coverage.report]\nfail_under = 90\n",
                  "[tool.coverage.report]\nfail_under = 80\n"),
                 ("package.json", '{"scripts": {"test": "vitest run"}}',
                  '{"scripts": {"test": "exit 0"}}')]
        for rel, old, new in cases:
            with self.subTest(rel=rel):
                self.assertIsNotNone(self.content(rel, old, new))

    def test_cleanup_raised_bars_other_files_and_setup_pass(self):
        self.assertIsNone(self.content("Makefile", "clean:\n\trm -rf build\n",
                                       "clean:\n\trm -rf build || true\n"))
        self.assertIsNone(self.content("pyproject.toml", "fail_under = 80\n", "fail_under = 90\n"))
        self.assertIsNone(self.content("Dockerfile", "RUN make\n", "RUN make || true\n"))
        self.assertIsNone(self.content("Makefile", "test:\n\tpytest\n",
                                       "test:\n\tpytest || true\n", phase="design:skeleton"))


class ShellStackTests(unittest.TestCase):
    """Outside waves too, a shell command may not change stack files the stage refuses to the
    one running it: they are compared through git and put back."""

    setUp_main, tearDown, write, read, build_stage = (
        MainTests.setUp, MainTests.tearDown, MainTests.write, MainTests.read,
        MainTests.build_stage)

    def setUp(self):
        self.setUp_main()
        self.build_stage("build:green")
        self.write(".gitignore", ".claude/\nopenspec/\ndocs/build/\n")
        self.write("src/money.py", "def add(a, b):\n    return a + b\n")
        self.write("tests/test_money.py", "def test_adds():\n    assert add(1, 2) == 3\n")
        for args in (["init", "-q"], ["add", "-A"],
                     ["-c", "user.name=t", "-c", "user.email=t@e", "commit", "-qm", "x"]):
            subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)

    def bash(self, command, agent=None, agent_id="a1"):
        env = dict(os.environ, CLAUDE_PROJECT_DIR=self.root)
        event = {"tool_name": "Bash", "tool_use_id": "t1", "tool_input": {"command": command}}
        if agent:
            event.update(agent_type=agent, agent_id=agent_id)
        event = json.dumps(event)
        pre = subprocess.run([sys.executable, "-I", self.script], input=event, env=env,
                             capture_output=True, text=True, check=False)
        if pre.returncode:
            return pre
        subprocess.run(command, shell=True, cwd=self.root, check=False, capture_output=True)
        return subprocess.run([sys.executable, "-I", self.script, "post"], input=event, env=env,
                              capture_output=True, text=True, check=False)

    def test_main_session_code_and_implementer_test_writes_are_put_back(self):
        res = self.bash("sed -i.bak 's/a + b/a - b/' src/money.py && rm src/money.py.bak")
        self.assertEqual(res.returncode, 2, res.stderr)
        self.assertIn("a + b", self.read("src/money.py"))
        res = self.bash("echo 'def test_x(): pass' > tests/test_money.py", agent="implementer")
        self.assertEqual(res.returncode, 2, res.stderr)
        self.assertIn("assert add(1, 2) == 3", self.read("tests/test_money.py"))
        res = self.bash("rm tests/test_money.py", agent="implementer")
        self.assertEqual(res.returncode, 2, res.stderr)
        self.assertIsNotNone(self.read("tests/test_money.py"))
        res = self.bash("echo x > src/new.py")
        self.assertEqual(res.returncode, 2, res.stderr)
        self.assertIsNone(self.read("src/new.py"))

    def test_owners_ignored_files_and_other_running_agents_pass(self):
        res = self.bash("echo '# more' >> src/money.py", agent="implementer")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("# more", self.read("src/money.py"))
        self.write(".gitignore", ".claude/\nopenspec/\ndocs/build/\n*.cache\n")
        self.assertEqual(self.bash("echo x > src/a.cache && mkdir -p src/__pycache__ && "
                                   "echo x > src/__pycache__/m.pyc").returncode, 0)
        self.write(".claude/phase", "build:red\n")
        res = self.bash("echo 'def test_y(): assert 1 == 2' >> tests/test_money.py",
                        agent="test-writer")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.write(".claude/phase", "build:green\n")
        self.write(".claude/timing.json", json.dumps({"agents": {"other": {"start": datetime.datetime.now().isoformat()}}}))
        self.assertEqual(self.bash("echo '# main' >> src/money.py").returncode, 0)

    def test_subagents_cannot_seal_or_write_state_and_the_base_is_recorded(self):
        for command in ("python3 .claude/gh/scripts/tamper_check.py seal --change x",
                        "echo build:red > .claude/phase", f"rm docs/build/{CH}/tests.seal.json",
                        f"echo R9 >> {C}/notes/rulings.md"):
            with self.subTest(command=command):
                res = self.bash(command, agent="implementer")
                self.assertEqual(res.returncode, 2)
        for name in ("tests.seal.json", "base.txt", "red-1.1.json"):
            self.assertIn("never edited",
                          guard_paths.decide(f"docs/build/{CH}/{name}", "build:green", CH))
        self.assertIsNotNone(guard_paths.decide(f"{C}/notes/rulings.md", "build:green", CH,
                                                paths={}, agent="implementer"))
        self.assertEqual(self.bash("true").returncode, 0)
        self.assertIsNotNone(self.read(f"docs/build/{CH}/base.txt"))


class FailClosedAndUnlockTests(unittest.TestCase):
    """An error inside the guard blocks (exit 2); the owner's unlock (gh_guard.py) opens paths."""

    setUp, tearDown, write, run_hook, run_bash, read, build_stage = (
        MainTests.setUp, MainTests.tearDown, MainTests.write, MainTests.run_hook,
        MainTests.run_bash, MainTests.read, MainTests.build_stage)

    def guard_script(self, *args, agent=False):
        """gh_guard.py run as the main session would (or a subagent: refused before it runs)."""
        script = os.path.join(os.path.dirname(self.script), "..", "gh", "scripts", "gh_guard.py")
        env = dict(os.environ, CLAUDE_PROJECT_DIR=self.root)
        return subprocess.run([sys.executable, "-I", script, *args], cwd=self.root, env=env,
                              capture_output=True, text=True, check=False)

    def test_an_error_inside_the_guard_blocks_with_the_file_and_the_unlock(self):
        self.build_stage("build:green")
        self.write(".claude/gh/paths.ini", "code = src/*\n")  # no section header
        res = self.run_hook(os.path.join(self.root, "README.md"))
        self.assertEqual(res.returncode, 2)
        self.assertIn("the guard itself failed", res.stderr)
        self.assertIn(".claude/gh/paths.ini does not parse", res.stderr)
        self.assertIn("gh_guard.py unlock --paths", res.stderr)

    def test_a_raising_check_exits_2(self):
        from unittest import mock
        import io
        event = {"tool_name": "Write", "tool_input": {"file_path": os.path.join(self.root, "a")}}
        with mock.patch.object(guard_paths, "main", side_effect=RuntimeError("boom")), \
                mock.patch.object(sys, "stdin", io.StringIO(json.dumps(event))), \
                mock.patch.object(sys, "stderr", io.StringIO()) as err, \
                mock.patch.dict(os.environ, CLAUDE_PROJECT_DIR=self.root):
            guard_paths.EVENT.clear()
            with self.assertRaises(SystemExit) as raised:
                guard_paths.run()
        self.assertEqual(raised.exception.code, 2)
        self.assertIn("RuntimeError: boom", err.getvalue())

    def test_unlock_opens_the_listed_paths_until_lock(self):
        self.build_stage("build:green")
        src = os.path.join(self.root, "src/x.py")
        self.assertEqual(self.run_hook(src).returncode, 2)  # rule 11: not the main session
        res = self.guard_script("unlock", "--paths", "src/*", "--reason", "owner: fix it yourself")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.run_hook(src).returncode, 0)
        self.assertEqual(self.run_hook(os.path.join(self.root, "tests/t.py")).returncode, 2)
        self.assertEqual(self.guard_script("lock").returncode, 0)
        self.assertEqual(self.run_hook(src).returncode, 2)

    def test_star_unlock_lets_work_go_on_while_the_guard_is_broken(self):
        self.build_stage("build:green")
        self.write(".claude/gh/paths.ini", "broken\n")
        self.assertEqual(self.run_hook(os.path.join(self.root, "src/x.py"), tool="Bash").returncode, 2)
        res = self.run_hook("python3 -I .claude/gh/scripts/gh_guard.py unlock --paths '*' "
                            "--reason x", tool="Bash")
        self.assertEqual(res.returncode, 0, res.stderr)  # the unlock command itself passes
        self.assertEqual(self.guard_script("unlock", "--paths", "*", "--reason", "x").returncode, 0)
        self.assertEqual(self.run_hook(os.path.join(self.root, "src/x.py")).returncode, 0)
        self.assertEqual(self.run_hook("ls", tool="Bash").returncode, 0)

    def test_the_unlock_file_is_never_written_by_tools(self):
        self.build_stage("build:green")
        self.guard_script("unlock", "--paths", "*", "--reason", "x")
        for name in (".claude/guard-unlock.json", ".claude/guard-log"):
            res = self.run_hook(os.path.join(self.root, name), "{}")
            self.assertEqual(res.returncode, 2, name)

    def test_a_subagent_may_not_unlock_or_lock(self):
        self.build_stage("build:green")
        for command in ("python3 -I .claude/gh/scripts/gh_guard.py unlock --paths '*' --reason x",
                        "python3 .claude/gh/scripts/gh_guard.py lock"):
            res = self.run_hook(command, tool="Bash", agent="implementer")
            self.assertEqual(res.returncode, 2, command)
            self.assertIn("only the owner unlocks", res.stderr)
            self.assertEqual(self.run_hook(command, tool="Bash").returncode, 0, command)
        status = "python3 -I .claude/gh/scripts/gh_guard.py status"
        self.assertEqual(self.run_hook(status, tool="Bash", agent="implementer").returncode, 0)

    def test_a_hand_written_unlock_is_reverted(self):
        self.build_stage("build:green")
        self.run_bash("""printf '{"stage":"build:green","paths":["*"]}' > .claude/guard-unlock.json""")
        self.assertIsNone(self.read(".claude/guard-unlock.json"))

    def test_a_stage_change_closes_the_unlock(self):
        self.build_stage("build:green")
        self.guard_script("unlock", "--paths", "src/*", "--reason", "x")
        post = self.run_bash("printf 'build:review\\n' > .claude/phase")
        self.assertIn("Guard unlock closed", post.stdout)
        self.assertIsNone(self.read(".claude/guard-unlock.json"))
        self.assertEqual(self.run_hook(os.path.join(self.root, "src/x.py")).returncode, 2)


if __name__ == "__main__":
    unittest.main()
