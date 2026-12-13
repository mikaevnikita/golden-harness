"""Tests for security_check.py."""
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import security_check  # noqa: E402

GATES_PASS = "".join(f"| {g}. Gate | PASS | evidence |\n" for g in range(1, 7))
GATES_FAIL5 = GATES_PASS.replace("| 5. Gate | PASS", "| 5. Gate | FAIL")


def candidate(k, route="standard", verdict="FALSE POSITIVE — validated at api.py:10",
              gates=GATES_FAIL5, questions=None, extra=""):
    questions = questions or (7 if route == "standard" else 13)
    da = "".join(f"{q}. answer\n" for q in range(1, questions + 1))
    fp = "1. a\n1a. b\n" + "".join(f"{i}. item\n" for i in range(2, 14))
    neg = "### Negative PoC\nnormal input never reaches it\n\n" if route == "deep" else ""
    return (f"## C-{k}: title\nRoute: {route}\nVerdict: {verdict}\n{extra}\n"
            "### Claim\nclaim\n\n### Data flow\nflow\n\n### Exploitability\nx\n\n"
            "### Impact\ni\n\n### PoC\np\n\n" + neg +
            f"### Devil's advocate\n{da}\n### Gates\n| Gate | Result | Evidence |\n|---|---|---|\n"
            f"{gates}\n### False-positive checklist\n{fp}\n")


def report(cands, depth="standard", counts=None):
    tp = sum("Verdict: TRUE" in c for c in cands)
    counts = counts or (tp, len(cands) - tp)
    return (f"# Security report\n\nDepth: {depth}\n\n## Scope and coverage\nsrc/\n\n"
            + "".join(cands) + "## Exploit chains\nnone\n\n## Verdict\n"
            f"Counts: {counts[0]} TRUE POSITIVE, {counts[1]} FALSE POSITIVE\n")


TP = dict(verdict="TRUE POSITIVE — missing authz on DELETE /orders", gates=GATES_PASS,
          extra="Severity: high\nLocation: src/api.py:42\nFix: check the owner\n")


class SecurityCheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.folder = os.path.join(self.root, "docs", "build", "ch")
        os.makedirs(self.folder)
        self.packs("@rules/common/security-baseline.md\n")

    def tearDown(self):
        self.tmp.cleanup()

    def packs(self, lines):
        os.makedirs(os.path.join(self.root, ".claude", "gh"), exist_ok=True)
        with open(os.path.join(self.root, ".claude/gh/PROJECT.md"), "w") as f:
            f.write("## Rule packs\n\n" + lines)

    def write(self, n, text, ids=("C-1", "C-2")):
        with open(os.path.join(self.folder, f"security-candidates-{n}.md"), "w") as f:
            f.write("".join(f"{i}: something\n" for i in ids))
        with open(os.path.join(self.folder, f"security-{n}.md"), "w") as f:
            f.write(text)

    def run_check(self, *extra):
        out = io.StringIO()
        with redirect_stdout(out):
            code = security_check.main(["report", "--change", "ch", "--root", self.root, *extra])
        return code, out.getvalue()

    def test_complete_report_passes(self):
        self.write(1, report([candidate(1), candidate(2, **TP)]))
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        self.assertIn("1 true positive, 1 false positive", out)

    def test_latest_round_is_checked(self):
        self.write(1, report([candidate(1), candidate(2, **TP)]))
        self.write(2, "Depth: standard\n")
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("security-2.md: section `## Scope and coverage`", out)

    def test_missing_candidate_fails(self):
        self.write(1, report([candidate(1)]))
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("C-2: in the candidates file but not in the report", out)

    def test_missing_part_and_answers_fail(self):
        broken = candidate(1, questions=5).replace("### Impact\ni\n\n", "")
        self.write(1, report([broken, candidate(2, **TP)]))
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("C-1: section `### Impact` is missing", out)
        self.assertIn("lacks answers [6, 7]", out)

    def test_verdict_must_agree_with_gates(self):
        wrong = dict(TP, gates=GATES_FAIL5)
        self.write(1, report([candidate(1), candidate(2, **wrong)]))
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("the verdict and the gates disagree", out)

    def test_true_positive_needs_severity_location_fix(self):
        bare = dict(TP, extra="")
        self.write(1, report([candidate(1), candidate(2, **bare)]))
        code, out = self.run_check()
        self.assertEqual(code, 1)
        for name in ("Severity", "Location", "Fix"):
            self.assertIn(f"needs `{name}:`", out)

    def test_counts_must_match(self):
        self.write(1, report([candidate(1), candidate(2, **TP)], counts=(0, 2)))
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("Counts say 0/2", out)

    def test_fintech_pack_requires_deep(self):
        self.packs("@rules/domain/fintech/money-ledger.md\n")
        self.write(1, report([candidate(1), candidate(2, **TP)]))
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("Depth must be deep", out)
        self.write(1, report([candidate(1, route="deep"), candidate(2, route="deep", **TP)],
                             depth="deep"))
        code, out = self.run_check()
        self.assertEqual(code, 0, out)

    def test_deep_route_needs_13_answers_and_negative_poc(self):
        deep = candidate(1, route="deep", questions=7).replace("### Negative PoC", "### Other")
        self.write(1, report([deep, candidate(2, **TP)]))
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("`### Negative PoC` is missing", out)
        self.assertIn("lacks answers [8, 9, 10, 11, 12, 13]", out)

    def test_no_candidates_is_fine(self):
        self.write(1, report([]), ids=())
        code, out = self.run_check()
        self.assertEqual(code, 0, out)

    def test_enabled_kits_must_be_known_and_covered(self):
        os.makedirs(os.path.join(self.root, ".claude", "gh"), exist_ok=True)
        with open(os.path.join(self.root, ".claude", "gh", "security-kits.md"), "w") as f:
            f.write("# Kits\n\n## `baseline`\ntext\n\n## `web-api`\ntext\n")
        self.packs("@rules/common/security-baseline.md\n\n## Security kits\n\n"
                   "- `web-api` — owner, 2026-12-13\n- `nope` — owner\n")
        self.write(1, report([candidate(1), candidate(2, **TP)]))
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("kit `nope` (.claude/gh/PROJECT.md -> Security kits) is not in", out)
        self.assertIn("does not name the enabled kit `web-api`", out)
        self.packs("## Security kits\n\n- `web-api` — owner\n")
        self.write(1, report([candidate(1), candidate(2, **TP)]).replace(
            "## Scope and coverage\nsrc/", "## Scope and coverage\nsrc/, kits: baseline, web-api"))
        code, out = self.run_check()
        self.assertEqual(code, 0, out)

    def test_no_report_fails(self):
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("no security-<n>.md", out)


if __name__ == "__main__":
    unittest.main()
