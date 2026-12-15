"""Tests for vendor_usage.py. Run: python3 -I -m unittest discover -s tools"""
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vendor_usage as vu  # noqa: E402


def write(root, rel, text):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def run(root, *extra):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = vu.main(["--root", root, *extra])
    return code, out.getvalue() + err.getvalue()


GUIDE_ALL = ("mattpocock/skills/tdd\nup/reference/wait-what\nkarpathy/\n"
             "tob/agents/poc-builder.md\ntob/hooks\n")


class VendorUsageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        v = vu.VENDOR
        write(self.root, v + "/mattpocock/plugins/mattpocock/skills/tdd/SKILL.md", "# tdd\n")
        write(self.root, v + "/up/reference/wait-what/SKILL.md", "# ww\n")
        write(self.root, v + "/karpathy/SKILL.md", "# k\n")
        write(self.root, v + "/tob/plugins/tob/agents/poc-builder.md", "# poc\n")
        write(self.root, v + "/tob/plugins/tob/hooks/hooks.json", "{}\n")
        write(self.root, vu.GUIDE, GUIDE_ALL)
        self.allow = mock.patch.object(vu, "ALLOW", {"tob/plugins/tob/hooks": "off"})
        self.allow.start()

    def tearDown(self):
        self.allow.stop()
        self.tmp.cleanup()

    def use_all(self):
        write(self.root, vu.TEMPLATE + "/agents/a.md",
              "Use the `mattpocock:tdd` skill.\nRead reference/wait-what/SKILL.md.\n"
              "Rules from .claude/gh/vendor/karpathy/.\nBrief: agents/poc-builder.md.\n")

    def test_all_used_and_documented_passes(self):
        self.use_all()
        code, out = run(self.root)
        self.assertEqual(code, 0, out)
        self.assertIn("vendor_usage: ok", out)

    def test_unused_unit_fails(self):
        write(self.root, vu.TEMPLATE + "/agents/a.md", "Use the `mattpocock:tdd` skill.\n")
        code, out = run(self.root)
        self.assertEqual(code, 1)
        self.assertIn("up/reference/wait-what", out)
        self.assertIn("karpathy", out)

    def test_backtick_name_counts_as_use(self):
        write(self.root, vu.TEMPLATE + "/skills/x/SKILL.md",
              "the `tdd` skill; reference/wait-what; vendor/karpathy; `poc-builder`\n")
        self.assertEqual(run(self.root)[0], 0)

    def test_undocumented_unit_fails(self):
        self.use_all()
        write(self.root, vu.GUIDE, GUIDE_ALL.replace("karpathy/\n", ""))
        code, out = run(self.root)
        self.assertEqual(code, 1)
        self.assertIn("karpathy", out)

    def test_missing_guide_fails(self):
        self.use_all()
        os.remove(os.path.join(self.root, vu.GUIDE))
        self.assertEqual(run(self.root)[0], 1)

    def test_stale_allow_entry_fails(self):
        self.use_all()
        with mock.patch.object(vu, "ALLOW", {"tob/plugins/tob/hooks": "off",
                                             "nope/plugins/*/agents/x": "typo"}):
            code, out = run(self.root)
        self.assertEqual(code, 1)
        self.assertIn("stale ALLOW entry: nope/plugins/*/agents/x", out)

    def test_tests_vendor_and_third_party_do_not_count(self):
        write(self.root, vu.TEMPLATE + "/gh/scripts/test_x.py", "mattpocock:tdd\n")
        write(self.root, vu.TEMPLATE + "/THIRD_PARTY.md", "reference/wait-what vendor/karpathy\n")
        write(self.root, vu.VENDOR + "/up/NOTICE.md", "agents/poc-builder.md\n")
        code, out = run(self.root)
        self.assertEqual(code, 1)
        for name in ("skills/tdd", "wait-what", "karpathy", "poc-builder"):
            self.assertIn(name, out)

    def test_list_prints_every_unit(self):
        code, out = run(self.root, "--list")
        self.assertEqual(code, 0)
        self.assertIn("karpathy\tuse: vendor/karpathy\tguide: karpathy/", out)
        self.assertIn("tob/plugins/tob/hooks\tuse: tob/hooks\tguide: tob/hooks", out)


if __name__ == "__main__":
    unittest.main()
