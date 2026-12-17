"""Tests for review_check.py."""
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
import review_check  # noqa: E402

CODE = "def pay(total, limit):\n    if total < limit:\n        return True\n    return False\n"


def finding(fid, sev="must-fix", loc="src/pay.py:2", quote="`if total < limit:`", extra="",
            why="the limit itself is allowed", fix="use <=", owner="implementer"):
    lines = [f"## {fid}: limit check", f"Severity: {sev}"]
    for name, value in (("Location", loc), ("Quote", quote), ("Why", why), ("Fix", fix),
                        ("Owner", owner)):
        if value is not None:
            lines.append(f"{name}: {value}")
    return "\n".join(lines) + "\n" + extra + "\n"


class ReviewCheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.folder = os.path.join(self.root, "docs", "build", "ch")
        os.makedirs(self.folder)
        os.makedirs(os.path.join(self.root, "src"))
        self.put("src/pay.py", CODE)

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, rel, text):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)

    def review(self, verdict, *findings, name="review-1.md"):
        self.put(f"docs/build/ch/{name}", verdict + "\n\n" + "".join(findings))

    def run_cmd(self, *argv):
        out = io.StringIO()
        with redirect_stdout(out):
            code = review_check.main(["--root", self.root, *argv])
        return code, out.getvalue()

    def report(self, base=""):
        return self.run_cmd("report", "--change", "ch", "--base", base)

    def ledger(self):
        with open(os.path.join(self.folder, "review-ledger.jsonl")) as f:
            return {r["id"]: r for r in map(json.loads, f)}

    def test_quote_found_at_its_line_proves_the_must_fix(self):
        self.review("1 must-fix", finding("F-1"))
        code, out = self.report()
        self.assertEqual(code, 0, out)
        self.assertIn("must-fix  F-1  src/pay.py:2", out)
        row = self.ledger()["F-1"]
        self.assertTrue(row["proven"])
        self.assertEqual(row["outcome"], "open")

    def test_line_numbers_may_drift_by_three(self):
        self.review("1 must-fix", finding("F-1", loc="src/pay.py:5"))
        self.assertTrue(self.ledger_after_report()["F-1"]["proven"])

    def ledger_after_report(self):
        self.report()
        return self.ledger()

    def test_quote_not_in_the_file_is_unproven_and_listed(self):
        self.review("1 must-fix", finding("F-1", quote="`if total <= limit:`"))
        code, out = self.report()
        self.assertEqual(code, 0, out)
        self.assertIn("unproven  F-1", out)
        self.assertIn("does not block", out)
        row = self.ledger()["F-1"]
        self.assertFalse(row["proven"])
        self.assertEqual(row["outcome"], "unproven")

    def test_quote_far_from_its_line_is_unproven(self):
        self.put("src/pay.py", CODE + "\n" * 20 + "x = 1\n")
        self.review("1 must-fix", finding("F-1", loc="src/pay.py:20"))
        self.assertEqual(self.ledger_after_report()["F-1"]["outcome"], "unproven")

    def test_missing_quote_why_or_location_is_unproven(self):
        self.review("3 must-fix", finding("F-1", quote=None), finding("F-2", why=None),
                    finding("F-3", loc=None))
        rows = self.ledger_after_report()
        self.assertEqual(rows["F-1"]["reason"], "no Quote")
        self.assertEqual(rows["F-2"]["reason"], "no Why")
        self.assertIn("Location", rows["F-3"]["reason"])

    def test_too_short_quote_is_unproven(self):
        self.review("1 must-fix", finding("F-1", quote="`if`"))
        self.assertIn("shorter", self.ledger_after_report()["F-1"]["reason"])

    def test_missing_file_is_unproven(self):
        self.review("1 must-fix", finding("F-1", loc="src/nope.py:2"))
        self.assertIn("not found", self.ledger_after_report()["F-1"]["reason"])

    def test_unproven_should_stays_open_and_never_blocks(self):
        self.review("clean", finding("F-1", sev="should", quote="`nothing like it here`"))
        code, out = self.report()
        self.assertEqual(code, 0, out)
        row = self.ledger()["F-1"]
        self.assertEqual((row["blocking"], row["proven"], row["outcome"]), (False, False, "open"))

    def test_verdict_count_must_match_the_must_fix_blocks(self):
        self.review("2 must-fix", finding("F-1"))
        code, out = self.report()
        self.assertEqual(code, 1)
        self.assertIn("line 1 says 2 must-fix", out)

    def test_bad_verdict_line_bad_severity_and_duplicate_ids_fail(self):
        self.review("looks fine", finding("F-1", sev="blocker"), finding("F-2"), finding("F-2"))
        code, out = self.report()
        self.assertEqual(code, 1)
        self.assertIn("line 1 is not", out)
        self.assertIn("F-1 has no Severity", out)
        self.assertIn("F-2 appears twice", out)

    def test_pre_existing_section_never_blocks_and_is_counted(self):
        pre = ("\n## Pre-existing\n\n<!-- - `x.py:1` a comment is not an item -->\n"
               "- `src/pay.py:4` — `return False` hides a failed charge; follow-up: log it\n"
               "- `src/old.py:9` — the date is parsed in local time; follow-up: parse as UTC\n")
        self.review("1 must-fix", finding("F-1"), pre)
        code, out = self.report()
        self.assertEqual(code, 0, out)
        self.assertIn("1 finding(s), 1 blocking", out)
        self.assertIn("2 pre-existing in the base (not blocking)", out)
        self.assertEqual(set(self.ledger()), {"F-1"})
        _, out = self.run_cmd("summary", "--change", "ch")
        self.assertIn("; 2 pre-existing defect(s) in the base, not this change's", out)

    def test_a_finding_block_under_pre_existing_fails(self):
        self.review("1 must-fix", "## Pre-existing\n\n", finding("F-1"))
        code, out = self.report()
        self.assertEqual(code, 1)
        self.assertIn("F-1 is under `## Pre-existing`", out)
        self.assertIn("line 1 says 1 must-fix, the report has 0", out)

    def test_no_review_report_fails(self):
        code, out = self.report()
        self.assertEqual(code, 1)
        self.assertIn("no review-<n>.md", out)

    def test_ui_finding_is_proven_by_an_existing_screenshot(self):
        self.put("docs/build/ch/ui-review-1/cart-error-s.png", "png")
        self.review("1 must-fix",
                    finding("U-1", loc=None, quote=None,
                            extra="Screenshot: docs/build/ch/ui-review-1/cart-error-s.png\n"),
                    name="ui-review-1.md")
        self.review("2 must-fix", finding("F-1"),
                    finding("F-2", loc=None, quote=None, extra="Screenshot: x.png\n"))
        rows = self.ledger_after_report()
        self.assertTrue(rows["U-1"]["proven"])
        self.assertEqual(rows["U-1"]["source"], "ui-reviewer")
        self.assertFalse(rows["F-2"]["proven"])  # a screenshot proves only ui findings

    def test_auditor_candidates_are_checked_without_a_verdict_line(self):
        self.review("clean")
        self.put("docs/build/ch/security-auditor-1.md",
                 "# Audit\n\n## Compliance\n| rule | ok |\n\n"
                 + finding("A-1", sev="high", owner=None)
                 + finding("A-2", sev="medium", owner=None, quote="`os.system(cmd)`"))
        code, out = self.report()
        self.assertEqual(code, 0, out)
        rows = self.ledger()
        self.assertEqual(rows["A-1"]["outcome"], "open")
        self.assertEqual(rows["A-2"]["outcome"], "unproven")

    def test_confidence_is_optional_and_recorded(self):
        self.review("2 must-fix", finding("F-1", extra="Confidence: Medium\n"),
                    finding("F-2", extra="**Confidence:** `high`\n"),
                    finding("F-3", sev="nit"))
        code, out = self.report()
        self.assertEqual(code, 0, out)
        rows = self.ledger()
        self.assertEqual(rows["F-1"]["confidence"], "medium")
        self.assertEqual(rows["F-2"]["confidence"], "high")
        self.assertEqual(rows["F-3"]["confidence"], "")  # reports before 3.3 have none

    def test_bad_confidence_fails(self):
        self.review("1 must-fix", finding("F-1", extra="Confidence: sure\n"))
        code, out = self.report()
        self.assertEqual(code, 1)
        self.assertIn("F-1 has Confidence 'sure'", out)

    def test_auditor_low_low_candidate_is_kept_but_does_not_block(self):
        self.review("clean")
        self.put("docs/build/ch/security-auditor-1.md",
                 finding("A-1", sev="low", owner=None, extra="Confidence: low\n")
                 + finding("A-2", sev="low", owner=None, extra="Confidence: medium\n"))
        code, out = self.report()
        self.assertEqual(code, 0, out)
        rows = self.ledger()
        self.assertFalse(rows["A-1"]["blocking"])
        self.assertTrue(rows["A-2"]["blocking"])
        self.assertNotIn("A-1", out)
        self.assertIn("must-fix  A-2", out)

    def test_outcomes_survive_a_new_report_run(self):
        self.review("1 must-fix", finding("F-1"))
        self.report()
        code, out = self.run_cmd("outcome", "--change", "ch", "F-1", "fixed", "--note", "R-1")
        self.assertEqual(code, 0, out)
        self.report()
        row = self.ledger()["F-1"]
        self.assertEqual((row["outcome"], row["note"]), ("fixed", "R-1"))

    def test_outcome_of_an_id_in_two_reports_needs_the_report(self):
        self.review("1 must-fix", finding("F-1"))
        self.review("1 must-fix", finding("F-1"), name="review-2.md")
        self.report()
        code, out = self.run_cmd("outcome", "--change", "ch", "F-1", "rejected")
        self.assertEqual(code, 1)
        self.assertIn("--report", out)
        code, _ = self.run_cmd("outcome", "--change", "ch", "F-1", "rejected",
                               "--report", "review-2.md")
        self.assertEqual(code, 0)

    def test_outcome_of_an_unknown_id_fails(self):
        self.review("clean")
        self.report()
        self.assertEqual(self.run_cmd("outcome", "--change", "ch", "F-9", "fixed")[0], 1)

    def test_summary_line_counts_outcomes_and_names_the_veto(self):
        self.review("3 must-fix", finding("F-1"), finding("F-2"), finding("F-3", quote="`nope nope`"),
                    finding("F-4", sev="nit"))
        self.report()
        self.run_cmd("outcome", "--change", "ch", "F-1", "fixed")
        self.run_cmd("outcome", "--change", "ch", "F-4", "wontfix")
        _, out = self.run_cmd("summary", "--change", "ch")
        self.assertEqual(out.strip(), "review: 4 findings, 1 fixed, 0 rejected, 1 unproven, "
                                      "1 wontfix, 1 open; 1 proven must-fix still open (veto)")

    def test_summary_without_a_ledger(self):
        _, out = self.run_cmd("summary", "--change", "ch")
        self.assertEqual(out.strip(), "review: no findings recorded")


