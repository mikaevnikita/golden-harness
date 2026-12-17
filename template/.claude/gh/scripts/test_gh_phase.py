"""Tests for gh_phase.py. Run: python3 -I -m unittest discover -s .claude/gh/scripts -p 'test_*.py'"""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
import unittest.mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gh_phase  # noqa: E402

CH = "add-payments"
C = f"openspec/changes/{CH}"
CONTRACT_SETUP = ("## Why\nx\n\n## Lane\n\nmedium - new API\n\n## Setup\n\n| Key | Value | Why |\n"
                  "|---|---|---|\n| review.contract | yes | a new public API |\n")


class PhaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.realpath(self.tmp.name)
        self.write(".claude/phase", "build:green\n")
        self.write(".claude/change", CH + "\n")
        self.env = unittest.mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": self.root})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def write(self, name, text):
        gh_phase.write_text(self.root, name, text)

    def read(self, name):
        try:
            with open(os.path.join(self.root, name), encoding="utf-8") as f:
                return f.read()
        except FileNotFoundError:
            return None

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = gh_phase.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_backward_means_into_a_document_stage(self):
        self.assertTrue(gh_phase.is_backward("build:green", "design"))
        self.assertTrue(gh_phase.is_backward("verify", "shape"))
        self.assertTrue(gh_phase.is_backward("release", "design:plan"))
        self.assertFalse(gh_phase.is_backward("design", "shape"))
        self.assertFalse(gh_phase.is_backward("design:plan", "design"))
        self.assertFalse(gh_phase.is_backward("verify", "build:red"))
        self.assertFalse(gh_phase.is_backward("build:green", "build:scaffold"))
        self.assertFalse(gh_phase.is_backward("release", "idle"))
        self.assertFalse(gh_phase.is_backward("idle", "shape"))
        self.assertFalse(gh_phase.is_backward("", "design"))

    def test_amend_design_opens_logs_and_returns(self):
        code, out, _ = self.run_cli("amend", "design", "--files", f"{C}/design.md",
                                    os.path.join(self.root, "openspec/adr/0007-sim.md"),
                                    ".claude/gh/suppressions.txt", "--reason", "ruff S311 in sim/")
        self.assertEqual(code, 0)
        self.assertEqual(self.read(".claude/phase"), "build:amend\n")
        window = gh_phase.read_window(self.root)
        self.assertEqual(window["from"], "build:green")
        self.assertEqual(window["files"], [f"{C}/design.md", "openspec/adr/0007-sim.md",
                                           ".claude/gh/suppressions.txt"])
        self.assertRegex(self.read(f"{C}/notes/rulings.md"),
                         r"^R1: \d{4}-\d\d-\d\d build:green — amend design: .*— ruff S311 in sim/\n$")
        code, out, _ = self.run_cli("amend", "done")
        self.assertEqual(code, 0)
        self.assertIn("plan-checker", out)
        self.assertEqual(self.read(".claude/phase"), "build:green\n")
        self.assertIsNone(self.read(".claude/amend"))
        entries = gh_phase.log_entries(self.read(".claude/phase-log"))
        self.assertEqual([(e["from"], e["to"]) for e in entries],
                         [("build:green", "build:amend"), ("build:amend", "build:green")])

    def test_scaffold_waits_for_the_contract_review_when_the_setup_chose_it(self):
        self.write(".claude/phase", "design:plan\n")
        self.write(f"{C}/plan.md", "# Plan\n\n## Status\nStatus: accepted by owner, 2026-12-01, plan review\n")
        self.write(f"{C}/proposal.md", CONTRACT_SETUP)
        code, _, err = self.run_cli("set", "build:scaffold")
        self.assertEqual(code, 1)
        self.assertIn("contract-review.md is missing", err)
        self.write(f"{C}/contract-review.md", "# Contract\n")
        code, _, err = self.run_cli("set", "build:scaffold")
        self.assertEqual(code, 1)
        self.assertIn("contract review` line", err)
        self.assertEqual(self.read(".claude/phase"), "design:plan\n")
        self.write(f"{C}/plan.md", "## Status\nStatus: accepted by owner, 2026-12-01, plan review\n"
                   "Status: accepted by owner, 2026-12-02, contract review\n")
        self.assertEqual(self.run_cli("set", "build:scaffold")[0], 0)
        self.assertEqual(self.read(".claude/phase"), "build:scaffold\n")

    def test_scaffold_needs_no_contract_review_when_the_setup_left_it_off(self):
        self.write(".claude/phase", "design:plan\n")
        self.write(f"{C}/proposal.md", CONTRACT_SETUP.replace("| review.contract | yes", "| review.contract | no"))
        self.assertIsNone(gh_phase.contract_review_missing(self.root, CH, "design:plan", "build:scaffold"))
        self.assertEqual(self.run_cli("set", "build:scaffold")[0], 0)

    def test_rulings_keep_their_numbering(self):
        self.write(f"{C}/notes/rulings.md", "R1: x\nR4: y")
        self.assertEqual(self.run_cli("amend", "spec", "--files", f"{C}/specs/pay/spec.md",
                                      "--reason", "422 vs 409")[0], 0)
        self.assertIn("\nR5: ", self.read(f"{C}/notes/rulings.md"))
        code, out, _ = self.run_cli("amend", "done")
        self.assertNotIn("plan-checker", out)

    def test_amend_refusals(self):
        cases = [
            (("amend", "design", "--files", "src/app.py", "--reason", "x"), "cannot be opened"),
            (("amend", "spec", "--files", f"{C}/design.md", "--reason", "x"), "cannot be opened"),
            (("amend", "design", "--files", "../outside.md", "--reason", "x"), "cannot be opened"),
            (("amend", "design", "--files", f"{C}/design.md"), "--reason"),
            (("amend", "design", "--reason", "x"), "--files"),
            (("amend", "done"), "no amend window"),
        ]
        for argv, message in cases:
            with self.subTest(argv=argv):
                code, _, err = self.run_cli(*argv)
                self.assertEqual(code, 1)
                self.assertIn(message, err)
        self.assertEqual(self.read(".claude/phase"), "build:green\n")
        for phase in ("design", "verify", "build:amend"):
            self.write(".claude/phase", phase + "\n")
            code, _, err = self.run_cli("amend", "design", "--files", f"{C}/design.md",
                                        "--reason", "x")
            self.assertEqual(code, 1)
            self.assertIn("only from a build stage", err)

    def test_set_needs_the_owners_reason_to_go_back(self):
        code, _, err = self.run_cli("set", "design")
        self.assertEqual(code, 1)
        self.assertIn("--reason", err)
        self.assertEqual(self.run_cli("set", "design", "--reason", "owner: new column")[0], 0)
        self.assertEqual(self.read(".claude/phase"), "design\n")
        self.assertIn("stage back to design (owner) — owner: new column",
                      self.read(f"{C}/notes/rulings.md"))
        self.assertEqual(self.run_cli("set", "design:plan")[0], 0)
        self.assertEqual(self.run_cli("set", "build:amend")[0], 1)
        self.assertEqual(self.run_cli("set", "prd")[0], 1)
        self.assertEqual(self.run_cli("get")[1], "design:plan\n")

    def test_corrupt_window_is_no_window(self):
        self.write(".claude/amend", "not json")
        self.assertIsNone(gh_phase.read_window(self.root))
        self.assertEqual(gh_phase.log_entries('{"to": "x"}\nbroken\n[1]\n'), [{"to": "x"}])


if __name__ == "__main__":
    unittest.main()
