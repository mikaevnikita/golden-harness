"""Tests for gate_canary.py with a toy repository whose commands.mk targets are shell
one-liners (needs git and make). Run: python3 -I -m unittest discover -s scripts"""
import io
import os
import shutil
import signal
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate_canary as gc  # noqa: E402

# lint fails on the word UNUSED in src/, types on TYPEERR, test unless src/app.txt says ok,
# and prints a coverage message when it says `nope`, arch is a stub, mutate passes always (and
# would be skipped with mutation = 0).
COMMANDS = """gh-todo = @echo "make $@: not configured yet"; exit 1
lint:
\t@! grep -rn UNUSED src
types:
\t@! grep -rn TYPEERR src
test:
\t@if grep -q nope src/app.txt; then echo "Coverage 40% under fail-under 90%"; exit 2; fi
\t@grep -q ok src/app.txt
\t@$(if $(GH_JUNIT_DIR),mkdir -p "$(GH_JUNIT_DIR)" && if grep -q skipme src/app.txt; \
\t  then echo '<testsuite/>'; else echo '$(CASE)'; fi > "$(GH_JUNIT_DIR)/unit.xml",true)
arch:
\t$(gh-todo)
mutate:
\t@test -n "$(GH_MUTATION)" && echo "mutation $(GH_MUTATION)"
"""
CASE = '<testsuite><testcase classname="tests.test_app" name="test_app_is_ok"/></testsuite>'
COMMANDS = f"CASE = {CASE}\n" + COMMANDS
DEFAULTS = "[project]\nkind = new\n[quality]\nmutation = 0\n"


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True,
                          text=True).stdout


def patch(path, old, new):
    return (f"diff --git a/{path} b/{path}\n--- a/{path}\n+++ b/{path}\n"
            f"@@ -1 +1 @@\n-{old}\n+{new}\n")


