"""Tests for suppressions_diff.py. Run: python3 -I -m unittest discover -s scripts"""
import io
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import suppressions_diff as sd  # noqa: E402

HEADER = "# Files where suppressions are allowed.\n#   src/generated/*   # ADR-0004: example\n"


class SuppressionsDiffTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, rel, text):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def run_cmd(self, *argv):
        out = io.StringIO()
        with redirect_stdout(out):
            code = sd.main([*argv, "--change", "add-pay", "--root", self.root])
        return code, out.getvalue()

    def test_lists_only_the_lines_added_since_the_snapshot(self):
        self.write(sd.SUPPRESSIONS, HEADER + "gen/*   # ADR-0002: generated stubs\n")
        self.run_cmd("snapshot")
        self.write(sd.SUPPRESSIONS, HEADER + "gen/*    # ADR-0002: generated stubs\n"
                   "sim/*   # ADR-0007: seeded random, not crypto\nscripts/x.py\n")
        code, out = self.run_cmd("added")
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines(), [
            "sim/* # ADR-0007: seeded random, not crypto",
            "scripts/x.py   (no ADR cited)",
            "suppressions: 2 added",
        ])

    def test_the_snapshot_is_taken_once(self):
        self.write(sd.SUPPRESSIONS, HEADER)
        self.run_cmd("snapshot")
        self.write(sd.SUPPRESSIONS, HEADER + "a/*  # ADR-0001: x\n")
        code, out = self.run_cmd("snapshot")
        self.assertIn("snapshot kept", out)
        self.assertEqual(self.run_cmd("added")[1].splitlines()[-1], "suppressions: 1 added")

    def test_no_file_means_an_empty_base_and_nothing_added(self):
        self.run_cmd("snapshot")
        self.assertEqual(self.run_cmd("added")[1].strip(), "suppressions: 0 added")

    def test_without_a_snapshot_every_line_is_listed_and_said_so(self):
        self.write(sd.SUPPRESSIONS, HEADER + "a/*  # ADR-0001: x\n")
        out = self.run_cmd("added")[1]
        self.assertIn("a/* # ADR-0001: x", out)
        self.assertIn("1 added (no base recorded: every line listed)", out)

    def test_without_a_snapshot_the_tracked_file_at_the_merge_base_is_the_base(self):
        def git(*args):
            subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)
        git("init", "-q", "-b", "main")
        git("config", "user.email", "t@example.com")
        git("config", "user.name", "t")
        self.write(sd.SUPPRESSIONS, HEADER + "a/*  # ADR-0001: x\n")
        git("add", "-A")
        git("commit", "-qm", "base")
        git("checkout", "-qb", "feature/add-pay")
        self.write(sd.SUPPRESSIONS, HEADER + "a/*  # ADR-0001: x\nb/*  # ADR-0003: y\n")
        out = self.run_cmd("added")[1]
        self.assertEqual(out.splitlines(), ["b/* # ADR-0003: y",
                                            "suppressions: 1 added (base: the file at the merge-base)"])


if __name__ == "__main__":
    unittest.main()
