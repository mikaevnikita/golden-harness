"""Tests for junit_report.py: reports in the style of several runners."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import junit_report  # noqa: E402

# One report per runner, shaped as the runner writes it (trimmed to what matters).
REPORTS = {
    "pytest.xml": """<?xml version="1.0" encoding="utf-8"?>
<testsuites><testsuite name="pytest" tests="3">
  <testcase classname="tests.payments.test_daily_limit" name="test_accepts_payment_at_the_limit"/>
  <testcase classname="tests.payments.test_daily_limit.TestOver" name="test_rejects_over[eur]"/>
  <testcase classname="tests.payments.test_daily_limit.TestOver" name="test_rejects_over[usd]"/>
  <testcase classname="tests.payments.test_other" name="test_same_name_elsewhere"/>
</testsuite></testsuites>""",
    "vitest.xml": """<testsuites name="vitest tests">
  <testsuite name="src/cart.test.ts">
    <testcase classname="src/cart.test.ts" name="cart &gt; adds an item to an empty cart"/>
  </testsuite></testsuites>""",
    "jest.xml": """<testsuites name="jest tests">
  <testsuite name="Checkout">
    <testcase classname="Checkout rejects an empty basket" name="Checkout rejects an empty basket"
              file="web/src/checkout.test.tsx"/>
    <testcase classname="Basket shows the total" name="Basket shows the total"/>
  </testsuite></testsuites>""",
    "playwright.xml": """<testsuites>
  <testsuite name="orders.spec.ts" hostname="chromium">
    <testcase name="orders › rejects an order when the quantity is zero"
              classname="orders.spec.ts"/>
    <testcase name="orders › shows the history" classname="orders.spec.ts">
      <skipped/></testcase>
  </testsuite></testsuites>""",
    "go.xml": """<testsuites>
  <testsuite name="example.com/shop/internal/pay" tests="3">
    <testcase classname="example.com/shop/internal/pay" name="TestRejectsOverTheLimit"/>
    <testcase classname="example.com/shop/internal/pay" name="TestRejectsOverTheLimit/zero"/>
    <testcase classname="example.com/shop/internal/pay" name="TestRefund">
      <failure message="Failed">limit_test.go:40: want 0</failure></testcase>
  </testsuite></testsuites>""",
    "nextest.xml": """<testsuites name="nextest-run">
  <testsuite name="shop">
    <testcase name="limit::tests::rejects_over_the_limit" classname="shop"/>
  </testsuite>
  <testsuite name="shop::orders">
    <testcase name="accepts_an_order" classname="shop::orders"/>
  </testsuite></testsuites>""",
    "gradle.xml": """<testsuite name="com.shop.LimitTest" tests="1">
  <testcase name="rejectsOverTheLimit()" classname="com.shop.LimitTest"/>
  <testcase name="acceptsAtTheLimit(int)[1]" classname="com.shop.LimitTest"/>
</testsuite>""",
    "dotnet.xml": """<testsuites><testsuite name="Shop.Tests.dll">
  <testcase classname="Shop.Tests.LimitTests" name="RejectsOverTheLimit"/>
</testsuite></testsuites>""",
    "phpunit.xml": """<testsuites><testsuite name="Tests\\LimitTest" file="/repo/tests/LimitTest.php">
  <testcase name="testRejectsOver with data set #0" class="Tests\\LimitTest"
            classname="Tests.LimitTest" file="/repo/tests/LimitTest.php"/>
  <testcase name="testRejectsOver with data set #1" class="Tests\\LimitTest"
            classname="Tests.LimitTest" file="/repo/tests/LimitTest.php"/>
</testsuite></testsuites>""",
    "rspec.xml": """<testsuite name="rspec" tests="1">
  <testcase classname="spec.limit_spec" name="Limit rejects a payment over the limit"
            file="./spec/limit_spec.rb"/>
