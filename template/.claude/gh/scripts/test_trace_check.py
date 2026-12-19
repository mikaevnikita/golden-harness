"""Tests for trace_check.py. Run: python3 -I -m unittest discover -s scripts -p 'test_*.py'"""
import io
import json
import os
import sys
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gh_wave  # noqa: E402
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

Criterion: AC-1

## MODIFIED Requirements

### Requirement: Transfer money
The system SHALL move money atomically.

#### Scenario: Valid transfer
- **WHEN** a valid transfer
- **THEN** balances change in one transaction

- **Criterion:** AC-2, AC-1

## REMOVED Requirements

### Requirement: Legacy export
**Reason**: unused
"""

ACCEPTANCE = """<!-- [x] AC-9.9 in a comment is not a check -->
## Refund a payment

- **AC-1** The payer gets the money back. Example: paid 100 → refund 100 → balance +100.
  - [x] AC-1.1 a full refund returns everything
  - [ ] AC-1.2 a refund of 0 is refused
  - 2 more technical checks for coverage, no decision needed.

## Transfer money

- **AC-2** Money moves at once or not at all. Example: 50 from A to B → A -50, B +50.
  - [x] AC-2.1 a valid transfer moves the money

## Out of scope
<!-- - <what is left out> -->

- Refunds in a second currency: a later change
"""

WORK_PLAN = """## Tasks

| Task | What starts working | After | In parallel with | Time |
|---|---|---|---|---|
| 1.1 | refunds | — | 1.2 | ~2 h |
| 1.2 | transfers | — | 1.1 | ~1 h |

## Status
"""

PLAN = """## Tests

| Check | Scenario ID | Test | Level | What | Why |
|---|---|---|---|---|---|
| AC-1.1 | `pay/refund-a-payment/full-refund` | `tests/test_refund.py::test_refunds_everything` | domain | | |
| AC-2.1 | `pay/transfer-money/valid-transfer` | `autotests/transfer.spec.ts::moves the money at once` | e2e | | |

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
  Wires: main → PaymentsApi → RefundService
- [ ] 1.2 transfer — scenarios: `pay/transfer-money/valid-transfer`
  Demo: a transfer moves the money
  Wires: main → PaymentsApi → TransferService
