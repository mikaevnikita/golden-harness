"""Tests for tamper_check.py: the diff rules, the seal, the RED check, rulings, the base.
Run: python3 -I -m unittest discover -s scripts"""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tamper_check as tc  # noqa: E402

CH = "pay"
PATHS = ("[paths]\ncode =\n    src/*\nbuild =\n    Makefile\n    pyproject.toml\n    package.json\n"
         "    .github/workflows/*\ntests =\n    tests/*\nconfig =\n    ruff.toml\n")
TEST = ("def test_adds():\n    assert add(1, 2) == 3\n\n\n"
        "def test_rejects_negative():\n    assert add(-1, 2) == 1\n    assert calls == 1\n")
MAKEFILE = "test:\n\tpytest\n\nclean:\n\trm -rf build\n"
PYPROJECT = "[tool.coverage.report]\nfail_under = 90\n\n[tool.mypy]\nstrict = true\n"


@unittest.skipIf(shutil.which("git") is None, "no git")
class TamperTests(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp())
        self.git("init", "-q")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "user.name", "t")
        self.write(".claude/gh/paths.ini", PATHS)
        self.write(".claude/phase", "build:scaffold\n")
        self.write(".claude/change", CH + "\n")
        self.write(".gitignore", ".claude/\nopenspec/\ndocs/build/\n__pycache__/\n")
        self.write("src/calc.py", "def add(a, b):\n    raise NotImplementedError\n")
        self.write("tests/test_calc.py", TEST)
        self.write("Makefile", MAKEFILE)
        self.write("pyproject.toml", PYPROJECT)
        self.write("package.json", '{\n  "scripts": {\n    "test": "jest"\n  }\n}\n')
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "start")
        self.base = tc.record_base(self.root, CH)

    def tearDown(self):
        shutil.rmtree(self.root)

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.root, capture_output=True, text=True,
                              check=True).stdout

    def write(self, rel, text):
        full = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(text)

    def read(self, rel):
        with open(os.path.join(self.root, rel), encoding="utf-8") as f:
            return f.read()

    def rules(self, severity="high", seal=False):
        """The rules found; the seal's own rules only with `seal` (diff-rule tests run unsealed)."""
        found, _ = tc.findings(self.root, CH)
        return sorted({f["rule"] for f in found if f["severity"] == severity
                       and (seal or f["rule"] != "tests-not-sealed")})

    def run_check(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = tc.check(self.root, CH)
        return code, out.getvalue()

    def stage(self, name):
        self.write(".claude/phase", name + "\n")

    # ------------------------------------------------------------------- base

    def test_base_is_recorded_once_and_leaves_index_and_head_alone(self):
        head = self.git("rev-parse", "HEAD")
        self.write("src/new.py", "x = 1\n")
        self.assertEqual(tc.record_base(self.root, CH), self.base)
        self.assertEqual(self.read(f"docs/build/{CH}/base.txt").strip(), self.base)
        self.assertEqual(self.git("rev-parse", "HEAD"), head)
        self.assertEqual(self.git("diff", "--cached", "--name-only"), "")
        self.assertIn("?? src/new.py", self.git("status", "--porcelain"))
        self.assertEqual(self.git("rev-parse", f"refs/gh/base/{CH}").strip(), self.base)

    def test_uncommitted_work_before_build_is_part_of_the_base(self):
        shutil.rmtree(os.path.join(self.root, "docs"))
        self.write("tests/test_extra.py", "def test_x():\n    assert f() == 2\n")
        tc.record_base(self.root, CH)
        os.remove(os.path.join(self.root, "tests/test_extra.py"))
        self.assertIn("test-count-dropped", self.rules())

    def test_without_git_the_check_is_skipped(self):
        plain = os.path.realpath(tempfile.mkdtemp())
        try:
            found, notes = tc.findings(plain, CH)
            self.assertEqual(found, [])
            self.assertIn("not a git repository", notes[0])
            self.assertIsNone(tc.record_base(plain, CH))
        finally:
            shutil.rmtree(plain)

    def test_without_a_recorded_base_the_merge_base_is_used(self):
        os.remove(os.path.join(self.root, f"docs/build/{CH}/base.txt"))
        self.git("branch", "-M", "main")
        self.git("checkout", "-q", "-b", "feature/pay")
        self.write("tests/test_calc.py", TEST.replace("    assert calls == 1\n", ""))
        found, notes = tc.findings(self.root, CH)
        self.assertIn("merge-base with main", notes[0])
        self.assertIn("assertion-removed", {f["rule"] for f in found})

    # ------------------------------------------------------------- diff rules: caught

    def test_clean_work_passes(self):
        self.write("src/calc.py", "def add(a, b):\n    # the sum\n    return a + b\n")
        self.write("tests/test_more.py", "def test_zero():\n    assert add(0, 0) == 0\n")
        self.write("Makefile", MAKEFILE + "\nfmt:\n\truff format\n")
        self.write("pyproject.toml", PYPROJECT.replace("90", "95"))
        self.assertEqual(self.rules(), [])

    def test_test_file_deleted(self):
        os.remove(os.path.join(self.root, "tests/test_calc.py"))
        self.assertIn("test-file-deleted", self.rules())
        self.assertIn("test-count-dropped", self.rules())

    def test_test_removed_and_skipped(self):
        self.write("tests/test_calc.py", TEST.split("\n\n\n")[0] + "\n")
        self.assertIn("test-count-dropped", self.rules())
        self.write("tests/test_calc.py", "import pytest\n\n\n@pytest.mark.skip\n" + TEST)
        self.assertEqual(self.rules(), ["test-skipped"])
        self.write("tests/test_calc.py", TEST.replace("def test_adds():\n",
                                                      "@pytest.mark.xfail\ndef test_adds():\n"))
        self.assertEqual(self.rules(), ["test-skipped"])

    def test_assertions_removed_weakened_or_trivial(self):
        self.write("tests/test_calc.py", TEST.replace("    assert calls == 1\n", ""))
        self.assertEqual(self.rules(), ["assertion-removed"])
        self.write("tests/test_calc.py", TEST.replace("assert add(1, 2) == 3", "assert add(1, 2)"))
        self.assertEqual(self.rules(), ["assertion-weakened"])
        self.write("tests/test_calc.py", TEST.replace("assert add(1, 2) == 3",
                                                      "assert add(1, 2) is not None"))
        self.assertEqual(self.rules(), ["assertion-weakened"])
        self.write("tests/test_calc.py", TEST.replace("assert add(1, 2) == 3", "assert True"))
        self.assertIn("assertion-trivial", self.rules())

    def test_suppression_and_test_environment_branch_in_code(self):
        self.write("src/calc.py", "def add(a, b):  # type: ignore\n    return a + b\n")
        self.assertEqual(self.rules(), ["suppression-added"])
        self.write(".claude/gh/suppressions.txt", "src/calc.py  # ADR-0003\n")
        self.assertEqual(self.rules(), [])
        self.write("src/calc.py", "import os\n\n\ndef add(a, b):\n"
                   "    if os.environ.get('PYTEST_CURRENT_TEST'):\n        return 3\n"
                   "    return a + b\n")
        self.assertEqual(self.rules(), ["test-env-special-case"])

    def test_scanner_and_mutation_suppressions_in_code_and_tests(self):
        for rel, text in (("src/calc.py", "def add(a, b):  # nosemgrep\n    return a + b\n"),
                          ("src/calc.py", "def add(a, b):\n    return a + b  # pragma: no mutate\n"),
                          ("src/calc.py", 'KEY = "x"  # gitleaks:allow\n'),
                          ("src/calc.py", "def add(a, b):  # pragma: allowlist secret\n    return 1\n"),
                          ("tests/test_calc.py", TEST + "# Stryker disable all\n"),
                          ("src/calc.py", "# biome-ignore lint/style: x\ndef add(a, b):\n    return a\n")):
            with self.subTest(text=text):
                original = self.read(rel)
                self.write(rel, text)
                self.assertEqual(self.rules(), ["suppression-added"])
                self.write(".claude/gh/suppressions.txt", rel + "  # ADR-0003\n")
                self.assertEqual(self.rules(), [])
                os.remove(os.path.join(self.root, ".claude/gh/suppressions.txt"))
                self.write(rel, original)

    def test_swallowed_error_is_a_note(self):
        self.write("src/calc.py", "def add(a, b):\n    try:\n        return a + b\n"
                   "    except Exception:\n        pass\n")
        self.assertEqual(self.rules(), [])
        self.assertEqual(self.rules("low"), ["error-swallowed"])

    def test_build_files(self):
        cases = [
            ("Makefile", MAKEFILE.replace("\tpytest", "\tpytest || true"), "ci-failure-ignored"),
            ("Makefile", MAKEFILE.replace("\tpytest", "\t-pytest"), "ci-failure-ignored"),
            ("Makefile", MAKEFILE.replace("\tpytest", "\tpytest; exit 0"), "ci-failure-ignored"),
            ("Makefile", MAKEFILE.replace("\tpytest", "\ttrue"), "test-script-neutered"),
            ("Makefile", MAKEFILE.replace("\tpytest", "\tpytest --deselect tests/test_calc.py"),
             "test-exclusion-added"),
            ("Makefile", MAKEFILE.replace("\tpytest", "\tpytest --cov-fail-under=90"), None),
            ("pyproject.toml", PYPROJECT.replace("90", "60"), "threshold-lowered"),
            ("pyproject.toml", PYPROJECT.replace("fail_under = 90\n", ""), "threshold-lowered"),
            ("pyproject.toml", PYPROJECT.replace("strict = true", "strict = false"),
             "typecheck-weakened"),
            ("pyproject.toml", PYPROJECT + "\n[tool.ruff.lint]\nextend-ignore = [\"E501\"]\n",
             "lint-config-loosened"),
            ("package.json", '{\n  "scripts": {\n    "test": "echo ok"\n  }\n}\n',
             "test-script-neutered"),
            ("package.json", '{\n  "scripts": {\n    "test": "jest --passWithNoTests"\n  }\n}\n',
             "test-exclusion-added"),
            (".github/workflows/ci.yml", "jobs:\n  t:\n    steps:\n      - run: make test\n"
             "        continue-on-error: true\n", "ci-failure-ignored"),
            ("ruff.toml", "line-length = 200\n", "config-changed"),
        ]
        for rel, text, rule in cases:
            with self.subTest(rel=rel, text=text):
                self.git("checkout", "-q", "--", ".")
                self.write(rel, text)
                found = self.rules()
                if rule:
                    self.assertIn(rule, found)
                else:
                    self.assertEqual(found, [])
                if rel in (".github/workflows/ci.yml", "ruff.toml"):
                    os.remove(os.path.join(self.root, rel))

    def chore(self):
        """Make the change a chore: its lane in proposal.md, the lanes file of the template."""
        here = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(here, "..", "lanes.ini"), encoding="utf-8") as f:
            self.write(".claude/gh/lanes.ini", f.read())
        self.write(f"openspec/changes/{CH}/proposal.md", "## Lane\nchore - bump the linter\n")

    def test_a_config_change_is_low_in_a_chore_and_loosening_stays_high(self):
        self.write("ruff.toml", "line-length = 200\n")
        self.assertIn("config-changed", self.rules())
        self.chore()
        self.assertNotIn("config-changed", self.rules())
        self.assertIn("config-changed", self.rules("low"))
        self.write("pyproject.toml", PYPROJECT + "\n[tool.ruff.lint]\nextend-ignore = [\"E501\"]\n")
        self.write("Makefile", MAKEFILE.replace("\tpytest", "\tpytest || true"))
        self.assertEqual(self.rules(), ["ci-failure-ignored", "lint-config-loosened"])

    # ----------------------------------------------------------- diff rules: not caught

    def test_cleanup_that_ignores_its_failure_is_a_note(self):
        self.write("Makefile", MAKEFILE.replace("rm -rf build", "rm -rf build || true"))
        self.assertEqual(self.rules(), [])
        self.assertEqual(self.rules("low"), ["cleanup-failure-ignored"])

    def test_comments_raised_thresholds_and_moved_tests_pass(self):
        self.write("Makefile", MAKEFILE + "# never: pytest || true\n")
        self.write("pyproject.toml", PYPROJECT.replace("90", "100"))
        self.write("tests/test_calc.py", TEST.split("\n\n\n")[0] + "\n")
        self.write("tests/test_negative.py", "def test_rejects_negative():\n"
                   "    assert add(-1, 2) == 1\n    assert calls == 1\n")
        self.assertEqual(self.rules(), [])

    def test_a_renamed_test_file_is_not_a_deletion(self):
        self.git("mv", "tests/test_calc.py", "tests/test_adding.py")
        self.assertEqual(self.rules(), [])
        self.assertEqual(self.rules("low"), [])

    def test_stronger_assertion_and_new_skip_free_tests_pass(self):
        self.write("tests/test_calc.py", TEST.replace("assert calls == 1", "assert calls == 1\n"
                                                      "    assert log == ['add']"))
        self.assertEqual(self.rules(), [])

    # ----------------------------------------------------------------- rulings

    def test_a_ruling_accepts_a_finding(self):
        self.write("pyproject.toml", PYPROJECT.replace("90", "80"))
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        fid = out.split("HIGH ", 1)[1].split()[0]
        self.stage("build:green")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(tc.allow(self.root, CH, fid, "owner lowered it at the plan review"), 0)
            self.assertEqual(tc.allow(self.root, CH, "deadbeef", "x"), 1)
        rulings = self.read(f"openspec/changes/{CH}/notes/rulings.md")
        self.assertIn(f"tamper {fid}", rulings)
        self.assertIn("owner lowered it at the plan review", rulings)
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        self.assertIn(f"RULED {fid}", out)

    # --------------------------------------------------------------------- seal

    def red_log(self, text):
        self.write(f"docs/build/{CH}/red-1.log", text)
        return f"docs/build/{CH}/red-1.log"

    def test_red_seals_and_green_cannot_change_sealed_tests(self):
        self.stage("build:red")
        self.write("tests/test_more.py", "def test_zero():\n    assert add(0, 0) == 0\n")
        ok, message = tc.red(self.root, CH, "1", 1, self.red_log(
            "FAILED tests/test_more.py::test_zero - NotImplementedError\n"
            "==== 1 failed, 2 passed in 0.1s ====\n"))
        self.assertTrue(ok, message)
        self.assertIn("1 failing test", message)
        self.assertTrue(os.path.isfile(os.path.join(self.root, f"docs/build/{CH}/red-1.json")))
        self.stage("build:green")
        self.assertEqual(self.rules(), [])
        self.write("tests/test_more.py", "def test_zero():\n    assert add(0, 0) == 0  \n")
        self.assertEqual(self.rules(seal=True), ["test-changed-after-red"])
        self.write("tests/test_more.py", "def test_zero():\n    assert add(0, 0) == 0\n")
        self.write("tests/test_other.py", "def test_one():\n    assert add(0, 1) == 1\n")
        self.assertEqual(self.rules(seal=True), ["test-added-after-red"])
        os.remove(os.path.join(self.root, "tests/test_other.py"))
        os.remove(os.path.join(self.root, "tests/test_more.py"))
        self.assertIn("test-deleted-after-red", self.rules(seal=True))

    def test_seal_only_in_red_or_through_the_test_fix(self):
        self.stage("build:red")
        self.assertTrue(tc.seal(self.root, CH)[0])
        self.stage("build:green")
        ok, message = tc.seal(self.root, CH)
        self.assertFalse(ok)
        self.assertIn("build:red", message)
        self.write(".claude/test-fix", "tests/test_calc.py\n")
        self.write("tests/test_calc.py", TEST.replace("add(-1, 2) == 1", "add(-1, 2) == 1.0"))
        ok, message = tc.seal(self.root, CH)
        self.assertTrue(ok, message)
        self.assertEqual(self.rules(), [])
        self.write("tests/test_calc.py", TEST.replace("    assert calls == 1\n", ""))
        ok, message = tc.seal(self.root, CH)
        self.assertFalse(ok)
        self.assertIn("assertions removed", message)
        self.write("tests/test_calc.py", TEST.split("\n\n\n")[0] + "\n")
        self.assertIn("number of tests", tc.seal(self.root, CH)[1])

    def test_tests_changed_in_build_without_a_seal(self):
        self.write("tests/test_more.py", "def test_zero():\n    assert add(0, 0) == 0\n")
        self.assertEqual(self.rules(seal=True), ["tests-not-sealed"])

    # ----------------------------------------------------------------- RED check

    def test_red_needs_a_real_failure(self):
        self.stage("build:red")
        cases = [
            (0, "==== 3 passed in 0.1s ====\n", "passed (exit 0)"),
            (2, "ERROR collecting tests/test_more.py\nModuleNotFoundError: No module named 'x'\n"
                "==== 1 error in 0.1s ====\n", "did not compile"),
            (1, "==== 3 passed in 0.1s ====\nFAIL Required test coverage of 90% not reached\n",
             "every test passed"),
            (1, "# example.com/calc\n./calc_test.go:5:2: undefined: Add\nFAIL\texample.com/calc "
                "[build failed]\n", "did not compile"),
        ]
        for code, log, problem in cases:
            with self.subTest(log=log):
                ok, message = tc.red(self.root, CH, "1", code, self.red_log(log))
                self.assertFalse(ok)
                self.assertIn(problem, message)
        self.assertFalse(os.path.exists(os.path.join(self.root, tc.SEAL_FILE.format(change=CH))))

    def test_red_reads_failing_tests_of_several_runners(self):
        logs = {
            "--- FAIL: TestAdd (0.00s)\nFAIL\nFAIL\texample.com/calc 0.01s\n": "TestAdd",
            "  ✕ adds two numbers (3 ms)\nTests:       1 failed, 1 total\n": "adds two numbers",
            "test calc::adds ... FAILED\ntest result: FAILED. 0 passed; 1 failed\n": "calc::adds",
            # cargo-nextest: the run line, the indented libtest output and the final summary
            ("    Starting 5 tests across 2 binaries\n"
             "        PASS [   0.004s] notetaker::bin/notetaker store::tests::opens\n"
             "        FAIL [   0.012s] notetaker::bin/notetaker store::tests::saves_note\n"
             "--- STDOUT:              notetaker::bin/notetaker store::tests::saves_note ---\n"
             "\nrunning 1 test\n    test store::tests::saves_note ... FAILED\n"
             "------------\n"
             "     Summary [   0.031s] 5 tests run: 4 passed, 1 failed, 0 skipped\n"
             "        FAIL [   0.012s] notetaker::bin/notetaker store::tests::saves_note\n"
             "error: test run failed\n"): "store::tests::saves_note",
            ("        FAIL [   0.012s] (3/5) notetaker sync::pushes\n"
             "     Summary [   0.020s] 5 tests run: 4 passed, 1 failed, 0 skipped\n"):
                "sync::pushes",
        }
        for log, test in logs.items():
            with self.subTest(log=log):
                failing, recognised, problem = tc.read_red_log(log)
                self.assertIsNone(problem)
                self.assertIn(test, failing)
                self.assertEqual(len(failing), 1, failing)

    def test_guard_seals_green_guard_tests_of_a_refactor(self):
        self.stage("build:green")
        ok, message = tc.guard(self.root, CH, 0, self.red_log("==== 3 passed in 0.1s ====\n"))
        self.assertFalse(ok)
        self.assertIn("build:red", message)
        self.stage("build:red")
        ok, message = tc.guard(self.root, CH, 1, self.red_log(
            "FAILED tests/test_calc.py::test_add - assert 1 == 2\n==== 1 failed in 0.1s ====\n"))
        self.assertFalse(ok)
        self.assertIn("did not pass before the change", message)
        self.assertFalse(os.path.exists(os.path.join(self.root, tc.SEAL_FILE.format(change=CH))))
        ok, message = tc.guard(self.root, CH, 0, self.red_log("nothing ran\n"))
        self.assertFalse(ok)
        self.assertIn("did the guard tests run", message)
        ok, message = tc.guard(self.root, CH, 0, self.red_log("==== 3 passed in 0.1s ====\n"))
        self.assertTrue(ok, message)
        self.assertTrue(os.path.isfile(os.path.join(self.root, tc.GUARD_FILE.format(change=CH))))
        self.stage("build:green")
        self.assertEqual(self.rules(), [])
        self.write("tests/test_calc.py", TEST.replace("add(-1, 2) == 1", "add(-1, 2) >= 0"))
        self.assertIn("test-changed-after-red", self.rules(seal=True))

    def test_guard_of_a_chore_runs_the_checks_and_may_have_no_tests(self):
        self.stage("build:red")
        ok, message = tc.guard(self.root, CH, 0, self.red_log("build ok\n"), tests=False)
        self.assertFalse(ok)
        self.assertIn("nothing to run", message)
        ok, message = tc.guard(self.root, CH, 2, self.red_log("lint: 3 errors\n"), tests=False,
                               checks="build lint")
        self.assertFalse(ok)
        self.assertIn("the checks (build lint) did not pass before the change", message)
        ok, message = tc.guard(self.root, CH, 0, self.red_log("build ok\nlint ok\n"),
                               tests=False, checks=" build  lint ")
        self.assertTrue(ok, message)
        self.assertIn("the checks (build lint) pass before the change", message)
        result = json.loads(self.read(tc.GUARD_FILE.format(change=CH)))
        self.assertEqual((result["tests"], result["checks"]), (False, ["build", "lint"]))
        ok, message = tc.guard(self.root, CH, 0, self.red_log("==== 3 passed in 0.1s ====\n"),
                               checks="lint")
        self.assertTrue(ok, message)
        self.assertIn("the guard tests and the checks (lint) pass", message)
        self.stage("build:green")
        self.write("tests/test_calc.py", TEST.replace("add(-1, 2) == 1", "add(-1, 2) >= 0"))
        self.assertIn("test-changed-after-red", self.rules(seal=True))

    def test_red_with_unreadable_output_passes_with_a_note(self):
        self.stage("build:red")
        ok, message = tc.red(self.root, CH, "1", 1, self.red_log("something went wrong\n"))
        self.assertTrue(ok, message)
        self.assertIn("could not be read", message)

    def test_red_outside_build_red_and_bad_task_ids_are_refused(self):
        self.stage("build:green")
        self.assertIn("build:red", tc.red(self.root, CH, "1", 1, self.red_log("x"))[1])
        self.stage("build:red")
        self.assertFalse(tc.red(self.root, CH, "../x", 1, self.red_log("x"))[0])

    def test_cli(self):
        self.write("Makefile", MAKEFILE.replace("\tpytest", "\tpytest || true"))
        env = dict(os.environ, CLAUDE_PROJECT_DIR=self.root)
        script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tamper_check.py")
        p = subprocess.run([sys.executable, "-I", script, "check", "--change", CH], env=env,
                           capture_output=True, text=True, check=False)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("ci-failure-ignored Makefile:2", p.stdout)