</testsuite>""",
    "xunit-ns.xml": """<testsuites xmlns="urn:example">
  <testsuite name="ns"><testcase classname="ns.case_test" name="errors_out">
    <error message="x"/></testcase></testsuite></testsuites>""",
}


class JunitReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        for name, xml in REPORTS.items():
            sub = os.path.join(cls.tmp.name, "nested" if name.startswith("go") else "")
            os.makedirs(sub, exist_ok=True)
            with open(os.path.join(sub, name), "w", encoding="utf-8") as f:
                f.write(xml)
        cls.cases, cls.files, cls.errors = junit_report.load(cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def outcome(self, path, name):
        return junit_report.outcome(self.cases, path, name)

    def test_reads_every_report_in_the_folder_and_below(self):
        self.assertEqual(self.errors, [])
        self.assertEqual(len(self.files), len(REPORTS))

    def test_matches_each_runners_naming_style(self):
        passed = {
            "pytest": ("tests/payments/test_daily_limit.py", "test_accepts_payment_at_the_limit"),
            "pytest class and parameters": ("tests/payments/test_daily_limit.py",
                                            "test_rejects_over"),
            "vitest": ("src/cart.test.ts", "adds an item to an empty cart"),
            "jest with file attribute": ("web/src/checkout.test.tsx", "rejects an empty basket"),
            "playwright": ("e2e/orders.spec.ts", "rejects an order when the quantity is zero"),
            "go": ("internal/pay/limit_test.go", "TestRejectsOverTheLimit"),
            "go subtest": ("internal/pay/limit_test.go", "TestRejectsOverTheLimit/zero"),
            "nextest unit": ("src/limit.rs", "rejects_over_the_limit"),
            "nextest integration": ("tests/orders.rs", "accepts_an_order"),
            "gradle": ("src/test/java/com/shop/LimitTest.java", "rejectsOverTheLimit"),
            "gradle parameterized": ("src/test/java/com/shop/LimitTest.java",
                                     "acceptsAtTheLimit"),
            "dotnet": ("Shop.Tests/LimitTests.cs", "RejectsOverTheLimit"),
            "phpunit data sets": ("tests/LimitTest.php", "testRejectsOver"),
            "rspec": ("spec/limit_spec.rb", "rejects a payment over the limit"),
        }
        for runner, (path, name) in passed.items():
            with self.subTest(runner=runner):
                self.assertEqual(self.outcome(path, name), "passed")

    def test_reports_failed_skipped_and_errored_tests(self):
        self.assertEqual(self.outcome("internal/pay/refund_test.go", "TestRefund"), "failed")
        self.assertEqual(self.outcome("e2e/orders.spec.ts", "shows the history"), "skipped")
        self.assertEqual(self.outcome("ns/case_test.py", "errors_out"), "failed")

    def test_a_test_missing_from_the_reports_is_absent(self):
        self.assertEqual(self.outcome("tests/payments/test_daily_limit.py",
                                      "test_rejects_under"), "absent")

    def test_a_same_named_test_in_another_file_does_not_count(self):
        self.assertEqual(self.outcome("tests/payments/test_daily_limit.py",
                                      "test_same_name_elsewhere"), "absent")
        self.assertEqual(self.outcome("web/src/other.test.tsx", "rejects an empty basket"),
                         "absent")

    def test_a_case_tied_to_no_file_does_not_count(self):
        # jest-junit without addFileAttribute: the classname is only the titles
        self.assertEqual(self.outcome("web/src/summary.test.tsx", "shows the total"), "absent")

    def test_a_longer_name_ending_in_other_words_does_not_match(self):
        self.assertEqual(self.outcome("tests/payments/test_daily_limit.py",
                                      "at_the_limit"), "absent")

    def test_words_drop_parameters(self):
        self.assertEqual(junit_report.words("rejectsOver(int)[1]"), ["rejectsover"])
        self.assertEqual(junit_report.words("test_x[a-b]"), ["test", "x"])
        self.assertEqual(junit_report.words("testY with data set #3"), ["testy"])

    def test_owner_accepted_no_report(self):
        plan = "## Tests\n\n## Test results\n<!-- - none: x -->\n- none: no runner writes one\n"
        self.assertEqual(junit_report.accepted_none(plan), (True, "no runner writes one"))
        self.assertEqual(junit_report.accepted_none("## Test results\n<!-- - none: x -->\n"),
                         (False, ""))
        self.assertEqual(junit_report.accepted_none("## Test results\n- none\n"), (True, ""))

    def test_a_file_that_is_not_junit_is_an_error(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "coverage.xml"), "w", encoding="utf-8") as f:
                f.write("<coverage/>")
            _, files, errors = junit_report.load(d)
        self.assertEqual(len(files), 1)
        self.assertIn("not a JUnit XML report (root <coverage>)", errors[0])


class ClearTests(unittest.TestCase):
    def test_clear_drops_old_reports_and_keeps_other_files(self):
        with tempfile.TemporaryDirectory() as root:
            folder = os.path.join(root, "docs", "build", "ch", "junit", "test")
            os.makedirs(os.path.join(folder, "e2e"))
            for name in ("unit.xml", "e2e/old.xml", "notes.txt"):
                with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
                    f.write("x")
            junit_report.clear("docs/build/ch/junit/test", root)
            left = sorted(os.path.relpath(os.path.join(d, n), folder)
                          for d, _, names in os.walk(folder) for n in names)
        self.assertEqual(left, ["notes.txt"])

    def test_clear_creates_the_folder(self):
        with tempfile.TemporaryDirectory() as root:
            junit_report.clear(os.path.join(root, "docs/build/x/junit/test"), root)
            self.assertTrue(os.path.isdir(os.path.join(root, "docs/build/x/junit/test")))

    def test_clear_refuses_a_folder_outside_docs_build(self):
        with tempfile.TemporaryDirectory() as root:
            for bad in ("", ".", "docs/build", "src", "docs/build/../../x"):
                with self.subTest(folder=bad), self.assertRaises(SystemExit):
                    junit_report.clear(bad, root)


if __name__ == "__main__":
    unittest.main()