"""


class TraceCheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.write("openspec/specs/pay/spec.md", LIVING)
        self.write("openspec/changes/ch/specs/pay/spec.md", DELTA)
        self.write("openspec/changes/ch/test-plan.md", PLAN)
        self.write("openspec/changes/ch/tasks.md", TASKS)
        self.write("openspec/changes/ch/plan.md", WORK_PLAN)
        self.write("openspec/changes/ch/acceptance.md", ACCEPTANCE)
        self.write("tests/test_refund.py", "def test_refunds_everything(): ...\n")
        self.write("autotests/transfer.spec.ts", "test('moves the money at once', () => {})\n")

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

    def test_criteria_pass_when_scenarios_and_criteria_match_both_ways(self):
        code, out = self.run_cmd("criteria")
        self.assertEqual(code, 0, out)
        self.assertIn("2 criteria, 2 scenarios", out)

    def test_criteria_fail_on_scenario_without_criterion_and_criterion_without_scenario(self):
        self.write("openspec/changes/ch/specs/pay/spec.md",
                   DELTA.replace("Criterion: AC-1\n", "")
                   .replace("**Criterion:** AC-2, AC-1", "Criterion: AC-7"))
        code, out = self.run_cmd("criteria")
        self.assertEqual(code, 1)
        self.assertIn("scenario pay/refund-a-payment/full-refund names no criterion", out)
        self.assertIn("names unknown criterion AC-7", out)
        self.assertIn("criterion AC-1 has no scenario", out)
        self.assertIn("criterion AC-2 has no scenario", out)

    def test_criteria_fail_on_duplicate_or_checkless_criteria_and_missing_file(self):
        self.write("openspec/changes/ch/acceptance.md",
                   ACCEPTANCE + "- **AC-2** again\n- **AC-3** no checks\n")
        out = self.run_cmd("criteria")[1]
        self.assertIn("criterion AC-2 appears twice", out)
        self.assertIn("criterion AC-3 has no checks", out)
        self.assertNotIn("AC-9", out)
        os.remove(os.path.join(self.root, "openspec/changes/ch/acceptance.md"))
        code, out = self.run_cmd("criteria")
        self.assertEqual(code, 1)
        self.assertIn("acceptance.md is missing", out)

    def test_criteria_need_a_filled_out_of_scope_section(self):
        path = "openspec/changes/ch/acceptance.md"
        self.write(path, ACCEPTANCE.replace("- Refunds in a second currency: a later change",
                                            "- none"))
        self.assertEqual(self.run_cmd("criteria")[0], 0)
        for text, says in (
                (ACCEPTANCE.split("## Out of scope")[0], "has no `## Out of scope`"),
                (ACCEPTANCE.replace("- Refunds in a second currency: a later change", ""),
                 "`## Out of scope` is empty"),
                (ACCEPTANCE.replace("- Refunds in a second currency: a later change",
                                    "- <what is left out>: <why>"), "template's placeholder")):
            self.write(path, text)
            code, out = self.run_cmd("criteria")
            self.assertEqual(code, 1, out)
            self.assertIn(says, out)

    def test_criteria_set_no_scenario_budget_in_any_lane(self):
        self.write("openspec/changes/ch/proposal.md", "## Why\nx\n\n## Lane\n\nQ — small\n")
        extra = "".join(f"\n#### Scenario: Extra {n}\n- **WHEN** x\n- **THEN** y\n\nCriterion: AC-1\n"
                        for n in range(12))
        spec = DELTA.replace("Criterion: AC-1\n", "Criterion: AC-1\n" + extra, 1)
        self.write("openspec/changes/ch/specs/pay/spec.md", spec)
        code, out = self.run_cmd("criteria")
        self.assertEqual(code, 0, out)

    REVIEW = "".join(f"## {name}\n\nx\n\n" for name in trace_check.REVIEW_SECTIONS)

    def test_review_checks_the_sections_their_order_and_freshness(self):
        self.assertEqual(self.run_cmd("review")[0], 0)  # not assembled yet
        self.write("openspec/changes/ch/review.md", self.REVIEW)
        stamp = os.path.getmtime(os.path.join(self.root, "openspec/changes/ch/review.md")) + 10
        os.utime(os.path.join(self.root, "openspec/changes/ch/review.md"), (stamp, stamp))
        code, out = self.run_cmd("review")
        self.assertEqual(code, 0, out)
        self.write("openspec/changes/ch/review.md", self.REVIEW.replace("## Stack", "## Kit")
                   + "## API contract\n\nx\n")
        os.utime(os.path.join(self.root, "openspec/changes/ch/review.md"), (stamp, stamp))
        code, out = self.run_cmd("review")
        self.assertEqual(code, 1)
        self.assertIn("review.md has no `## Stack` section", out)
        self.assertIn("review.md has a `## API contract` section", out)
        swapped = self.REVIEW.replace("## What and why", "## TMP").replace(
            "## Decisions waiting for you", "## What and why").replace("## TMP",
                                                                      "## Decisions waiting for you")
        self.write("openspec/changes/ch/review.md", swapped)
        os.utime(os.path.join(self.root, "openspec/changes/ch/review.md"), (stamp, stamp))
        self.assertIn("out of order", self.run_cmd("review")[1])
        self.write("openspec/changes/ch/review.md", self.REVIEW)
        os.utime(os.path.join(self.root, "openspec/changes/ch/review.md"), (stamp - 100, stamp - 100))
        code, out = self.run_cmd("review")
        self.assertEqual(code, 1)
        self.assertIn("review.md is older than", out)
        self.assertIn("acceptance.md", out)

    def test_review_of_the_bug_lane_is_the_short_version(self):
        self.write("openspec/changes/ch/.openspec.yaml", "schema: tdd-clean\nskip_specs: true\n")
        self.write("openspec/changes/ch/review.md",
                   "".join(f"## {n}\n\nx\n\n" for n in trace_check.REVIEW_SECTIONS_BUG))
        stamp = os.path.getmtime(os.path.join(self.root, "openspec/changes/ch/review.md")) + 10
        os.utime(os.path.join(self.root, "openspec/changes/ch/review.md"), (stamp, stamp))
        code, out = self.run_cmd("review")
        self.assertEqual(code, 0, out)

    INTERVIEW = """# Interview

## Round 1 (business)
Q: May an order be refunded in several parts?
A: yes
Decision: partial refunds while their sum stays within the paid amount → AC-1.1,
  `pay/refund-a-payment/full-refund`
- **Q:** What if the transfer partly fails?
- **A:** nothing moves
- **Decision:** all or nothing → AC-2
Open: refund above what is left