@unittest.skipIf(shutil.which("git") is None, "no git")
class DiffEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.git("init", "-q")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "user.name", "t")
        self.write("src/pay.py", CODE + "def old():\n    return legacy_value()\n")
        self.write("src/other.py", "def other():\n    return 1\n")
        self.git("add", ".")
        self.git("commit", "-qm", "base")
        self.base = self.git("rev-parse", "HEAD").strip()
        self.write("src/pay.py", CODE)
        os.makedirs(os.path.join(self.root, "docs", "build", "ch"))

    def tearDown(self):
        shutil.rmtree(self.root)

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True,
                              text=True).stdout

    def write(self, rel, text):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)

    def test_quote_of_a_removed_line_is_proven_by_the_diff(self):
        self.write("docs/build/ch/review-1.md", "1 must-fix\n\n"
                   + finding("F-1", loc="src/pay.py:6", quote="`return legacy_value()`"))
        out = io.StringIO()
        with redirect_stdout(out):
            code = review_check.main(["--root", self.root, "report", "--change", "ch",
                                      "--base", self.base])
        self.assertEqual(code, 0, out.getvalue())
        self.assertIn("must-fix  F-1", out.getvalue())

    def report_with_pre_existing(self, item):
        self.write("docs/build/ch/review-1.md", "clean\n\n## Pre-existing\n\n" + item + "\n")
        out = io.StringIO()
        with redirect_stdout(out):
            code = review_check.main(["--root", self.root, "report", "--change", "ch",
                                      "--base", self.base])
        return code, out.getvalue()

    def test_pre_existing_item_on_a_changed_line_fails(self):
        self.write("src/pay.py", CODE.replace("total < limit", "total <= limit"))
        code, out = self.report_with_pre_existing(
            "- `src/pay.py:2` — the limit is off by one; follow-up: fix it")
        self.assertEqual(code, 1, out)
        self.assertIn("Pre-existing item `src/pay.py:2` is in this change", out)
        self.assertIn("it must be a finding", out)

    def test_pre_existing_item_on_an_untouched_line_passes(self):
        self.write("src/pay.py", CODE.replace("total < limit", "total <= limit"))
        code, out = self.report_with_pre_existing(
            "- `src/pay.py:4` — `return False` hides a failed charge; follow-up: log it")
        self.assertEqual(code, 0, out)
        self.assertIn("1 pre-existing in the base", out)

    def test_pre_existing_item_in_an_untouched_file_passes(self):
        code, out = self.report_with_pre_existing(
            "- `src/other.py:2` — returns a magic number; follow-up: name it")
        self.assertEqual(code, 0, out)

    def test_pre_existing_item_naming_a_new_file_without_a_line_fails(self):
        self.write("src/new.py", "def new():\n    return 2\n")
        self.git("add", "src/new.py")
        code, out = self.report_with_pre_existing("- `src/new.py` — no docstring; follow-up: add")
        self.assertEqual(code, 1, out)
        self.assertIn("Pre-existing item `src/new.py` is in this change", out)

    def test_diff_lines_number_removed_lines_by_the_old_file(self):
        diff = "@@ -5,2 +5,1 @@\n keep\n-gone\n+new\n"
        self.assertEqual(review_check.diff_lines(diff), [(5, "keep"), (6, "gone"), (6, "new")])
        self.assertEqual(review_check.diff_lines(diff, sign="+"), [(6, "new")])


if __name__ == "__main__":
    unittest.main()
