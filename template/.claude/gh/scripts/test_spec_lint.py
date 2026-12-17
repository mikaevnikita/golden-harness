"""Tests for spec_lint.py. Run: python3 -I -m unittest discover -s scripts"""
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import spec_lint as sl  # noqa: E402

SPEC = """# Delta

## ADDED Requirements

### Requirement: Execute bulk payment
The system SHALL execute a bulk payment fast and with appropriate checks.

#### Scenario: Enough balance
Criterion: AC-1
- **GIVEN** a balance of 100
- **WHEN** the user pays 60
- **THEN** the payment is accepted
- **AND** the balance is 40

#### Scenario: Same input, other result
- **GIVEN** a balance of 100
- **WHEN** the user pays 60
- **THEN** the payment is rejected

#### Scenario: Different input
- **GIVEN** a balance of 10
- **WHEN** the user pays 60
- **THEN** the payment is rejected

### Requirement: Refund
The system SHALL refund the full amount.

#### Scenario: Same steps as above in another requirement
- **GIVEN** a balance of 100
- **WHEN** the user pays 60
- **THEN** the refund is issued
"""

SPEC_RU = """## ADDED Requirements

### Requirement: Show history
Система SHALL показывать историю быстро, с фильтрами по дате, сумме и т.д.

#### Scenario: Example
- **WHEN** пользователь открывает историю
- **THEN** видит последние 20 операций
"""


class SpecLintTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def spec(self, cap, text):
        path = os.path.join(self.root, "openspec/changes/add-pay/specs", cap, "spec.md")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def test_the_shipped_lists_load_for_both_languages(self):
        words = [w for w, _ in sl.load_words()]
        self.assertIn("fast*", words)
        self.assertIn("и т.д.", words)

    def test_vague_words_in_requirements_and_steps(self):
        self.spec("payments", SPEC)
        warnings = sl.lint(self.root, "add-pay")
        vague = [w for w in warnings if ": vague:" in w]
        self.assertEqual(len(vague), 1, warnings)
        self.assertIn("spec.md:6: vague: 'fast*', 'appropriate*' in execute-bulk-payment", vague[0])

    def test_same_given_when_with_another_then_is_a_contradiction(self):
        self.spec("payments", SPEC)
        found = [w for w in sl.lint(self.root, "add-pay") if "contradiction" in w]
        self.assertEqual(len(found), 1, found)
        self.assertIn("'Enough balance' and 'Same input, other result' of execute-bulk-payment",
                      found[0])

    def test_russian_words_match_with_their_endings(self):
        self.spec("history", SPEC_RU)
        warnings = sl.lint(self.root, "add-pay")
        self.assertEqual(len(warnings), 1, warnings)
        self.assertIn("'быстр*', 'и т.д.'", warnings[0])

    def test_word_boundaries_and_wildcards(self):
        words = [(w, rx) for w, rx in sl.load_words()]
        def hits(line):
            return [w for w, rx in words if rx.search(line)]
        self.assertEqual(hits("The breakfast is served at 8"), [])
        self.assertEqual(hits("a faster path"), ["fast*"])
        self.assertEqual(hits("cards and/or wallets"), ["and/or"])
        self.assertEqual(hits("cards and wallets"), [])

    def test_always_exits_zero_and_writes_the_log(self):
        self.spec("payments", SPEC)
        out = io.StringIO()
        with redirect_stdout(out):
            code = sl.main(["--change", "add-pay", "--root", self.root])
        self.assertEqual(code, 0)
        log = "openspec/changes/add-pay/notes/spec-lint.log"
        self.assertIn(f"spec lint: 2 warnings (log: {log})", out.getvalue())
        with open(os.path.join(self.root, log), encoding="utf-8") as f:
            self.assertEqual(len(f.read().splitlines()), 2)

    def test_no_specs_means_no_warnings(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(sl.main(["--change", "none", "--root", self.root]), 0)
        self.assertIn("spec lint: 0 warnings", out.getvalue())


if __name__ == "__main__":
    unittest.main()