## Round 2 (non-functional)
Q: How long are refunds kept?
A: as the order
Decision: Not needed: kept with the order, no rule of its own
Open: none
"""

    def test_interview_passes_when_every_decision_names_where_it_landed(self):
        self.write("openspec/changes/ch/notes/interview.md", self.INTERVIEW)
        code, out = self.run_cmd("interview")
        self.assertEqual(code, 0, out)
        self.assertIn("3 decisions traced, 0 assumed for you", out)

    def test_interview_fails_on_a_decision_without_target_or_with_an_unknown_one(self):
        log = (self.INTERVIEW.replace("→ AC-2", "→ the spec")
               .replace("Not needed: kept", "kept")
               .replace("AC-1.1,", "AC-1.7, AC-4,")
               .replace("full-refund", "no-such"))
        self.write("openspec/changes/ch/notes/interview.md", log)
        code, out = self.run_cmd("interview")
        self.assertEqual(code, 1, out)
        self.assertIn("interview.md:10: Decision names no target", out)
        self.assertIn("interview.md:16: Decision names no target", out)
        self.assertIn("unknown check AC-1.7", out)
        self.assertIn("unknown criterion AC-4", out)
        self.assertIn("unknown scenario pay/refund-a-payment/no-such", out)

    def test_interview_fails_while_the_last_round_leaves_questions_open(self):
        self.write("openspec/changes/ch/notes/interview.md",
                   self.INTERVIEW.replace("Open: none", "Open:\n- who may refund?"))
        code, out = self.run_cmd("interview")
        self.assertEqual(code, 1, out)
        self.assertIn("the last round leaves open questions (- who may refund?)", out)
        for done in ("Open:", "Open: —", "Open: none (2 assumed, see acceptance.md)"):
            self.write("openspec/changes/ch/notes/interview.md",
                       self.INTERVIEW.replace("Open: none", done))
            self.assertEqual(self.run_cmd("interview")[0], 0, done)

    def test_interview_fails_without_a_log_and_skips_the_bug_lane(self):
        code, out = self.run_cmd("interview")
        self.assertEqual(code, 1)
        self.assertIn("notes/interview.md is missing", out)
        self.write("openspec/changes/ch/.openspec.yaml", "skip_specs: true\n")
        self.assertEqual(self.run_cmd("interview")[0], 0)

    def test_assumed_for_you_needs_a_reason_and_holds_no_criteria(self):
        self.write("openspec/changes/ch/notes/interview.md", self.INTERVIEW)
        assumed = ("\n## Assumed for you\n\n"
                   "- Dates are the user's local day — the task names no time zone\n"
                   "- AC-5 filters reset on reload\n")
        self.write("openspec/changes/ch/acceptance.md", ACCEPTANCE + assumed)
        code, out = self.run_cmd("interview")
        self.assertEqual(code, 1, out)
        self.assertIn("no reason in '- AC-5 filters reset on reload'", out)
        self.assertIn("2 assumed for you", out)
        self.assertEqual(self.run_cmd("criteria")[0], 0)
        self.write("openspec/changes/ch/acceptance.md",
                   ACCEPTANCE + assumed.replace("on reload", "on reload — a plain URL"))
        code, out = self.run_cmd("interview")
        self.assertEqual(code, 0, out)

    def test_checks_pass_when_every_mandatory_check_has_a_row(self):
        code, out = self.run_cmd("checks")
        self.assertEqual(code, 0, out)
        self.assertIn("2 mandatory of 3 checks", out)

    def test_checks_fail_on_missing_row_wrong_scenario_and_unknown_check(self):
        self.write("openspec/changes/ch/test-plan.md", PLAN.replace("| AC-1.1 |", "| AC-1.5 |")
                   .replace("| AC-2.1 | `pay/transfer-money/valid-transfer`",
                            "| AC-2.1 | `pay/refund-a-payment/full-refund`"))
        code, out = self.run_cmd("checks")
        self.assertEqual(code, 1)
        self.assertIn("mandatory check AC-1.1 has no test in test-plan.md", out)
        self.assertIn("mandatory check AC-2.1: no scenario on its test-plan.md row names "
                      "criterion AC-2", out)
        self.assertIn("test-plan.md cites unknown check AC-1.5", out)

    def test_optional_check_needs_no_row(self):
        self.write("openspec/changes/ch/acceptance.md",
                   ACCEPTANCE.replace("[x] AC-1.1", "[ ] AC-1.1"))
        self.write("openspec/changes/ch/test-plan.md",
                   PLAN.replace("| AC-1.1 |", "| tech |"))
        code, out = self.run_cmd("checks")
        self.assertEqual(code, 0, out)

    def test_plan_fails_when_plan_md_and_tasks_md_differ(self):
        self.write("openspec/changes/ch/plan.md", WORK_PLAN.replace("| 1.2 |", "| 1.3 |"))
        code, out = self.run_cmd("plan")
        self.assertEqual(code, 1)
        self.assertIn("task 1.2 of tasks.md is not in plan.md", out)
        self.assertIn("task 1.3 of plan.md is not in tasks.md", out)
        os.remove(os.path.join(self.root, "openspec/changes/ch/plan.md"))
        self.assertIn("plan.md is missing", self.run_cmd("plan")[1])

    def test_plan_md_as_a_list_and_follow_up_tasks_are_not_compared(self):
        self.write("openspec/changes/ch/plan.md",
                   "## Tasks\n\n- **1.1** refunds, ~2 h\n- 1.2 transfers, after 1.1\n")
        self.write("openspec/changes/ch/tasks.md", TASKS + "- [ ] R-1 fix naming\n")
        code, out = self.run_cmd("plan")
        self.assertEqual(code, 0, out)

    def test_bug_lane_needs_no_acceptance_or_plan_md(self):
        self.write("openspec/changes/ch/.openspec.yaml", "schema: tdd-clean\nskip_specs: true\n")
        os.remove(os.path.join(self.root, "openspec/changes/ch/acceptance.md"))
        os.remove(os.path.join(self.root, "openspec/changes/ch/plan.md"))
        for cmd in ("criteria", "checks", "plan"):
            code, out = self.run_cmd(cmd)
            self.assertEqual(code, 0, (cmd, out))

    def test_plan_fails_on_task_without_demo_but_not_on_follow_ups(self):
        self.write("openspec/changes/ch/tasks.md", TASKS + "- [ ] 1.3 docs only\n"
                   "## Review\n- [ ] R-1 fix naming\n")
        code, out = self.run_cmd("plan")
        self.assertEqual(code, 1)
        self.assertIn("task 1.3 has no `Demo:` line", out)
        self.assertNotIn("R-1", out)

    def test_plan_fails_on_a_task_no_wires_line_reaches(self):
        self.write("openspec/changes/ch/tasks.md", TASKS.replace(
            "  Wires: main → PaymentsApi → TransferService\n", "")
            + "- [ ] 1.3 ledger — blocked by: none\n  Demo: a ledger row\n"
            + "- [ ] 1.4 fees — blocked by: 1.3\n  Demo: a fee row\n"
            + "- [ ] 1.5 wire fees — blocked by: 1.4\n  Demo: the fee shows\n"
            + "  Wires: main → PaymentsApi → FeeService\n"
            + "- [ ] 1.6 empty — blocked by: none\n  Demo: x\n  Wires:\n")
        self.write("openspec/changes/ch/plan.md", WORK_PLAN.replace(
            "| ~1 h |\n", "| ~1 h |\n" + "".join(f"| 1.{n} | x |\n" for n in range(3, 7))))
        code, out = self.run_cmd("plan")
        self.assertEqual(code, 1)
        self.assertIn("task 1.2 is not wired into the program", out)
        self.assertIn("task 1.6 is not wired into the program", out)  # an empty line
        for wired in ("1.1", "1.3", "1.4", "1.5"):  # 1.3 and 1.4 through 1.5
            self.assertNotIn(f"task {wired} is not wired", out)

    def test_plan_made_before_wires_lines_is_not_failed_for_them(self):
        legacy = TASKS.replace("  Wires:", "  Note:").replace("- [ ] 1.1", "- [x] 1.1", 1)
        self.assertNotEqual(legacy, TASKS.replace("  Wires:", "  Note:"))
        self.write("openspec/changes/ch/tasks.md", legacy)
        code, out = self.run_cmd("plan")
        self.assertNotIn("is not wired", out)
        self.write("openspec/changes/ch/tasks.md", TASKS.replace("  Wires:", "  Note:"))
        code, out = self.run_cmd("plan")
        self.assertIn("is not wired", out)

    def test_bug_lane_needs_no_wires_line(self):
        self.write("openspec/changes/ch/.openspec.yaml", "schema: tdd-clean\nskip_specs: true\n")
        self.write("openspec/changes/ch/tasks.md", TASKS.replace("  Wires:", "  Note:"))
        code, out = self.run_cmd("plan")
        self.assertEqual(code, 0, out)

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

    def test_plan_asks_the_owner_about_security_tests_when_llm_is_on(self):
        self.write(".claude/gh/PROJECT.md", "## Rule packs\n\n@rules/llm-app/untrusted-input.md\n")
        code, out = self.run_cmd("plan")
        self.assertEqual(code, 1)
        self.assertIn("Security tests is missing: llm-app/untrusted-input is on", out)
        self.write("openspec/changes/ch/test-plan.md",
                   PLAN + "\n## Security tests\n\nDecision: yes — chat and uploads, owner\n")
        self.assertEqual(self.run_cmd("plan")[0], 0)
        self.assertEqual(self.run_cmd("stages")[1].split(),
                         ["security", "autotests", "securitytests"])
        self.write(".claude/gh/PROJECT.md", "## Rule packs\n")
        code, out = self.run_cmd("plan")
        self.assertEqual(code, 1)
        self.assertIn("yes, but neither", out)
        self.assertNotIn("securitytests", self.run_cmd("stages")[1])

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

    def ids_in_tests(self):
        self.write("tests/test_pay.py", '@scenario("pay/refund-a-payment/full-refund")\n')
        self.write("autotests/test_api.py", 'ID = "pay/transfer-money/valid-transfer"\n')

    def test_tests_fail_on_a_plan_row_whose_test_is_missing_or_unnamed(self):
        self.ids_in_tests()
        self.write("openspec/changes/ch/test-plan.md", PLAN.replace(
            "`tests/test_refund.py::test_refunds_everything`",
            "`tests/test_refund.py::test_refunds_nothing`").replace(
            "`autotests/transfer.spec.ts::moves the money at once`", "").replace(
            "\n\n## Quality decisions", "\n| tech | `pay/refund-a-payment/full-refund` | "
            "`tests/test_gone.py::test_x` | domain | | |\n\n## Quality decisions"))
        code, out = self.run_cmd("tests")
        self.assertEqual(code, 1)
        self.assertIn("test-plan.md row AC-1.1 (pay/refund-a-payment/full-refund): "
                      "tests/test_refund.py has no test test_refunds_nothing", out)
        self.assertIn("test-plan.md row AC-2.1 (pay/transfer-money/valid-transfer) names no "
                      "test", out)
        self.assertIn("test-plan.md row tech (pay/refund-a-payment/full-refund): test file "
                      "tests/test_gone.py does not exist (expected tests/test_gone.py::test_x)",
                      out)

    def junit(self, name, xml):
        self.write(f"docs/build/ch/junit/test/{name}", xml)

    def results(self, *extra):
        return self.run_cmd("results", "--junit", "docs/build/ch/junit/test", *extra)

    def test_results_pass_when_every_planned_test_ran_and_passed(self):
        self.junit("unit.xml", '<testsuites><testsuite name="pytest">'
                   '<testcase classname="tests.test_refund" name="test_refunds_everything"/>'
                   '</testsuite></testsuites>')
        self.junit("e2e/results.xml", '<testsuites><testsuite name="transfer.spec.ts">'
                   '<testcase classname="transfer.spec.ts" '
                   'name="transfer › moves the money at once"/></testsuite></testsuites>')
        code, out = self.results()
        self.assertEqual(code, 0, out)
        self.assertIn("trace results: PASS (2 planned tests against 2 test cases in 2 reports)",
                      out)

    def test_results_fail_on_an_absent_skipped_or_failed_planned_test(self):
        self.packs("backend/http-api")
        self.write("openspec/changes/ch/test-plan.md", PLAN + """