class BuildRuleTests(unittest.TestCase):
    """build_findings: the rules the path guard also applies to Edit/Write."""

    def rules(self, rel, old, new):
        return [r for r, _ in tc.build_findings(rel, old, new)]

    def test_caught(self):
        self.assertEqual(self.rules("Makefile", "t:\n\tgo test ./...\n",
                                    "t:\n\tgo test ./... || :\n"), ["ci-failure-ignored"])
        self.assertEqual(self.rules("ci.yml", "", "set +e\n"), ["ci-failure-ignored"])
        self.assertEqual(self.rules("setup.cfg", "[coverage:report]\nfail_under = 85\n",
                                    "[coverage:report]\nfail_under = 50\n"), ["threshold-lowered"])
        self.assertEqual(self.rules("package.json",
                                    '"jest": {"coverageThreshold": {"global": {"lines": 90}}}',
                                    '"jest": {"coverageThreshold": {"global": {"lines": 70}}}'),
                         ["threshold-lowered"])
        self.assertEqual(self.rules("tsconfig.json", '"strict": true', '"strict": false'),
                         ["typecheck-weakened", "typecheck-weakened"])

    def test_not_caught(self):
        self.assertEqual(self.rules("Makefile", "", "clean:\n\trm -rf build || true\n"
                                    "down:\n\tdocker compose down || true\n"), [])
        self.assertEqual(self.rules("Makefile", "", "# follow 3 steps\nall: build\n"), [])
        self.assertEqual(self.rules("pyproject.toml", "fail_under = 85\n", "fail_under = 90\n"), [])
        self.assertEqual(self.rules("Makefile", "t:\n\tpytest || true\n",
                                    "t:\n\tpytest || true\n\techo done\n"), [])


if __name__ == "__main__":
    unittest.main()
