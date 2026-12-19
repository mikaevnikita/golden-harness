"""Tests for session_start.py."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "session_start.py")


class SessionStartTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, text):
        path = os.path.join(self.root, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def run_hook(self):
        env = dict(os.environ, CLAUDE_PROJECT_DIR=self.root)
        return subprocess.run([sys.executable, "-I", SCRIPT], capture_output=True, text=True,
                              env=env, check=True).stdout

    def test_an_open_unlock_of_the_guard_comes_first_and_a_stale_one_closes(self):
        unlock = {"stage": "build:green", "paths": ["src/*"], "lifted": {},
                  "entries": [{"reason": "go on", "by": "owner", "time": "t"}]}
        self.write(".claude/phase", "build:green\n")
        self.write(".claude/guard-unlock.json", json.dumps(unlock))
        first = self.run_hook().splitlines()[0]
        self.assertTrue(first.startswith("!!! GUARD UNLOCKED"), first)
        self.assertIn('"go on"', first)
        self.write(".claude/phase", "build:review\n")
        self.assertIn("Guard unlock closed", self.run_hook().splitlines()[0])
        self.assertFalse(os.path.exists(os.path.join(self.root, ".claude/guard-unlock.json")))

    def test_without_state(self):
        out = self.run_hook()
        self.assertIn("Workflow stage: missing", out)
        self.assertIn("Active change: none", out)

    def test_full_state(self):
        c = "openspec/changes/add-pay"
        self.write(".claude/phase", "build:red\n")
        self.write(".claude/change", "add-pay\n")
        self.write(".claude/fix-round", "1\n")
        self.write(f"{c}/proposal.md", "## Why\nx\n## Lane\n<!-- S | M | L -->\nM - new behaviour\n")
        self.write(f"{c}/test-plan.md", "## Build mode\n<!-- iteratively or at-once -->\nat-once\n")
        self.write(f"{c}/tasks.md", "- [x] 1.1 a\n- [ ] 1.2 second task\n- [ ] 1.3 c\n")
        out = self.run_hook()
        self.assertIn("lane: medium; build mode: at-once; fix round: 1", out)
        self.assertIn("Lane medium: owner stops plan review, acceptance; size 3-8 tasks", out)
        self.assertIn("Tasks: 1/3 done. Next: 1.2 second task", out)

    def test_tasks_waiting_for_the_owner_are_named(self):
        self.write(".claude/phase", "build:green\n")
        self.write(".claude/change", "add-pay\n")
        self.write(".claude/waiting.json", json.dumps(
            {"change": "add-pay", "tasks": {"1.2": {"question": "Which folder?", "since": "t"}}}))
        self.assertIn("Waiting for the owner: 1.2: Which folder?", self.run_hook())
        self.write(".claude/waiting.json", json.dumps({"change": "other", "tasks": {"1.2": {}}}))
        self.assertNotIn("Waiting for the owner", self.run_hook())

    def test_background_drafts_are_named(self):
        c = "openspec/changes/add-pay"
        self.write(".claude/phase", "shape\n")
        self.write(".claude/change", "add-pay\n")
        self.write(f"{c}/notes/drafts/design.md", "x")
        self.write(f"{c}/notes/drafts/test-plan.md", "x")
        self.assertIn(f"{c}/notes/drafts/ (design.md, test-plan.md)", self.run_hook())
        self.write(".claude/phase", "verify\n")
        out = self.run_hook()
        self.assertNotIn("notes/drafts", out)
        self.assertNotIn("Release drafts", out)
        self.write("docs/release/add-pay/drafts/pr.md", "x")
        self.assertIn("Release drafts: docs/release/add-pay/drafts/ (pr.md)", self.run_hook())

    def test_owner_settings_and_recorded_defaults_are_printed(self):
        self.write(".claude/gh/defaults.ini", "[owner]\nchat = ru  ; x\ndocuments = en\n"
                   "commits = ru\nchannel = terminal\n[quality]\ntdd_cycle = test\ncoverage_other = 80\n")
        out = self.run_hook()
        self.assertIn("Languages: chat ru; documents en; commits ru; code en. Owner channel: terminal.", out)
        self.assertIn("Quality (project defaults): TDD cycle test; unit tests domain; coverage "
                      "domain 100%, other 80%; mutation 60%; integration yes; "
                      "stages: security autotests.", out)

    def test_models_are_printed(self):
        self.assertIn("Models: not chosen yet", self.run_hook())
        self.write(".claude/gh/defaults.ini", "[models]\npreset = economy\n")
        self.write(".claude/gh/PROJECT.md", "## Rule packs\n\n@rules/domain/crypto/keys.md\n")
        out = self.run_hook()
        self.assertIn("Models (economy): opus/high: reviewer, security-auditor;", out)
        self.assertIn("Domain boost (domain/crypto/keys)", out)

    def test_components_and_rule_packs_are_printed(self):
        self.write(".claude/gh/PROJECT.md", "## Components\n\n| Name | Path | Profile | Rule packs |\n"
                   "|---|---|---|---|\n| <name> | <path> | <profile> | <packs> |\n"
                   "| api | `services/api/` | backend | common/observability |\n"
                   "| web | `web/` | web | web/a11y |\n\n## Rule packs\n\n"
                   "@rules/common/observability.md\n@rules/web/a11y.md\n")
        out = self.run_hook()
        self.assertIn("Components: api (backend, services/api/), web (web, web/). "
                      "Rule packs enabled: 2", out)

    def test_components_not_set_yet(self):
        self.assertIn("Components: not set yet", self.run_hook())

    def test_new_project_points_to_gh_shape(self):
        self.write(".claude/phase", "init\n")
        out = self.run_hook()
        self.assertIn("Owner settings: not set; /gh-shape asks", out)
        self.assertIn("built-in defaults (recorded after the first plan review)", out)
        self.assertIn("Skeleton: not built yet", out)
        self.assertIn("Workflow not set up yet: run /gh-shape", out)
        self.assertIn("/gh-tour gives a guided tour of existing code", out)

    def test_skeleton_is_built_once_code_paths_are_set(self):
        self.write(".claude/gh/paths.ini", "[paths]\ncode = src/*  ; x\n")
        self.assertIn("Skeleton: built.", self.run_hook())

    def test_broken_defaults_do_not_break_the_hook(self):
        self.write(".claude/gh/defaults.ini", "no section header\n")
        self.assertIn("Workflow stage", self.run_hook())

    def test_change_decisions_win_and_looser_values_are_named(self):
        self.write(".claude/gh/defaults.ini", "[quality]\nmutation = 60\n")
        self.write(".claude/phase", "build:green\n")
        self.write(".claude/change", "add-x\n")
        rows = {"process.tdd_cycle": "task", "tests.scope": "domain",
                "tests.coverage_domain": "100", "tests.coverage_other": "0",
                "tests.mutation": "40", "tests.integration": "yes", "stages.security": "yes",
                "stages.autotests": "no", "stages.load": "no"}
        self.write("openspec/changes/add-x/test-plan.md", "## Quality decisions\n\n"
                   + "".join(f"| {k} | {v} | prototype |\n" for k, v in rows.items()))
        out = self.run_hook()
        self.assertIn("Quality (change's Quality decisions)", out)
        self.assertIn("mutation 40%", out)
        self.assertIn("Looser than the project default: tests.mutation = 40", out)

    def test_bug_lane_from_skip_specs(self):
        self.write(".claude/phase", "build:red\n")
        self.write(".claude/change", "fix-x\n")
        self.write("openspec/changes/fix-x/.openspec.yaml", "schema: tdd-clean\nskip_specs: true\n")
        out = self.run_hook()
        self.assertIn("lane: bug;", out)
        self.assertIn("tasks.md not written yet", out)

    def test_chore_lane_shows_one_stop_and_the_resume_command(self):
        self.write(".claude/phase", "build:green\n")
        self.write(".claude/change", "chore-x\n")
        self.write("openspec/changes/chore-x/.openspec.yaml", "schema: tdd-clean\nskip_specs: true\n")
        self.write("openspec/changes/chore-x/proposal.md", "## Lane\nchore - bump ruff\n")
        out = self.run_hook()
        self.assertIn("lane: chore;", out)
        self.assertIn("Lane chore: owner stops acceptance; size 1-3 tasks", out)
        self.assertIn("verify off", out)
        self.assertIn("continue with /gh-chore", out)

    def test_old_lane_letter_q_reads_as_small(self):
        self.write(".claude/phase", "shape\n")
        self.write(".claude/change", "tweak\n")
        self.write("openspec/changes/tweak/proposal.md", "## Lane\n**Q** - one hour\n")
        out = self.run_hook()
        self.assertIn("lane: small;", out)
        self.assertNotIn("hour", out)
        self.assertIn("plan-checker off; verify trace", out)


if __name__ == "__main__":
    unittest.main()