- `RT:backend/http-api/first` → `tests/test_api.py::test_rejects_bad_json`
- `RT:backend/http-api/second` — n/a: no endpoint
""")
        self.junit("unit.xml", '<testsuite name="pytest">'
                   '<testcase classname="tests.test_refund" name="test_refunds_everything">'
                   '<skipped message="later"/></testcase>'
                   '<testcase classname="tests.test_api" name="test_rejects_bad_json">'
                   '<failure message="boom"/></testcase></testsuite>')
        code, out = self.results()
        self.assertEqual(code, 1)
        self.assertIn("FAIL AC-1.1 (pay/refund-a-payment/full-refund): planned test "
                      "tests/test_refund.py::test_refunds_everything was skipped", out)
        self.assertIn("FAIL AC-2.1 (pay/transfer-money/valid-transfer): planned test "
                      "autotests/transfer.spec.ts::moves the money at once is not in the test "
                      "report", out)
        self.assertIn("FAIL RT:backend/http-api/first: planned test "
                      "tests/test_api.py::test_rejects_bad_json failed", out)

    def test_results_leave_a_ci_only_test_to_ci_but_not_a_failed_one(self):
        self.write("openspec/changes/ch/test-plan.md", PLAN.replace(
            "| e2e | | |", "| e2e, CI only | | |"))
        self.junit("unit.xml", '<testsuite><testcase classname="tests.test_refund" '
                   'name="test_refunds_everything"/></testsuite>')
        with mock.patch.dict(os.environ, {"CI": ""}):
            code, out = self.results()
        self.assertEqual(code, 0, out)
        self.assertIn("1 marked CI only not run here (CI runs them)", out)
        with mock.patch.dict(os.environ, {"CI": "true"}):
            code, out = self.results()
        self.assertEqual(code, 1)
        self.assertIn("moves the money at once is not in the test report", out)
        self.junit("e2e.xml", '<testsuite><testcase classname="transfer.spec.ts" '
                   'name="transfer › moves the money at once"><failure/></testcase></testsuite>')
        with mock.patch.dict(os.environ, {"CI": ""}):
            code, out = self.results()
        self.assertEqual(code, 1)
        self.assertIn("moves the money at once failed", out)

    def test_results_check_only_the_group_asked(self):
        self.junit("unit.xml", '<testsuite><testcase classname="tests.test_refund" '
                   'name="test_refunds_everything"/></testsuite>')
        code, out = self.results("--group", "tests")
        self.assertEqual(code, 0, out)
        self.assertIn("1 planned tests of group tests", out)
        code, out = self.run_cmd("results", "--junit", "docs/build/ch/junit/x",
                                 "--group", "loadtests")
        self.assertEqual(code, 0, out)
        self.assertIn("no planned test of group loadtests", out)

    def test_results_fail_without_a_report_unless_the_owner_accepted_none(self):
        code, out = self.results()
        self.assertEqual(code, 1)
        self.assertIn("no JUnit XML report in", out)
        self.write("openspec/changes/ch/test-plan.md",
                   PLAN + "\n## Test results\n\n- none: the engine's runner writes no report\n")
        code, out = self.results()
        self.assertEqual(code, 0, out)
        self.assertIn("trace results: NOT CHECKED (2 planned tests not checked", out)
        self.write("openspec/changes/ch/test-plan.md", PLAN + "\n## Test results\n\n- none\n")
        code, out = self.results()
        self.assertEqual(code, 1)
        self.assertIn("says `none` without a reason", out)

    def test_results_fail_on_an_unreadable_report(self):
        self.junit("unit.xml", "<testsuite><testcase")
        code, out = self.results()
        self.assertEqual(code, 1)
        self.assertIn("not a readable JUnit XML report", out)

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

    def living(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = trace_check.main(["living", "--root", self.root, *args])
        return code, out.getvalue()

    def test_living_passes_when_every_living_scenario_has_a_test(self):
        self.write("tests/test_pay.py", 'a = "pay/transfer-money/valid-transfer"\n'
                                        'b = "pay/transfer-money/old-behaviour"\n')
        code, out = self.living()
        self.assertEqual(code, 0, out)
        self.assertIn("trace living: PASS (2 living scenarios, 0 without a test", out)

    def test_living_warns_on_untested_and_stale_ids_without_failing(self):
        self.write("tests/test_pay.py", 'a = "pay/transfer-money/valid-transfer"\n'
                                        'b = "pay/transfer-money/renamed-away"\n'
                                        'c = "other/not-a/capability"\n')
        code, out = self.living()
        self.assertEqual(code, 0, out)
        self.assertIn("WARN scenario pay/transfer-money/old-behaviour has no test", out)
        self.assertIn("WARN tests/test_pay.py carries unknown scenario ID "
                      "pay/transfer-money/renamed-away", out)
        self.assertNotIn("other/not-a/capability", out)
        self.assertIn("trace living: WARN (2 living scenarios, 1 without a test, "
                      "1 stale IDs in tests)", out)

    def test_living_strict_fails_on_findings(self):
        code, out = self.living("--strict")
        self.assertEqual(code, 1)
        self.assertIn("FAIL scenario pay/transfer-money/valid-transfer has no test", out)
        self.assertIn("trace living: FAIL", out)

    def test_living_applies_the_change_delta_like_archive(self):
        # MODIFIED replaces the requirement's scenarios (old-behaviour is gone), ADDED adds,
        # REMOVED makes the old IDs stale.
        self.write("tests/test_pay.py", 'a = "pay/transfer-money/valid-transfer"\n'
                                        'b = "pay/refund-a-payment/full-refund"\n'
                                        'c = "pay/legacy-export/csv"\n')
        code, out = self.living("--change", "ch")
        self.assertEqual(code, 0, out)
        self.assertNotIn("old-behaviour", out)
        self.assertIn("carries removed scenario ID pay/legacy-export/csv", out)
        self.assertIn("(2 living scenarios, 0 without a test, 1 stale IDs in tests)", out)

    def test_other_commands_still_need_a_change(self):
        with self.assertRaises(SystemExit), redirect_stdout(io.StringIO()):
            sys.stderr, saved = io.StringIO(), sys.stderr
            try:
                trace_check.main(["tests", "--root", self.root])
            finally:
                sys.stderr = saved

    def test_rejects_bad_change_name(self):
        with self.assertRaises(SystemExit), redirect_stdout(io.StringIO()):
            sys.stderr, saved = io.StringIO(), sys.stderr
            try:
                trace_check.main(["ids", "--change", "../x"])
            finally:
                sys.stderr = saved


WAVE_TASKS = """- [ ] 1.1 money — blocked by: none
  Files: src/money.py, tests/test_money.py
