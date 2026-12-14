"""Tests for adr_check.py. Run: python3 -I -m unittest discover -s scripts -p 'test_*.py'"""
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adr_check  # noqa: E402


class AdrCheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.write("src/ledger/ledger.py", "")

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, text):
        path = os.path.join(self.root, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def adr(self, name, head):
        self.write(f"openspec/adr/{name}", f"# Title\n\n{head}\n\nWe decided X because Y.\n")

    def run_check(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = adr_check.main(["--root", self.root, *args])
        return code, out.getvalue()

    def test_sound_adrs_pass_and_old_ones_are_only_counted(self):
        self.adr("0001-old.md", "We use Postgres.")
        self.adr("0002-ledger.md", "Status: accepted\nCovers: `src/ledger/`, src/**/*.py\n"
                                   "Stale when: we need multi-region writes")
        self.adr("0003-flags.md", "**Status:** accepted\n**Covers:** none")
        self.adr("0004-queue.md", "- Status: superseded by [ADR-0002](0002-ledger.md)")
        self.adr("0005-idea.md", "Status: proposed")
        self.write("openspec/adr/README.md", "not an ADR")
        code, out = self.run_check("--strict")
        self.assertEqual(code, 0, out)
        self.assertIn("adr: PASS (5 ADRs, 4 with Status, 1 in the old format", out)

    def test_findings_are_warnings_by_default(self):
        self.adr("0001-a.md", "Status: accepted\nCovers: src/ledger/, src/payments/*.py")
        self.adr("0002-b.md", "Status: superseded")
        self.adr("0003-c.md", "Status: superseded by ADR-0009")
        self.adr("0004-d.md", "Status: accepted")
        self.adr("0005-e.md", "Status: done")
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        self.assertIn("WARN openspec/adr/0001-a.md: Covers src/payments/*.py, which no longer "
                      "exists", out)
        self.assertNotIn("Covers src/ledger/", out)
        self.assertIn("0002-b.md: superseded, but names no ADR", out)
        self.assertIn("0003-c.md: superseded by ADR-0009, which is not in openspec/adr/", out)
        self.assertIn("0004-d.md: accepted, but has no Covers line", out)
        self.assertIn("0005-e.md: unknown Status 'done'", out)
        self.assertIn("adr: WARN (5 ADRs, 5 with Status, 0 in the old format (not checked), "
                      "5 findings)", out)

    def test_strict_fails_on_findings(self):
        self.adr("0001-a.md", "Status: accepted\nCovers: gone.py")
        code, out = self.run_check("--strict")
        self.assertEqual(code, 1)
        self.assertIn("FAIL openspec/adr/0001-a.md: Covers gone.py", out)

    def test_deprecated_covers_are_not_checked(self):
        self.adr("0001-a.md", "Status: deprecated\nCovers: gone.py")
        self.assertEqual(self.run_check("--strict")[0], 0)

    def test_no_adr_folder_passes(self):
        code, out = self.run_check("--strict")
        self.assertEqual(code, 0)
        self.assertIn("adr: PASS (0 ADRs", out)


if __name__ == "__main__":
    unittest.main()
