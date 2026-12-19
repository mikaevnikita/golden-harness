"""Tests for gh_guard.py. Run: python3 -I -m unittest discover -s .claude/gh/scripts"""
import io
import json
import os
import sys
import tempfile
import unittest
import unittest.mock
from contextlib import redirect_stderr, redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gh_guard  # noqa: E402
import gh_install  # noqa: E402
import gh_phase  # noqa: E402

# The template's settings.json. An install merges it into .claude/settings.local.json and does
# not copy it, so in a project the tests that read it are skipped (they run in golden-harness).
TEMPLATE_SETTINGS = os.path.join(HERE, "..", "..", "settings.json")
IN_TEMPLATE = os.path.isfile(TEMPLATE_SETTINGS)
NOT_IN_TEMPLATE = "the template's settings.json is not installed in a project"
USER_DENY = "Bash(rm -rf *)"


class GuardUnlockTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.realpath(self.tmp.name)
        self.write(".claude/phase", "build:green\n")
        self.settings = {"permissions": {"deny": [USER_DENY, *gh_guard.DENY_RULES]}}
        self.write(".claude/settings.local.json", json.dumps(self.settings))
        env = unittest.mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": self.root})
        env.start()
        self.addCleanup(env.stop)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, text):
        path = os.path.join(self.root, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def read(self, name):
        try:
            with open(os.path.join(self.root, name), encoding="utf-8") as f:
                return f.read()
        except FileNotFoundError:
            return None

    def run_main(self, *argv, module=gh_guard):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = module.main(list(argv))
        return code, out.getvalue() + err.getvalue()

    def deny(self):
        return json.loads(self.read(".claude/settings.local.json"))["permissions"]["deny"]

    def test_unlock_records_who_when_why_which_paths_and_stage(self):
        code, out = self.run_main("unlock", "--paths", "./src/*", "--reason", "owner: go on")
        self.assertEqual(code, 0, out)
        data = json.loads(self.read(gh_guard.UNLOCK_FILE))
        self.assertEqual(data["paths"], ["src/*"])
        self.assertEqual(data["stage"], "build:green")
        entry = data["entries"][0]
        self.assertEqual(entry["reason"], "owner: go on")
        self.assertTrue(entry["by"] and entry["time"])
        log = [json.loads(l) for l in self.read(gh_guard.LOG_FILE).splitlines()]
        self.assertEqual(log[-1]["action"], "unlock")
        self.assertTrue(gh_guard.covers(gh_guard.active(self.root), "src/a/b.py"))
        self.assertFalse(gh_guard.covers(gh_guard.active(self.root), "tests/t.py"))

    def test_unlock_needs_paths_and_the_owners_words(self):
        self.assertEqual(self.run_main("unlock", "--paths", "src/*")[0], 1)
        self.assertEqual(self.run_main("unlock", "--paths", "src/*", "--reason", " ")[0], 1)
        self.assertIsNone(self.read(gh_guard.UNLOCK_FILE))

    def test_status_and_lock(self):
        self.assertIn("locked", self.run_main("status")[1])
        self.run_main("unlock", "--paths", "src/*", "--reason", "x")
        self.assertIn("GUARD UNLOCKED", self.run_main("status")[1])
        self.assertIn("src/*", self.run_main("status", "--short")[1])
        self.assertEqual(self.run_main("lock")[0], 0)
        self.assertIsNone(self.read(gh_guard.UNLOCK_FILE))
        self.assertEqual(self.run_main("status", "--short")[1], "")

    def test_unlock_lifts_only_the_deny_rules_its_paths_touch_and_lock_restores_them(self):
        code, out = self.run_main("unlock", "--paths", ".claude/hooks/guard_paths.py",
                                  "--reason", "x")
        self.assertIn("no restart is needed", out)
        self.assertNotIn("Edit(/.claude/hooks/**)", self.deny())
        self.assertIn("Edit(/.claude/gh/scripts/**)", self.deny())
        self.assertIn(USER_DENY, self.deny())
        self.run_main("lock")
        self.assertEqual(sorted(self.deny()), sorted(self.settings["permissions"]["deny"]))

    def test_a_star_unlock_lifts_every_deny_rule(self):
        self.run_main("unlock", "--paths", "*", "--reason", "the guard is broken")
        self.assertEqual(self.deny(), [USER_DENY])
        self.run_main("lock")
        self.assertEqual(self.deny(), [USER_DENY, *gh_guard.DENY_RULES])

    def test_a_stage_change_closes_the_unlock_and_restores_the_deny_rules(self):
        self.run_main("unlock", "--paths", "*", "--reason", "x")
        code, out = self.run_main("set", "build:review", module=gh_phase)
        self.assertEqual(code, 0, out)
        self.assertIn("Guard unlock closed", out)
        self.assertIsNone(self.read(gh_guard.UNLOCK_FILE))
        self.assertEqual(self.deny(), [USER_DENY, *gh_guard.DENY_RULES])
        self.assertEqual(json.loads(self.read(gh_guard.LOG_FILE).splitlines()[-1])["action"], "lock")

    def test_an_unlock_of_an_earlier_stage_is_not_active(self):
        self.run_main("unlock", "--paths", "src/*", "--reason", "x")
        self.write(".claude/phase", "build:review\n")
        self.assertIsNone(gh_guard.active(self.root))
        self.assertIn("closed", gh_guard.close_if_stage_changed(self.root))
        self.assertIsNone(self.read(gh_guard.UNLOCK_FILE))

    def test_the_deny_rules_are_the_same_everywhere(self):
        self.assertEqual(gh_install.OUR_DENY, gh_guard.DENY_RULES)
        if IN_TEMPLATE:
            with open(TEMPLATE_SETTINGS, encoding="utf-8") as f:
                template = json.load(f)["permissions"]["deny"]
            self.assertEqual(tuple(template), gh_guard.DENY_RULES)


@unittest.skipUnless(IN_TEMPLATE, NOT_IN_TEMPLATE)
class InstallerDenyTests(unittest.TestCase):
    def setUp(self):
        with open(TEMPLATE_SETTINGS, encoding="utf-8") as f:
            self.ours = json.load(f)

    def test_merge_keeps_the_users_deny_rules_and_unmerge_removes_only_ours(self):
        own = {"permissions": {"deny": [USER_DENY], "allow": ["Bash(ls)"]}}
        merged, added = gh_install.merge_settings(own, self.ours)
        self.assertEqual(merged["permissions"]["deny"], [USER_DENY, *gh_install.OUR_DENY])
        self.assertTrue(any("deny rules" in a for a in added))
        again, added = gh_install.merge_settings(merged, self.ours)
        self.assertEqual(again["permissions"]["deny"], merged["permissions"]["deny"])
        self.assertEqual(gh_install.unmerge_settings(merged)["permissions"],
                         {"deny": [USER_DENY], "allow": ["Bash(ls)"]})
        self.assertNotIn("permissions", gh_install.unmerge_settings(
            gh_install.merge_settings({}, self.ours)[0]))

    def test_merge_leaves_out_rules_an_open_unlock_lifted(self):
        lifted = ("Edit(/.claude/hooks/**)",)
        merged, _ = gh_install.merge_settings({}, self.ours, lifted)
        self.assertNotIn(lifted[0], merged["permissions"]["deny"])

    def test_merge_updates_the_failure_mode_of_our_hooks_already_there(self):
        old = json.loads(json.dumps(self.ours))
        for groups in old["hooks"].values():
            for g in groups:
                for h in g["hooks"]:
                    h.pop("timeout", None)
                    h.pop("onFailure", None)
        merged, added = gh_install.merge_settings(old, self.ours)
        pre = [h for g in merged["hooks"]["PreToolUse"] for h in g["hooks"]]
        self.assertTrue(all(h.get("onFailure") == "block" and h.get("timeout") for h in pre))
        self.assertIn("hook timeouts and failure mode", added)
        self.assertEqual(len(merged["hooks"]["PreToolUse"]), len(self.ours["hooks"]["PreToolUse"]))


if __name__ == "__main__":
    unittest.main()