- [ ] 1.2 refund — blocked by: 1.1
  Files: src/refunds/*, tests/test_refunds.py
- [ ] 1.3 transfer — blocked by: 1.1
  Files: src/transfers/, tests/test_transfers.py
- [ ] 1.4 report — blocked by: none
  Files: src/money.py, tests/test_report.py
"""


class WavesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.mode("waves")
        self.write("openspec/changes/ch/tasks.md", WAVE_TASKS)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, text):
        path = os.path.join(self.root, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def mode(self, word):
        self.write("openspec/changes/ch/test-plan.md", f"## Build mode\n{word}\n")

    def run_cmd(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = trace_check.main(["waves", *args, "--change", "ch", "--root", self.root])
        return code, out.getvalue()

    def test_waves_follow_blockers_and_keep_shared_files_apart(self):
        code, out = self.run_cmd()
        self.assertEqual(code, 0, out)
        self.assertIn("wave 1: 1.1\n", out)  # 1.4 shares src/money.py with 1.1
        self.assertIn("wave 2: 1.2, 1.3, 1.4\n", out)
        self.assertIn("trace waves: PASS (4 tasks in 2 waves of at most 4; build mode waves)",
                      out)

    def test_a_glob_and_a_folder_overlap_the_files_inside(self):
        self.write("openspec/changes/ch/tasks.md", WAVE_TASKS.replace(
            "src/money.py, tests/test_report.py", "src/transfers/report.py, tests/test_report.py"))
        code, out = self.run_cmd()
        self.assertIn("wave 1: 1.1, 1.4\n", out)
        self.assertIn("wave 2: 1.2, 1.3\n", out)  # 1.4 shares the folder of 1.3: different waves

    def test_a_dependency_cycle_fails(self):
        self.write("openspec/changes/ch/tasks.md", WAVE_TASKS.replace(
            "1.1 money — blocked by: none", "1.1 money — blocked by: 1.3"))
        code, out = self.run_cmd()
        self.assertEqual(code, 1)
        self.assertRegex(out, r"FAIL dependency cycle: 1\.\d -> 1\.\d -> 1\.\d")

    def test_unknown_blocker_and_self_block_fail(self):
        self.write("openspec/changes/ch/tasks.md", WAVE_TASKS.replace(
            "blocked by: 1.1\n  Files: src/refunds", "blocked by: 9.9\n  Files: src/refunds")
            .replace("1.3 transfer — blocked by: 1.1", "1.3 transfer — blocked by: 1.3"))
        code, out = self.run_cmd()
        self.assertEqual(code, 1)
        self.assertIn("FAIL task 1.2 is blocked by unknown task 9.9", out)
        self.assertIn("FAIL task 1.3 is blocked by itself", out)

    def test_missing_files_fail_in_waves_mode_only(self):
        self.write("openspec/changes/ch/tasks.md", WAVE_TASKS.replace(
            "  Files: src/refunds/*, tests/test_refunds.py\n", ""))
        code, out = self.run_cmd()
        self.assertEqual(code, 1)
        self.assertIn("FAIL task 1.2 has no `Files:` line", out)
        self.mode("iteratively")
        code, out = self.run_cmd()
        self.assertEqual(code, 0, out)
        self.assertIn("1.2 alone: no Files: line", out)

    def test_parallel_with_lets_a_small_overlap_share_a_wave(self):
        self.write("openspec/changes/ch/tasks.md", WAVE_TASKS.replace(
            "1.4 report — blocked by: none", "1.4 report — blocked by: none; Parallel with: 1.1"))
        code, out = self.run_cmd()
        self.assertEqual(code, 0, out)
        self.assertIn("wave 1: 1.1, 1.4\n  overlap: 1.1/1.4: src/money.py\n", out)
        self.write("openspec/changes/ch/tasks.md", WAVE_TASKS.replace(
            "1.4 report — blocked by: none", "1.4 report — blocked by: none; Parallel with: 7.7"))
        code, out = self.run_cmd()
        self.assertEqual(code, 1)
        self.assertIn("FAIL task 1.4 names unknown task 7.7", out)

    def test_a_wave_wider_than_the_width_is_split(self):
        self.write(".claude/gh/defaults.ini", "[build]\nwave_width = 2\n")
        code, out = self.run_cmd()
        self.assertEqual(code, 0, out)
        self.assertIn("wave 2: 1.2, 1.3\nwave 3: 1.4\n", out)
        self.assertIn("3 waves of at most 2", out)

    def test_inline_files_after_a_semicolon(self):
        self.write("openspec/changes/ch/tasks.md",
                   "- [ ] 1.1 a — blocked by: none; files: src/a.py tests/test_a.py\n"
                   "- [ ] 1.2 b — blocked by: none; Files: src/b.py\n")
        code, out = self.run_cmd()
        self.assertIn("wave 1: 1.1, 1.2\n", out)

    def git(self, *args):
        subprocess.run(["git", "-c", "user.email=t@example.com", "-c", "user.name=t", *args],
                       cwd=self.root, check=True, capture_output=True)

    def test_write_and_clear_the_wave_file(self):
        code, out = self.run_cmd("--write", "1")
        self.assertEqual(code, 0, out)
        with open(os.path.join(self.root, ".claude/wave"), encoding="utf-8") as f:
            wave = json.load(f)
        self.assertEqual((wave["change"], wave["wave"], wave["waves"]), ("ch", 1, 2))
        self.assertEqual(wave["tasks"], {"1.1": ["src/money.py", "tests/test_money.py"]})
        self.assertNotIn("worktree", out)  # one task: the main checkout
        code, out = self.run_cmd("--write", "3")
        self.assertEqual(code, 1)
        self.assertIn("there are 2 waves", out)
        for name in ("wave-agents.json", "wave-agents.lock"):
            self.write(f".claude/{name}", "{}\n")
        self.assertEqual(self.run_cmd("--clear")[0], 0)
        for name in ("wave", "wave-agents.json", "wave-agents.lock"):
            self.assertFalse(os.path.exists(os.path.join(self.root, ".claude", name)), name)

    def test_a_task_that_waits_holds_only_itself_and_what_is_behind_it(self):
        gh_wave.wait(self.root, "ch", "1.1", "Which currency rounding?", "2026-12-19T10:00:00")
        code, out = self.run_cmd()
        self.assertEqual(code, 0, out)
        self.assertIn("wave 1: 1.1 (1.1 held: waits for the owner)\n", out)
        self.assertIn("1.2 held: behind a task that waits; 1.3 held: behind a task that waits",
                      out)
        code, out = self.run_cmd("--write", "1")
        self.assertEqual(code, 1)
        self.assertIn("every task of the wave waits for the owner", out)
        code, out = self.run_cmd("--write", "2")
        self.assertEqual(code, 0, out)
        with open(os.path.join(self.root, ".claude/wave"), encoding="utf-8") as f:
            self.assertEqual(list(json.load(f)["tasks"]), ["1.4"])
        gh_wave.answered(self.root, "ch", "1.1")
        self.assertFalse(os.path.exists(os.path.join(self.root, ".claude/waiting.json")))
        self.assertNotIn("held", self.run_cmd()[1])

    def test_a_wait_of_another_change_is_ignored(self):
        gh_wave.wait(self.root, "other", "1.1", "?", "2026-12-19T10:00:00")
        self.assertNotIn("held", self.run_cmd()[1])

    def test_a_parallel_wave_gets_a_worktree_per_task(self):
        code, out = self.run_cmd("--write", "2")
        self.assertEqual(code, 1)
        self.assertIn("not the root of a git repository", out)
        self.write("src/money.py", "money\n")
        self.git("init", "-q")
        self.git("add", "src")
        self.git("commit", "-qm", "base")
        code, out = self.run_cmd("--write", "2")
        self.assertEqual(code, 0, out)
        for task in ("1.2", "1.3", "1.4"):
            self.assertIn(f"  worktree {task}: .claude/worktrees/gh-wave-2-", out)
        with open(os.path.join(self.root, ".claude/wave"), encoding="utf-8") as f:
            trees = json.load(f)["trees"]
        for tree in trees.values():
            self.assertTrue(os.path.isfile(os.path.join(
                self.root, ".claude/worktrees", tree["name"], "src/money.py")))
        code, out = self.run_cmd("--clear")
        self.assertEqual(code, 1)  # nothing merged yet: the worktrees stay
        self.assertIn("FAIL", out)
        self.assertEqual(self.run_cmd("--clear", "--force")[0], 0)
        self.assertFalse(os.path.exists(os.path.join(self.root, ".claude/worktrees")))
        self.assertFalse(os.path.exists(os.path.join(self.root, ".claude/wave")))

if __name__ == "__main__":
    unittest.main()