@unittest.skipIf(shutil.which("make") is None or shutil.which("git") is None, "no make or git")
class GateCanaryTest(unittest.TestCase):
    def setUp(self):
        self.repo = tempfile.mkdtemp()
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.repo, True)
        self.addCleanup(shutil.rmtree, self.tmp, True)
        old_tmp = tempfile.tempdir
        tempfile.tempdir = self.tmp  # the worktrees go here, so leftovers are visible
        self.addCleanup(setattr, tempfile, "tempdir", old_tmp)
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "config", "user.email", "t@example.com")
        git(self.repo, "config", "user.name", "t")
        self.write("src/app.txt", "ok\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "base")
        self.write(".claude/gh/commands.mk", COMMANDS)
        self.write(".claude/gh/defaults.ini", DEFAULTS)
        self.logs = os.path.join(self.repo, "docs/build/skeleton")

    def write(self, rel, text):
        path = os.path.join(self.repo, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)

    def canary(self, name, text):
        self.write(f".claude/gh/canaries/{name}", text)

    def good_canaries(self):
        self.canary("lint.patch", "why: an unused name\n\n" + patch("src/app.txt", "ok", "ok UNUSED"))
        self.canary("types.file", "path: src/typed.txt\n\nTYPEERR\n")
        self.canary("test.patch", patch("src/app.txt", "ok", "bad"))
        self.canary("coverage-domain.patch", "expect: under fail-under \\d+%\n\n"
                    + patch("src/app.txt", "ok", "nope"))
        self.canary("junit.patch", "planned: tests/test_app.py::test_app_is_ok\n\n"
                    + patch("src/app.txt", "ok", "ok skipme"))

    def run_gc(self, only=()):
        lines = []
        ok, _ = gc.run(self.repo, None, self.logs, list(only), list(gc.LINKS), 60,
                       say=lines.append)
        return ok, "\n".join(lines)

    def assert_clean_up(self):
        listing = git(self.repo, "worktree", "list", "--porcelain")
        self.assertEqual(listing.count("worktree "), 1, listing)
        self.assertEqual([n for n in os.listdir(self.tmp) if n.startswith("gh-")], [])

    def test_every_gate_catches_its_canary(self):
        self.good_canaries()
        ok, out = self.run_gc()
        self.assertTrue(ok, out)
        for name in ("lint", "types", "test", "coverage-domain", "junit"):
            self.assertRegex(out, rf"{name} \(.*\): catches")
        self.assertNotIn("arch", out)  # a stub without a canary: neither run nor missing
        self.assertNotIn("missing", out)
        self.assertTrue(os.path.isfile(os.path.join(self.logs, "canary-lint.log")))
        self.assertTrue(os.path.isfile(os.path.join(self.logs, "canary-clean-test.log")))
        self.assert_clean_up()

    def test_a_gate_that_never_fails_does_not_catch(self):
        self.good_canaries()
        self.write(".claude/gh/commands.mk", COMMANDS.replace("@! grep -rn TYPEERR src",
                                                              "@test -d src"))
        ok, out = self.run_gc()
        self.assertFalse(ok)
        self.assertRegex(out, r"types \(.*\): does NOT catch")
        self.assertRegex(out, r"lint \(.*\): catches")
        self.assert_clean_up()

    def test_a_target_red_on_the_clean_tree_is_reported(self):
        self.good_canaries()
        self.write(".claude/gh/commands.mk", COMMANDS.replace("@! grep -rn UNUSED src", "@exit 3"))
        ok, out = self.run_gc()
        self.assertFalse(ok)
        self.assertRegex(out, r"lint \(.*\): clean fails")
        self.assert_clean_up()

    def test_the_owners_uncommitted_work_is_checked_and_left_alone(self):
        self.good_canaries()
        self.write("src/app.txt", "nope\n")  # HEAD would fail `test`; the working tree passes
        git(self.repo, "commit", "-qam", "x")
        self.write("src/app.txt", "ok\n")
        self.write("src/new.txt", "fresh\n")  # untracked, still part of the snapshot
        self.logs = os.path.join(self.tmp, "logs")
        status = git(self.repo, "status", "--porcelain")
        head = git(self.repo, "rev-parse", "HEAD")
        ok, out = self.run_gc()
        self.assertTrue(ok, out)
        self.assertEqual(git(self.repo, "status", "--porcelain"), status)
        self.assertEqual(git(self.repo, "rev-parse", "HEAD"), head)
        self.assertFalse(os.path.exists(os.path.join(self.repo, "src/typed.txt")))
        with open(os.path.join(self.repo, "src/app.txt")) as f:
            self.assertEqual(f.read(), "ok\n")

    def test_snapshot_includes_uncommitted_changes(self):
        with open(os.path.join(self.repo, "src/app.txt"), "w") as f:
            f.write("changed\n")
        commit = gc.snapshot(self.repo)
        self.assertEqual(git(self.repo, "show", f"{commit}:src/app.txt"), "changed\n")
        self.assertNotIn(".claude", git(self.repo, "ls-tree", "-r", "--name-only", commit))

    def test_mutation_off_and_stubs_are_skipped(self):
        self.good_canaries()
        self.canary("mutate.patch", "expect: survived\n\n" + patch("src/app.txt", "ok", "ok"))
        self.canary("arch.patch", "expect: broken contract\n\n" + patch("src/app.txt", "ok", "ok"))
        ok, out = self.run_gc()
        self.assertTrue(ok, out)
        self.assertRegex(out, r"mutate \(.*\): skipped: mutation = 0")
        self.assertRegex(out, r"arch \(.*\): skipped: `arch` is not configured")

    def test_a_target_an_adr_declares_unused_is_skipped(self):
        self.good_canaries()
        self.write(".claude/gh/commands.mk", COMMANDS.replace(
            "arch:\n\t$(gh-todo)", 'arch:\n\t@echo "arch: not used, ADR-0003"'))
        ok, out = self.run_gc()
        self.assertTrue(ok, out)
        self.assertNotIn("arch: missing", out)
        self.canary("arch.patch", "expect: broken contract\n\n" + patch("src/app.txt", "ok", "ok"))
        ok, out = self.run_gc()
        self.assertTrue(ok, out)
        self.assertRegex(out, r"arch \(.*\): skipped: `arch` is declared unused \(ADR-0003\)")

    def test_a_configured_gate_without_a_canary_is_missing(self):
        self.canary("lint.patch", patch("src/app.txt", "ok", "ok UNUSED"))
        self.write(".claude/gh/defaults.ini", "[quality]\nmutation = 60\n")
        ok, out = self.run_gc()
        self.assertFalse(ok)
        for gate in ("types", "test", "coverage", "mutate", "junit"):
            self.assertIn(f"{gate}: missing", out)
        self.assertNotIn("arch: missing", out)

    def test_a_planned_test_left_in_the_run_does_not_catch(self):
        self.good_canaries()
        self.canary("junit.patch", "planned: tests/test_app.py::test_app_is_ok\n\n"
                    + patch("src/app.txt", "ok", "ok still"))
        ok, out = self.run_gc()
        self.assertFalse(ok)
        self.assertRegex(out, r"junit \(.*\): does NOT catch: the planned test "
                              r"tests/test_app.py::test_app_is_ok still passed")

    def test_a_test_run_without_a_report_fails_clean(self):
        self.good_canaries()
        self.write(".claude/gh/commands.mk", COMMANDS.replace("unit.xml", "../elsewhere.xml"))
        ok, out = self.run_gc()
        self.assertFalse(ok)
        self.assertRegex(out, r"junit \(.*\): clean fails: the planned test "
                              r"tests/test_app.py::test_app_is_ok is absent")
        self.assertRegex(out, r"test \(.*\): catches")

    def test_a_junit_canary_needs_its_planned_test(self):
        self.good_canaries()
        self.canary("junit.patch", patch("src/app.txt", "ok", "ok skipme"))
        ok, out = self.run_gc()
        self.assertFalse(ok)
        self.assertIn("needs a `planned: <path>::<test name>` line", out)

    def test_the_owners_no_report_decision_skips_the_junit_canary(self):
        self.good_canaries()
        self.write("openspec/changes/ch/test-plan.md",
                   "# Test plan\n\n## Test results\n\n- none: the engine writes no report\n")
        c = gc.parse(os.path.join(self.repo, ".claude/gh/canaries/junit.patch"))
        values = {"tests.mutation": "0", "stages.autotests": "no", "stages.load": "no"}
        configured = gc.configured_targets(self.repo)
        self.assertIsNone(gc.skip_reason(self.repo, c, values, None, configured))
        self.assertEqual(gc.skip_reason(self.repo, c, values, "ch", configured),
                         "the owner accepted no test report at the plan review (the engine writes no report)")
        self.assertNotIn("junit", gc.missing(self.repo, [], values, "ch", configured))

    def test_any_contract_under_api_needs_the_contract_canary(self):
        self.good_canaries()
        self.write(".claude/gh/commands.mk", COMMANDS + "contract:\n\t@test -d api\n")
        self.write("api/README.md", "contracts live here\n")
        ok, out = self.run_gc()
        self.assertTrue(ok, out)
        self.assertNotIn("contract: missing", out)
        self.write("api/events/order-placed.json", "{}\n")
        ok, out = self.run_gc()
        self.assertFalse(ok)
        self.assertIn("contract: missing", out)

    def test_no_canaries_fails(self):
        self.write(".claude/gh/commands.mk", "gh-todo = @exit 1\nlint:\n\t$(gh-todo)\n")
        ok, out = self.run_gc()
        self.assertFalse(ok)
        self.assertIn("no canary", out)

    def test_a_broken_canary_fails_and_cleans_up(self):
        self.good_canaries()
        self.canary("lint.patch", patch("src/app.txt", "not there", "x"))
        self.canary("bogus.patch", patch("src/app.txt", "ok", "x"))
        self.canary("test-x.file", "\nno path line\n")
        ok, out = self.run_gc()
        self.assertFalse(ok)
        self.assertRegex(out, r"lint \(.*\): broken: the patch does not apply")
        self.assertRegex(out, r"bogus \(.*\): broken: unknown gate")
        self.assertRegex(out, r"test-x \(.*\): broken: a .file canary needs a `path:` line")
        self.assert_clean_up()

    def test_coverage_mutate_and_arch_canaries_need_expect(self):
        self.good_canaries()
        self.canary("coverage-domain.patch", patch("src/app.txt", "ok", "nope"))
        self.canary("arch.patch", "expect: (unclosed\n\n" + patch("src/app.txt", "ok", "x"))
        ok, out = self.run_gc()
        self.assertFalse(ok)
        self.assertRegex(out, r"coverage-domain \(.*\): broken: a coverage canary needs an "
                              r"`expect: <regex>` line")
        self.assertRegex(out, r"arch \(.*\): broken: `expect:` is not a valid regular")

    def test_a_failure_without_the_expected_message_is_another_reason(self):
        self.good_canaries()  # `bad` fails the test target with no coverage message
        self.canary("coverage-domain.patch", "expect: under fail-under \\d+%\n\n"
                    + patch("src/app.txt", "ok", "bad"))
        ok, out = self.run_gc()
        self.assertFalse(ok)
        self.assertRegex(out, r"coverage-domain \(.*\): broke for another reason: `make test` "
                              r"failed \(exit 2\)")
        self.assertRegex(out, r"test \(.*\): catches")  # no expect: any failure counts

    def test_expect_ignores_the_header_of_the_log(self):
        self.good_canaries()  # the header lists GH_MUTATION=0: never a match for the tool
        self.canary("coverage-domain.patch", "expect: GH_MUTATION\n\n"
                    + patch("src/app.txt", "ok", "nope"))
        ok, out = self.run_gc()
        self.assertFalse(ok)
        self.assertRegex(out, r"coverage-domain \(.*\): broke for another reason")

    def merge_canary(self):
        add = lambda line: ("diff --git a/src/app.txt b/src/app.txt\n--- a/src/app.txt\n"  # noqa: E731
                            f"+++ b/src/app.txt\n@@ -1 +1,2 @@\n ok\n+{line}\n")
        self.canary("merge-list.patch", "why: two tasks add a line to the same list\n\n"
                    + add("one") + "=== second change ===\n" + add("two"))

    def test_a_merge_canary_needs_the_merge_configuration(self):
        self.merge_canary()
        ok, out = self.run_gc(only=["merge"])
        self.assertFalse(ok)
        self.assertRegex(out, r"merge-list \(.*\): does NOT merge: conflicts left in src/app.txt")
        self.assert_clean_up()
        with open(os.path.join(self.repo, ".git/info/attributes"), "w") as f:
            f.write("src/app.txt merge=union\n")
        ok, out = self.run_gc(only=["merge"])
        self.assertTrue(ok, out)
        self.assertRegex(out, r"merge-list \(.*\): merges")
        self.assert_clean_up()

    def test_a_merge_canary_needs_two_changes(self):
        self.canary("merge-one.patch", patch("src/app.txt", "ok", "ok two"))
        ok, out = self.run_gc(only=["merge"])
        self.assertFalse(ok)
        self.assertIn("two diffs separated by a line `=== second change ===`", out)

    def test_only_runs_the_named_gates(self):
        self.good_canaries()
        ok, out = self.run_gc(only=["lint"])
        self.assertTrue(ok, out)
        self.assertNotIn("types", out)

    def test_quality_values_reach_the_target(self):
        self.write(".claude/gh/defaults.ini", "[quality]\nmutation = 70\n")
        self.canary("mutate.patch", "expect: survived\n\n" + patch("src/app.txt", "ok", "ok"))
        self.run_gc(only=["mutate"])
        with open(os.path.join(self.logs, "canary-clean-mutate.log")) as f:
            self.assertIn("mutation 70", f.read())

    def test_an_interrupt_removes_the_worktrees(self):
        self.good_canaries()
        calls = []

        def interrupt(*a):
            calls.append(a)
            if len(calls) > 1:
                raise KeyboardInterrupt
            return 0

        saved = {s: signal.getsignal(s) for s in (signal.SIGTERM, signal.SIGHUP)}
        self.addCleanup(lambda: [signal.signal(s, h) for s, h in saved.items()])
        with mock.patch.object(gc, "run_target", side_effect=interrupt), \
                redirect_stdout(io.StringIO()) as out:
            code = gc.main(["--root", self.repo])
        self.assertEqual(code, 130, out.getvalue())
        self.assertIn("interrupted", out.getvalue())
        self.assert_clean_up()

    def test_main_writes_the_summary(self):
        self.good_canaries()
        saved = {s: signal.getsignal(s) for s in (signal.SIGTERM, signal.SIGHUP)}
        self.addCleanup(lambda: [signal.signal(s, h) for s, h in saved.items()])
        with redirect_stdout(io.StringIO()) as out:
            code = gc.main(["--root", self.repo])
        self.assertEqual(code, 0, out.getvalue())
        with open(os.path.join(self.logs, "canary-summary.log")) as f:
            lines = f.read().splitlines()
        self.assertTrue(lines[-1].startswith("PASS"), lines)
        self.assertEqual(lines[0], "commands.mk sha256: " + gc.commands_hash(self.repo))

    def main_quiet(self, *args):
        saved = {s: signal.getsignal(s) for s in (signal.SIGTERM, signal.SIGHUP)}
        self.addCleanup(lambda: [signal.signal(s, h) for s, h in saved.items()])
        with redirect_stdout(io.StringIO()) as out:
            code = gc.main(["--root", self.repo, *args])
        return code, out.getvalue()

    def test_check_needs_a_passing_run_against_the_current_commands(self):
        self.good_canaries()
        code, out = self.main_quiet("--check")
        self.assertEqual(code, 1, out)
        self.assertIn("the gate canaries have not run", out)
        self.assertIn("make -f .claude/gh/gh.mk gate-canary", out)
        self.assertEqual(self.main_quiet()[0], 0)
        code, out = self.main_quiet("--check")
        self.assertEqual(code, 0, out)
        self.assertIn("PASS", out)
        self.write(".claude/gh/commands.mk", COMMANDS + "\n# tuned\n")
        code, out = self.main_quiet("--check")
        self.assertEqual(code, 1, out)
        self.assertIn("commands.mk changed since the last canary run", out)
        self.assertIn("run `make -f .claude/gh/gh.mk gate-canary` again".lower(), out.lower())

    def test_check_fails_on_a_failed_or_limited_run(self):
        self.good_canaries()
        self.write(".claude/gh/commands.mk", COMMANDS.replace("@! grep -rn TYPEERR src",
                                                              "@test -d src"))
        self.assertEqual(self.main_quiet()[0], 1)
        code, out = self.main_quiet("--check")
        self.assertEqual(code, 1, out)
        self.assertIn("the last canary run did not pass (FAIL", out)
        self.write(".claude/gh/commands.mk", COMMANDS)
        self.assertEqual(self.main_quiet("--only", "lint")[0], 0)
        code, out = self.main_quiet("--check")
        self.assertEqual(code, 1, out)
        self.assertIn("only: lint", out)

    def test_check_fails_on_a_summary_without_a_hash(self):
        self.good_canaries()
        self.write("docs/build/skeleton/canary-summary.log", "PASS (4 run, 0 problem(s))\n")
        code, out = self.main_quiet("--check")
        self.assertEqual(code, 1, out)
        self.assertIn("records no commands.mk hash", out)

    def test_check_passes_where_canaries_do_not_apply(self):
        self.write(".claude/gh/commands.mk", "gh-todo = @exit 1\nlint:\n\t$(gh-todo)\n"
                   "test:\n\t$(gh-todo)\n")
        code, out = self.main_quiet("--check")
        self.assertEqual(code, 0, out)
        self.assertIn("canaries do not apply", out)
        self.write(".claude/gh/canaries/lint.patch", patch("src/app.txt", "ok", "x"))
        self.assertEqual(self.main_quiet("--check")[0], 1)  # a canary written: it must run

    def test_check_passes_when_an_adr_declares_the_only_gate_unused(self):
        self.write(".claude/gh/commands.mk", "gh-todo = @exit 1\nlint:\n\t$(gh-todo)\n"
                   'arch:\n\t@echo "arch: not used, ADR-0003"\n')
        code, out = self.main_quiet("--check")
        self.assertEqual(code, 0, out)
        self.assertIn("canaries do not apply", out)

    def test_check_reads_the_adoption_logs(self):
        self.good_canaries()
        self.write(".claude/gh/defaults.ini", DEFAULTS.replace("kind = new", "kind = adopted"))
        self.write("docs/build/adopt/canary-summary.log",
                   f"commands.mk sha256: {gc.commands_hash(self.repo)}\nPASS (4 run)\n")
        code, out = self.main_quiet("--check")
        self.assertEqual(code, 0, out)
        self.assertIn("docs/build/adopt/canary-summary.log", out)

    def test_the_make_target_runs_it(self):
        self.good_canaries()
        here = os.path.dirname(os.path.abspath(__file__))
        shutil.copytree(here, os.path.join(self.repo, ".claude/gh/scripts"),
                        ignore=shutil.ignore_patterns("test_*", "__pycache__"))
        shutil.copy(os.path.join(os.path.dirname(here), "gh.mk"),
                    os.path.join(self.repo, ".claude/gh/gh.mk"))
        p = subprocess.run(["make", "-f", ".claude/gh/gh.mk", "gate-canary", "GATES=lint test"],
                           cwd=self.repo, capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("lint (lint.patch -> make lint): catches", p.stdout)
        self.assertNotIn("types", p.stdout)
        self.assert_clean_up()


if __name__ == "__main__":
    unittest.main()
