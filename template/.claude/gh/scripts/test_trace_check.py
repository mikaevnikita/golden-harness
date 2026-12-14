"""Tests for trace_check.py. Run: python3 -I -m unittest discover -s scripts -p 'test_*.py'"""
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trace_check  # noqa: E402

LIVING = """# pay Specification

## Requirements

### Requirement: Transfer money
The system SHALL move money.

#### Scenario: Valid transfer
- **WHEN** a valid transfer
- **THEN** balances change

#### Scenario: Old behaviour
- **WHEN** x
- **THEN** y
"""

DELTA = """## ADDED Requirements

### Requirement: Refund a payment
The system SHALL refund.

#### Scenario: Full refund
- **WHEN** a refund
- **THEN** money returns

## MODIFIED Requirements

### Requirement: Transfer money
The system SHALL move money atomically.

#### Scenario: Valid transfer
- **WHEN** a valid transfer
- **THEN** balances change in one transaction

## REMOVED Requirements

### Requirement: Legacy export
**Reason**: unused
"""

PLAN = """## Tests

| Scenario ID | Level | What | Why |
|---|---|---|---|
| `pay/refund-a-payment/full-refund` | domain | | |
| `pay/transfer-money/valid-transfer` | integration | | |

## Quality decisions

| Key | Value | Why |
|---|---|---|
| process.tdd_cycle | task | |
| tests.scope | domain | |
| tests.coverage_domain | 100 | |
| tests.coverage_other | 0 | |
| tests.mutation | 60 | |
| tests.integration | yes | |
| stages.security | yes | money |
| stages.autotests | yes | api |
| stages.load | no | no NFR |
"""

TASKS = """- [ ] 1.1 refund — scenarios: `pay/refund-a-payment/full-refund`
  Demo: a refund returns the money
- [ ] 1.2 transfer — scenarios: `pay/transfer-money/valid-transfer`
  Demo: a transfer moves the money
"""


class TraceCheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.write("openspec/specs/pay/spec.md", LIVING)
        self.write("openspec/changes/ch/specs/pay/spec.md", DELTA)
        self.write("openspec/changes/ch/test-plan.md", PLAN)
        self.write("openspec/changes/ch/tasks.md", TASKS)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, text):
        path = os.path.join(self.root, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def run_cmd(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = trace_check.main([*args, "--change", "ch", "--root", self.root])
        return code, out.getvalue()

    def test_delta_ids_are_added_and_modified_only(self):
        code, out = self.run_cmd("ids")
        self.assertEqual(code, 0)
        self.assertEqual(out.split(), ["pay/refund-a-payment/full-refund",
                                       "pay/transfer-money/valid-transfer"])

    def test_plan_passes_when_every_scenario_is_planned_and_tasked(self):
        code, out = self.run_cmd("plan")
        self.assertEqual(code, 0, out)

    def test_plan_fails_on_missing_row_task_and_unknown_id(self):
        self.write("openspec/changes/ch/test-plan.md",
                   PLAN.replace("pay/transfer-money/valid-transfer", "pay/transfer-money/typo"))
        self.write("openspec/changes/ch/tasks.md", "- [ ] 1.1 x — docs/adr/0001-x.md Demo: y\n")
        code, out = self.run_cmd("plan")
        self.assertEqual(code, 1)
        self.assertIn("valid-transfer has no row in test-plan.md", out)
        self.assertIn("full-refund is not cited by any task", out)
        self.assertIn("cites unknown scenario pay/transfer-money/typo", out)
        self.assertNotIn("docs/adr", out)

    def test_tests_pass_when_every_scenario_has_a_test(self):
        self.write("tests/test_pay.py", '@scenario("pay/refund-a-payment/full-refund")\n'
                                        '@scenario("pay/transfer-money/old-behaviour")\n')
        self.write("autotests/test_api.py", 'ID = "pay/transfer-money/valid-transfer"\n'
                                            'P = "src/domain/order"\n')
        code, out = self.run_cmd("tests")
        self.assertEqual(code, 0, out)

    def test_tests_fail_on_missing_unknown_and_removed(self):
        self.write("tests/test_pay.py", 'a = "pay/refund-a-payment/full-refund"\n'
                                        'b = "pay/refund-a-payment/partial"\n'
                                        'c = "pay/legacy-export/csv"\n')
        code, out = self.run_cmd("tests")
        self.assertEqual(code, 1)
        self.assertIn("valid-transfer has no test", out)
        self.assertIn("unknown scenario ID pay/refund-a-payment/partial", out)
        self.assertIn("tests removed scenario pay/legacy-export/csv", out)

    def test_stages_reads_approved_rows(self):
        code, out = self.run_cmd("stages")
        self.assertEqual((code, out.strip()), (0, "security autotests"))

    def test_stages_without_test_plan_are_the_project_defaults(self):
        os.remove(os.path.join(self.root, "openspec/changes/ch/test-plan.md"))
        self.assertEqual(self.run_cmd("stages")[1].strip(), "security autotests")

    def test_change_without_specs_passes(self):
        os.remove(os.path.join(self.root, "openspec/changes/ch/specs/pay/spec.md"))
        self.assertEqual(self.run_cmd("tests")[0], 0)

    def test_ignores_files_next_to_capability_dirs(self):
        self.write("openspec/specs/.gitkeep", "")
        self.assertEqual(self.run_cmd("plan")[0], 0)

    def test_russian_names_are_transliterated(self):
        self.write("openspec/changes/ch/specs/wallet/spec.md",
                   "## ADDED Requirements\n\n### Requirement: Перевод денег\n"
                   "Система SHALL переводить деньги.\n\n#### Scenario: Перевод отклонён\n"
                   "- **WHEN** x\n- **THEN** y\n")
        code, out = self.run_cmd("ids")
        self.assertEqual(code, 0)
        self.assertIn("wallet/perevod-deneg/perevod-otklonen", out.split())

    def test_name_without_ascii_slug_fails(self):
        self.write("openspec/changes/ch/specs/wallet/spec.md",
                   "## ADDED Requirements\n\n### Requirement: Transfer\nThe system SHALL x.\n\n"
                   "#### Scenario: 転送\n- **WHEN** x\n- **THEN** y\n")
        sys.stderr, saved = io.StringIO(), sys.stderr
        try:
            self.assertEqual(self.run_cmd("ids")[0], 1)
        finally:
            sys.stderr = saved
        code, out = self.run_cmd("plan")
        self.assertEqual(code, 1)
        self.assertIn("scenario '転送' has no ASCII slug", out)

    def test_test_globs_from_paths_ini_find_go_tests_next_to_code(self):
        self.write(".claude/gh/paths.ini", "[paths]\ntests =\n    *_test.go\n"
                                           "autotests =\n    autotests/*\n")
        self.write("internal/pay/pay_test.go", '// "pay/refund-a-payment/full-refund"\n')
        self.write("autotests/api_test.go", '// "pay/transfer-money/valid-transfer"\n')
        self.write("tests/ignored.py", '"pay/refund-a-payment/unknown"\n')
        code, out = self.run_cmd("tests")
        self.assertEqual(code, 0, out)

    def test_finds_ids_in_tests_of_every_profile_language(self):
        files = {"web/src/Pay.test.tsx": "it('refunds [pay/refund-a-payment/full-refund]')",
                 "Assets/Tests/PayTests.cs": '// scenario: pay/refund-a-payment/full-refund',
                 "contracts/test/Pay.t.sol": '/// scenario: pay/refund-a-payment/full-refund',
                 "ios/Tests/PayTests.swift": '// scenario: pay/refund-a-payment/full-refund',
                 "app/test/pay_test.dart": "// scenario: pay/refund-a-payment/full-refund",
                 "tests/PayTest.php": "// scenario: pay/refund-a-payment/full-refund",
                 "tests/pay.rs": "// scenario: pay/refund-a-payment/full-refund"}
        for rel, line in files.items():
            with self.subTest(rel=rel):
                self.write(".claude/gh/paths.ini", f"[paths]\ntests =\n    {rel}\n"
                                                   "autotests =\n    autotests/*\n")
                self.write(rel, line + "\n")
                self.write("autotests/api_test.go", '// "pay/transfer-money/valid-transfer"\n')
                code, out = self.run_cmd("tests")
                self.assertEqual(code, 0, out)

    def test_plan_fails_on_task_without_demo_but_not_on_follow_ups(self):
        self.write("openspec/changes/ch/tasks.md", TASKS + "- [ ] 1.3 docs only\n"
                   "## Review\n- [ ] R-1 fix naming\n")
        code, out = self.run_cmd("plan")
        self.assertEqual(code, 1)
        self.assertIn("task 1.3 has no `Demo:` line", out)
        self.assertNotIn("R-1", out)

    def test_plan_fails_on_missing_or_incomplete_quality_decisions(self):
        self.write("openspec/changes/ch/test-plan.md",
                   PLAN.replace("| stages.load | no | no NFR |\n", ""))
        code, out = self.run_cmd("plan")
        self.assertEqual(code, 1)
        self.assertIn("stages.load is missing", out)
        os.remove(os.path.join(self.root, "openspec/changes/ch/test-plan.md"))
        self.assertIn("test-plan.md is missing", self.run_cmd("plan")[1])

    def test_stages_follow_the_quality_decisions(self):
        self.write("openspec/changes/ch/test-plan.md",
                   PLAN.replace("| stages.load | no |", "| stages.load | yes |")
                   .replace("| stages.security | yes |", "| stages.security | no |"))
        self.assertEqual(self.run_cmd("stages")[1].split(), ["autotests", "load"])

    def test_done_lists_open_tasks(self):
        self.write("openspec/changes/ch/tasks.md", "- [x] 1.1 a\n- [ ] 1.2 b\n")
        code, out = self.run_cmd("done")
        self.assertEqual(code, 1)
        self.assertIn("open task: 1.2 b", out)
        self.write("openspec/changes/ch/tasks.md", "- [x] 1.1 a\n")
        self.assertEqual(self.run_cmd("done")[0], 0)

    PACK = """# Rule pack: {name}

## Rules
1. A rule that mentions `RT:{name}/not-a-required-test` outside the section.

## Required tests
- `RT:{name}/first` — the first test.
- `RT:{name}/second` — the second test.

## Tooling
Review only.
"""

    def packs(self, *names, extra=""):
        lines = "\n".join(f"@rules/{n}.md" for n in names)
        self.write(".claude/gh/PROJECT.md", f"## Rule packs\n\n{lines}\n{extra}\n## Approved stack\n")
        for n in names:
            self.write(f".claude/gh/rules/{n}.md", self.PACK.format(name=n))

    def test_required_passes_with_rows_and_reasoned_na_lines(self):
        self.packs("backend/http-api", "domain/fintech/payments")
        self.write("openspec/changes/ch/test-plan.md", PLAN + """
## Required tests

| Required test | Test | Level |
|---|---|---|
| `RT:backend/http-api/first` | `pay/refund-a-payment/full-refund` | interface |
| `RT:backend/http-api/second` | `tests/api/test_input.py::test_rejects_malformed_json` | interface |

- `RT:domain/fintech/payments/first` → `web/pay.spec.ts::rejects a refund twice`

RT:domain/fintech/payments/second — n/a: this change sends no webhooks
""")
        code, out = self.run_cmd("required")
        self.assertEqual(code, 0, out)
        self.assertIn("4 required test IDs from 2 enabled rule packs", out)
        self.assertEqual(self.run_cmd("plan")[0], 0)  # RT IDs are not unknown scenarios

    def test_required_lists_missing_ids_by_id(self):
        self.packs("backend/http-api", "web/a11y")
        self.write("openspec/changes/ch/test-plan.md",
                   PLAN + "\n| `RT:backend/http-api/first` | tests/test_a.py::test_x | y |\n"
                   "RT:backend/http-api/second — n/a:\n"
                   "| `RT:web/a11y/firsts` | a longer ID is not the same ID | |\n")
        code, out = self.run_cmd("required")
        self.assertEqual(code, 1)
        self.assertIn("FAIL RT:backend/http-api/second is marked n/a without a reason", out)
        self.assertIn("FAIL RT:web/a11y/first is not in test-plan.md", out)
        self.assertIn("FAIL RT:web/a11y/second is not in test-plan.md", out)
        self.assertNotIn("http-api/first is not", out)
        self.assertNotIn("not-a-required-test", out)

    def test_required_fails_when_a_row_names_no_test(self):
        self.packs("backend/http-api")
        self.write("openspec/changes/ch/test-plan.md", PLAN + """
| `RT:backend/http-api/first` | malformed input test | interface |
| `RT:backend/http-api/second` | `pay/transfer-money/unknown` | interface |
""")
        code, out = self.run_cmd("required")
        self.assertEqual(code, 1)
        self.assertIn("RT:backend/http-api/first names no test in test-plan.md", out)
        self.assertIn("RT:backend/http-api/second names no test in test-plan.md", out)

    def test_tests_fail_on_an_rt_marker_in_test_code(self):
        self.write("tests/test_pay.py", '@scenario("pay/refund-a-payment/full-refund")\n'
                                        '@required("RT:common/observability/request-id")\n')
        self.write("autotests/test_api.py", 'ID = "pay/transfer-money/valid-transfer"\n')
        code, out = self.run_cmd("tests")
        self.assertEqual(code, 1)
        self.assertIn("tests/test_pay.py carries the required test ID "
                      "RT:common/observability/request-id", out)

    def test_tests_check_that_the_planned_required_tests_exist(self):
        self.packs("backend/http-api")
        self.write("openspec/changes/ch/test-plan.md", PLAN + """
- `RT:backend/http-api/first` → `tests/test_pay.py::TestRefund::test_refunds_once[eur]`
- `RT:backend/http-api/second` → tests/test_gone.py::test_rejects_bad_json
""")
        self.write("tests/test_pay.py", '@scenario("pay/refund-a-payment/full-refund")\n'
                                        'def test_refunds_twice(): ...\n')
        self.write("autotests/test_api.py", 'ID = "pay/transfer-money/valid-transfer"\n')
        code, out = self.run_cmd("tests")
        self.assertEqual(code, 1)
        self.assertIn("RT:backend/http-api/first: tests/test_pay.py has no test "
                      "test_refunds_once", out)
        self.assertIn("RT:backend/http-api/second: test file tests/test_gone.py does not "
                      "exist", out)
        self.write("tests/test_pay.py", '@scenario("pay/refund-a-payment/full-refund")\n'
                                        'def test_refunds_once(): ...\n')
        self.write("tests/test_gone.py", 'def test_rejects_bad_json(): ...\n')
        code, out = self.run_cmd("tests")
        self.assertEqual(code, 0, out)

    def test_required_reads_code_span_imports_and_fails_on_a_missing_pack(self):
        self.packs("game/saves", extra="`@rules/game/missing.md` (path-scoped)\n")
        code, out = self.run_cmd("required")
        self.assertEqual(code, 1)
        self.assertIn("enabled rule pack .claude/gh/rules/game/missing.md does not exist", out)
        self.assertIn("RT:game/saves/first is not in test-plan.md", out)

    def test_required_passes_with_no_enabled_packs(self):
        code, out = self.run_cmd("required")
        self.assertEqual(code, 0, out)
        self.assertIn("0 required test IDs", out)

    def test_required_rejects_an_id_outside_its_pack(self):
        self.packs("common/observability")
        self.write(".claude/gh/rules/common/observability.md",
                   "## Required tests\n- `RT:common/other/x` — wrong prefix.\n")
        code, out = self.run_cmd("required")
        self.assertEqual(code, 1)
        self.assertIn("RT:common/other/x is not under RT:common/observability/", out)

    def test_rejects_bad_change_name(self):
        with self.assertRaises(SystemExit), redirect_stdout(io.StringIO()):
            sys.stderr, saved = io.StringIO(), sys.stderr
            try:
                trace_check.main(["ids", "--change", "../x"])
            finally:
                sys.stderr = saved


if __name__ == "__main__":
    unittest.main()
