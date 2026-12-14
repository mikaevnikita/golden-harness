"""Tests for evidence_index.py. Run: python3 -I -m unittest discover -s .claude/gh/scripts -p 'test_*.py'"""
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import evidence_index  # noqa: E402


class EvidenceIndexTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.dir)

    def scenario(self, sid, verdict="pass", shots=True, console=(), network=(), axe=0,
                 steps=None):
        folder = os.path.join(self.dir, *sid.split("/"))
        os.makedirs(folder, exist_ok=True)
        steps = steps if steps is not None else [
            {"kind": "when", "text": "the user opens /orders", "screenshot": "01-when-opens.png"},
            {"kind": "then", "text": "the empty state shows", "screenshot": "02-then-empty.png"},
        ]
        if shots:
            for s in steps:
                with open(os.path.join(folder, s["screenshot"]), "wb") as f:
                    f.write(b"png")
        data = {"scenario": sid, "test": "a test", "verdict": verdict, "steps": steps,
                "console": list(console), "network": list(network),
                "axe": None if axe is None else {"violations": axe, "report": "axe.json"}}
        with open(os.path.join(folder, "evidence.json"), "w", encoding="utf-8") as f:
            json.dump(data, f)
        return folder

    def run_cmd(self, *args):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = evidence_index.main(list(args))
        return code, buf.getvalue()

    def test_clean_evidence_passes_the_check(self):
        self.scenario("orders/list-orders/empty-list")
        code, out = self.run_cmd("check", self.dir)
        self.assertEqual(code, 0, out)
        self.assertIn("evidence check: PASS (1 scenarios, 0 problems)", out)

    def test_unexpected_console_and_network_errors_fail_but_expected_ones_do_not(self):
        self.scenario("a/b/c", console=[
            {"level": "error", "text": "TypeError: x is undefined", "expected": ""},
            {"level": "error", "text": "404 favicon", "expected": "no favicon in tests"}],
            network=[{"method": "POST", "url": "/api/orders", "status": 500, "expected": ""},
                     {"method": "GET", "url": "/api/me", "status": 401,
                      "expected": "signed-out scenario"}])
        code, out = self.run_cmd("check", self.dir)
        self.assertEqual(code, 1)
        self.assertIn("FAIL a/b/c: unexpected console error: TypeError: x is undefined", out)
        self.assertIn("FAIL a/b/c: unexpected network error: POST /api/orders 500", out)
        self.assertNotIn("favicon", out)
        self.assertNotIn("/api/me", out)

    def test_missing_screenshot_axe_failed_verdict_and_missing_scenario_are_problems(self):
        self.scenario("a/b/c", shots=False, axe=2, verdict="fail")
        self.scenario("a/b/no-steps", steps=[])
        ids = os.path.join(self.dir, "ids.txt")
        with open(ids, "w", encoding="utf-8") as f:
            f.write("a/b/c\na/b/never-run\n")
        code, out = self.run_cmd("check", self.dir, "--ids", ids)
        self.assertEqual(code, 1)
        for line in ["a/b/c: step 1 screenshot 01-when-opens.png is missing",
                     "a/b/c: 2 axe violation(s)", "a/b/c: verdict fail",
                     "a/b/no-steps: no steps", "a/b/never-run: no evidence"]:
            self.assertIn(line, out)

    def test_unreadable_evidence_is_a_problem(self):
        folder = os.path.join(self.dir, "x", "y", "z")
        os.makedirs(folder)
        with open(os.path.join(folder, "evidence.json"), "w", encoding="utf-8") as f:
            f.write("{not json")
        code, out = self.run_cmd("check", self.dir)
        self.assertEqual(code, 1)
        self.assertIn("x/y/z/evidence.json is unreadable", out)

    def test_build_writes_a_table_with_links_and_problems(self):
        self.scenario("orders/list/empty")
        self.scenario("orders/list/error", console=[{"text": "boom", "expected": ""}], axe=None)
        code, out = self.run_cmd("build", self.dir)
        self.assertEqual(code, 0)
        with open(os.path.join(self.dir, "index.md"), encoding="utf-8") as f:
            text = f.read()
        self.assertIn("| scenario | step | screenshot | console | network | axe | verdict |",
                      text)
        self.assertIn("| orders/list/empty | 1. WHEN the user opens /orders | "
                      "[01-when-opens.png](orders/list/empty/01-when-opens.png) | clean | clean "
                      "| clean | pass |", text)
        self.assertIn("| | 2. THEN the empty state shows | "
                      "[02-then-empty.png](orders/list/empty/02-then-empty.png) | | | | |", text)
        self.assertIn("| **1 unexpected** | clean | not run |", text)
        self.assertIn("- orders/list/error: unexpected console error: boom", text)
        self.assertIn("2 scenarios, 1 problems", out)

    def test_build_to_another_folder_keeps_links_working(self):
        self.scenario("a/b/c")
        out_dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, out_dir)
        out = os.path.join(out_dir, "index.md")
        self.run_cmd("build", self.dir, "--out", out)
        with open(out, encoding="utf-8") as f:
            text = f.read()
        link = os.path.relpath(os.path.join(self.dir, "a", "b", "c", "01-when-opens.png"),
                               out_dir)
        self.assertIn(f"({link})", text)

    def test_key_puts_failed_steps_first_then_the_last_then_step(self):
        self.scenario("a/a/ok")
        self.scenario("a/b/bad", verdict="fail", steps=[
            {"kind": "when", "text": "submit", "screenshot": "01-when-submit.png",
             "status": "fail"},
            {"kind": "then", "text": "saved", "screenshot": "02-then-saved.png"}])
        self.scenario("a/c/ok2")
        code, out = self.run_cmd("key", self.dir, "--max", "2")
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines(), [
            os.path.join(self.dir, "a/b/bad", "01-when-submit.png"),
            os.path.join(self.dir, "a/a/ok", "02-then-empty.png")])

    def test_a_missing_folder_fails(self):
        code, out = self.run_cmd("build", os.path.join(self.dir, "nope"))
        self.assertEqual(code, 1)
        self.assertIn("is not a folder", out)


if __name__ == "__main__":
    unittest.main()
