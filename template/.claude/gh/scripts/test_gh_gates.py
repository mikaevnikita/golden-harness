"""Tests for the parallel checks of gh.mk (gate-task, gate-verify) with a fake commands.mk.
Run: python3 -I -m unittest discover -s scripts"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest

GH_MK = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "gh.mk")

# lint and test each leave a start marker and wait (up to 2 s) for the other's: both markers
# seen means they ran at the same time. mutate-incr records whether test had ended before it.
COMMANDS = """GH_SERIAL = mutate-incr mutate
lint:
\t@touch lint.start; i=0; while [ ! -f test.start ] && [ $$i -lt 20 ]; do sleep 0.1; i=$$((i+1)); done; \\
\t  if [ -f test.start ]; then touch lint.saw-test; fi; echo lint-output; $(if $(LINT_FAIL),exit 1)
test:
\t@touch test.start; i=0; while [ ! -f lint.start ] && [ $$i -lt 20 ]; do sleep 0.1; i=$$((i+1)); done; \\
\t  if [ -f lint.start ]; then touch test.saw-lint; fi; sleep 0.3; echo test-output; touch test.done
types:
\t@echo types-output
arch:
\t@echo arch-output
mutate-incr:
\t@if [ -f test.done ]; then touch mutate-incr.after-test; fi; echo mutate-incr-output
mutate:
\t@if [ -f test.done ]; then touch mutate.after-test; fi; echo mutate-output
"""


def make_has_output_sync():
    try:
        out = subprocess.run(["make", "--version"], capture_output=True, text=True).stdout
    except OSError:
        return False
    m = re.search(r"GNU Make (\d+)\.", out)
    return bool(m) and int(m.group(1)) >= 4


@unittest.skipIf(shutil.which("make") is None, "no make")
class GateChecksTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.root, ".claude", "gh"))
        shutil.copy(GH_MK, os.path.join(self.root, ".claude", "gh", "gh.mk"))
        with open(os.path.join(self.root, ".claude", "gh", "commands.mk"), "w") as f:
            f.write(COMMANDS)

    def tearDown(self):
        shutil.rmtree(self.root)

    def gate(self, target="gate-task", *extra):
        env = {k: v for k, v in os.environ.items()
               if k not in ("MAKEFLAGS", "MFLAGS", "MAKELEVEL", "MAKEOVERRIDES")}
        p = subprocess.run(["make", "-f", ".claude/gh/gh.mk", target, "CHANGE=x", "PYTHON=true",
                            "OPENSPEC=true", *extra], cwd=self.root, env=env,
                           capture_output=True, text=True, timeout=60)
        return p.returncode, p.stdout + p.stderr

    def there(self, name):
        return os.path.exists(os.path.join(self.root, name))

    @unittest.skipUnless(make_has_output_sync(), "make has no -O (GNU make 4.0+ needed)")
    def test_checks_run_at_the_same_time_and_serial_ones_after(self):
        code, out = self.gate()
        self.assertEqual(code, 0, out)
        self.assertTrue(self.there("lint.saw-test") and self.there("test.saw-lint"), out)
        self.assertTrue(self.there("mutate-incr.after-test"), out)
        self.assertNotIn("one by one", out)
        for name in ("lint", "types", "arch", "test", "mutate-incr"):
            self.assertIn(name + "-output", out)

    @unittest.skipUnless(make_has_output_sync(), "make has no -O (GNU make 4.0+ needed)")
    def test_failure_fails_the_gate_and_keeps_every_output(self):
        code, out = self.gate("gate-task", "LINT_FAIL=1")
        self.assertNotEqual(code, 0, out)
        for name in ("lint", "types", "arch", "test"):
            self.assertIn(name + "-output", out)
        self.assertNotIn("mutate-incr-output", out)  # serial checks wait for the group to pass

    @unittest.skipUnless(make_has_output_sync(), "make has no -O (GNU make 4.0+ needed)")
    def test_empty_serial_list_runs_mutation_beside_the_tests(self):
        code, out = self.gate("gate-task", "GH_SERIAL=")
        self.assertEqual(code, 0, out)
        self.assertFalse(self.there("mutate-incr.after-test"), out)
        self.assertIn("mutate-incr-output", out)

    @unittest.skipUnless(make_has_output_sync(), "make has no -O (GNU make 4.0+ needed)")
    def test_verify_runs_full_mutation_not_incremental(self):
        code, out = self.gate("gate-verify")
        self.assertEqual(code, 0, out)
        self.assertTrue(self.there("lint.saw-test"), out)
        self.assertTrue(self.there("mutate.after-test"), out)
        self.assertNotIn("mutate-incr-output", out)

    def test_without_output_sync_checks_run_one_by_one_with_a_note(self):
        extra = () if not make_has_output_sync() else ("GH_PARALLEL=no",)
        code, out = self.gate("gate-task", *extra)
        self.assertEqual(code, 0, out)
        self.assertEqual(len(re.findall(r"the checks run one by one", out)), 1, out)
        self.assertFalse(self.there("lint.saw-test"), out)
        self.assertTrue(self.there("mutate-incr.after-test"), out)

    def test_sequential_failure_still_fails_the_gate(self):
        code, out = self.gate("gate-task", "LINT_FAIL=1", "GH_PARALLEL=no")
        self.assertNotEqual(code, 0, out)
        self.assertNotIn("mutate-incr-output", out)

    def test_mutation_off_drops_the_mutation_check(self):
        code, out = self.gate("gate-task", "GH_MUTATION=0", "GH_PARALLEL=no")
        self.assertEqual(code, 0, out)
        self.assertNotIn("mutate-incr-output", out)
        self.assertIn("test-output", out)


if __name__ == "__main__":
    unittest.main()
