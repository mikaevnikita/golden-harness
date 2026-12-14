"""Tests for product_traces.py. Run: python3 -I -m unittest discover -s scripts -p 'test_*.py'"""
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import product_traces  # noqa: E402


class ProductTracesTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.root)

    def write(self, rel, text):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def run_cmd(self, *args):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = product_traces.main(["--root", self.root, *args])
        return code, buf.getvalue()

    def test_each_workflow_word_is_found_with_its_line(self):
        lines = {
            ".claude": 'extend-exclude = [".claude", "openspec"]',
            "GH_": "COV ?= $(GH_COVERAGE_DOMAIN)",
            "RT:": "@pytest.mark.required('RT:common/observability/request-id')",
            "golden-harness": "# set up by golden-harness",
            "openspec/changes": "see openspec/changes/pay/design.md",
            "rulings": "Recorded in the rulings.",
            "G2a": "Approved at G2a.",
            "owner": "The owner decided to keep it.",
            "rule pack": "The rule pack says so.",
            "suppressions.txt": "Listed in suppressions.txt.",
        }
        for word, line in lines.items():
            self.assertEqual(product_traces.line_hits(line), [word], line)

    def test_ordinary_product_words_are_not_traces(self):
        for line in ["owner_id = account.owner_id", "class Owner:", "self.ownership = x",
                     "env: GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}", "ART:1", "start = 'G2ab'",
                     "path = home / '.claude-config'", "CARTRIDGE_RT:x"]:
            self.assertEqual(product_traces.line_hits(line), [], line)

    def test_cli_lists_hits_and_fails_then_passes_with_an_allow_list(self):
        self.write("Makefile", "test:\n\tpytest --cov-fail-under=$(GH_COVERAGE_DOMAIN)\n")
        self.write("src/accounts/model.py", '"""The account owner may close it."""\n')
        self.write("src/clean.py", "x = 1\n")
        code, out = self.run_cmd("Makefile", "src")
        self.assertEqual(code, 1)
        self.assertIn("FAIL Makefile:2: GH_:", out)
        self.assertIn("FAIL src/accounts/model.py:1: owner:", out)
        self.assertIn("2 hits in 2 of 3 product files", out)
        self.write(".claude/gh/traces-allow.txt",
                   "# product words\nsrc/accounts/* account owner\n")
        code, out = self.run_cmd("src")
        self.assertEqual(code, 0, out)
        self.assertIn("traces: PASS", out)

    def test_workflow_files_and_binaries_are_skipped(self):
        self.write(".claude/gh/commands.mk", "GH_MUTATION ?= 60\n")
        self.write("openspec/changes/pay/test-plan.md", "RT:common/x/y\n")
        self.write("docs/build/pay/red.log", "owner\n")
        self.write("openspec/adr/0001-stack.md", "# Stack\nWe chose PostgreSQL.\n")
        with open(os.path.join(self.root, "logo.png"), "wb") as f:
            f.write(b"\x89PNG\0 the owner")
        code, out = self.run_cmd()
        self.assertEqual(code, 0, out)
        self.assertIn("of 2 product files", out)  # the ADR and the image

    def test_adr_written_for_the_workflow_is_caught(self):
        self.write("openspec/adr/0002-lint.md",
                   "The owner approved an exception (G2b); see suppressions.txt.\n")
        code, out = self.run_cmd()
        self.assertEqual(code, 1)
        for word in ("owner", "G2a", "suppressions.txt"):
            self.assertIn(f": {word}:", out)

    @unittest.skipUnless(shutil.which("git"), "git not installed")
    def test_default_file_list_comes_from_git_and_honours_excludes(self):
        subprocess.run(["git", "init", "-q", self.root], check=True)
        self.write(".git/info/exclude", "notes/\n")
        self.write("notes/todo.md", "ask the owner\n")
        self.write("app.py", "OWNER = 'G2a'\n")
        code, out = self.run_cmd()
        self.assertEqual(code, 1)
        self.assertIn("FAIL app.py:1: G2a:", out)
        self.assertNotIn("notes/todo.md", out)


if __name__ == "__main__":
    unittest.main()
