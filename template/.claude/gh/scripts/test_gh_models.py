"""Tests for gh_models.py."""
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gh_models  # noqa: E402
import gh_quality  # noqa: E402

AGENT = "---\nname: {n}\ndescription: d\ntools: Read\nmodel: inherit\n---\nBody {n}.\n"


class GhModelsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        for step in gh_models.STEPS:
            if step not in gh_models.NOT_AGENTS:
                self.write(f".claude/agents/{step}.md", AGENT.format(n=step))
        self.write(".claude/settings.json", json.dumps({"hooks": {"x": 1}}))
        self.write(".claude/gh/defaults.ini", "[owner]\nchat = ru\n[quality]\nmutation = 70\n")
        self.write(".claude/gh/PROJECT.md", "## Rule packs\n\n@rules/common/observability.md\n")

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, text):
        path = os.path.join(self.root, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def read(self, name):
        with open(os.path.join(self.root, name), encoding="utf-8") as f:
            return f.read()

    def run_cli(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = gh_models.main([*args, "--root", self.root])
        return code, out.getvalue()

    def fintech(self):
        self.write(".claude/gh/PROJECT.md", "## Rule packs\n\n@rules/domain/fintech/money-ledger.md\n")

    def test_presets_match_the_approved_table(self):
        b, m, e = (gh_models.PRESETS[k] for k in ("balanced", "max", "economy"))
        self.assertNotIn("main", b)  # the main session's model is the owner's own
        self.assertEqual(b["implementer"], "sonnet/medium")
        self.assertEqual(b["check-perf"], "haiku/medium")
        self.assertEqual(m["reviewer"], "fable/high")
        self.assertEqual(m["test-writer"], "opus/medium")
        self.assertEqual(m["check-autotests"], "sonnet/medium")
        self.assertEqual(e["security-auditor"], "sonnet/high")
        self.assertEqual(e["check-acceptance"], "haiku/medium")
        # the main session's writers: the planner thinks, the skeleton builder writes
        self.assertEqual((b["planner"], m["planner"], e["planner"]),
                         ("opus/high", "fable/high", "sonnet/high"))
        self.assertEqual((b["skeleton-builder"], m["skeleton-builder"], e["skeleton-builder"]),
                         ("sonnet/high", "opus/high", "sonnet/high"))
        self.assertEqual(set(b), set(m))
        self.assertEqual(set(b), set(e))

    def test_preset_writes_agents_settings_and_ini(self):
        code, out = self.run_cli("preset", "balanced")
        self.assertEqual(code, 0, out)
        agent = self.read(".claude/agents/reviewer.md")
        self.assertIn("tools: Read\nmodel: opus\neffort: high\nautoCompactWindow: 200000\n---\n"
                      "Body reviewer.", agent)
        self.assertNotIn("inherit", agent)
        settings = json.loads(self.read(".claude/settings.json"))
        self.assertEqual(settings, {"hooks": {"x": 1}, "autoCompactWindow": 400000})
        ini = self.read(".claude/gh/defaults.ini")
        self.assertIn("[models]\npreset = balanced", ini)
        self.assertIn("mutation = 70", ini)
        self.assertEqual(self.run_cli("check")[0], 0)

    def test_a_main_model_written_before_3_0_is_ignored(self):
        self.run_cli("preset", "balanced")
        self.write(".claude/gh/defaults.ini",
                   self.read(".claude/gh/defaults.ini").replace("preset = balanced",
                                                                "preset = custom\nmain = opus/high"))
        self.assertEqual(gh_models.load(self.root)[2], [])
        self.assertEqual(self.run_cli("check")[0], 0)
        self.assertEqual(self.run_cli("set", "main", "opus/high")[0], 1)

    def test_quality_ignores_the_models_section(self):
        self.run_cli("preset", "max")
        values, problems, recorded = gh_quality.load(self.root)
        self.assertEqual(problems, [])
        self.assertFalse(any(k.startswith("models.") for k in values))

    def test_domain_boost_per_preset(self):
        self.fintech()
        expected = {"balanced": "fable/high", "max": "fable/high", "economy": "opus/high"}
        for preset, value in expected.items():
            self.run_cli("preset", preset)
            values = gh_models.effective(self.root)[0]
            self.assertEqual(values["reviewer"], value, preset)
            self.assertEqual(values["security-auditor"], value, preset)
            self.assertIn(f"model: {value.split('/')[0]}",
                          self.read(".claude/agents/security-auditor.md"))
            self.assertNotEqual(values["implementer"], value)

    def test_boost_never_lowers_a_step(self):
        self.fintech()
        self.run_cli("preset", "economy")
        self.run_cli("set", "reviewer", "fable/max")
        self.assertEqual(gh_models.effective(self.root)[0]["reviewer"], "fable/max")

    def test_set_makes_the_preset_custom_and_keeps_the_rest(self):
        self.run_cli("preset", "economy")
        code, out = self.run_cli("set", "implementer", "opus/high")
        self.assertEqual(code, 0, out)
        values, preset, _ = gh_models.load(self.root)
        self.assertEqual(preset, "custom")
        self.assertEqual(values["implementer"], "opus/high")
        self.assertEqual(values["check-acceptance"], "haiku/medium")
        self.assertIn("model: opus\neffort: high", self.read(".claude/agents/implementer.md"))

    def test_invalid_values_are_refused(self):
        for step, value in [("implementer", "gpt/high"), ("implementer", "opus"),
                            ("nobody", "opus/high"), ("main", "opus/max"),
                            ("escalation", "opus/high")]:
            code, out = self.run_cli("set", step, value)
            self.assertEqual(code, 1, (step, value))
            self.assertIn("gh-models:", out)

    def test_check_finds_a_drifted_agent(self):
        self.run_cli("preset", "balanced")
        path = ".claude/agents/implementer.md"
        self.write(path, self.read(path).replace("model: sonnet", "model: haiku"))
        code, out = self.run_cli("check")
        self.assertEqual(code, 1)
        self.assertIn("implementer.md: haiku/medium instead of sonnet/medium", out)

    def test_get_escalation_and_explore_model(self):
        self.run_cli("preset", "max")
        self.assertEqual(self.run_cli("get", "escalation")[1].strip(), "fable")
        self.assertEqual(self.run_cli("get", "explore-model")[1].strip(), "opus")

    def test_windows_per_preset(self):
        expected = {"economy": (200_000, 100_000), "balanced": (400_000, 200_000),
                    "max": (400_000, 200_000)}
        for preset, (main, agent) in expected.items():
            code, out = self.run_cli("preset", preset)
            self.assertEqual(code, 0, out)
            settings = json.loads(self.read(".claude/settings.json"))
            self.assertEqual(settings["autoCompactWindow"], main, preset)
            for step in ("test-writer", "reviewer", "check-perf"):
                self.assertIn(f"autoCompactWindow: {agent}\n",
                              self.read(f".claude/agents/{step}.md"), (preset, step))
            self.assertEqual(self.run_cli("check")[0], 0, preset)

    def test_window_sets_one_step_and_keeps_the_preset(self):
        self.run_cli("preset", "economy")
        code, out = self.run_cli("window", "reviewer", "300k")
        self.assertEqual(code, 0, out)
        self.assertEqual(gh_models.load(self.root)[1], "economy")
        windows = gh_models.effective_windows(self.root)[0]
        self.assertEqual(windows["reviewer"], 300_000)
        self.assertEqual(windows["implementer"], 100_000)
        self.assertEqual(windows["main"], 200_000)
        self.assertIn("autoCompactWindow: 300000", self.read(".claude/agents/reviewer.md"))
        self.assertIn("[windows]", self.read(".claude/gh/defaults.ini"))
        self.assertIn("reviewer = 300k", self.read(".claude/gh/defaults.ini"))
        self.assertEqual(self.run_cli("window", "main", "250000")[0], 0)
        settings = json.loads(self.read(".claude/settings.json"))
        self.assertEqual(settings["autoCompactWindow"], 250_000)
        self.assertEqual(self.run_cli("window", "default")[0], 0)
        self.assertEqual(gh_models.effective_windows(self.root)[0]["reviewer"], 100_000)

    def test_a_changed_main_window_says_it_applies_from_the_next_session(self):
        code, out = self.run_cli("preset", "economy")
        self.assertEqual(code, 0, out)
        self.assertIn("context window (200k) applies from the next Claude Code session", out)
        self.assertIn("claude --continue", out)
        code, out = self.run_cli("window", "reviewer", "300k")
        self.assertEqual(code, 0, out)
        self.assertNotIn("next Claude Code session", out)
        code, out = self.run_cli("window", "main", "400k")
        self.assertIn("context window (400k) applies from the next Claude Code session", out)
        self.assertNotIn("next Claude Code session", self.run_cli("apply")[1])

    def test_window_agents_sets_every_agent(self):
        self.run_cli("preset", "balanced")
        self.assertEqual(self.run_cli("window", "agents", "100k")[0], 0)
        windows = gh_models.effective_windows(self.root)[0]
        self.assertEqual(windows["main"], 400_000)
        self.assertEqual({windows[s] for s in gh_models.WINDOW_STEPS[1:]}, {100_000})

    def test_preset_clears_custom_windows(self):
        self.run_cli("preset", "balanced")
        self.run_cli("window", "implementer", "400k")
        self.run_cli("preset", "economy")
        self.assertEqual(gh_models.effective_windows(self.root)[0]["implementer"], 100_000)

    def test_set_keeps_the_windows_of_the_old_preset(self):
        self.run_cli("preset", "economy")
        self.run_cli("set", "implementer", "opus/high")
        windows = gh_models.effective_windows(self.root)[0]
        self.assertEqual(windows["main"], 200_000)
        self.assertEqual(windows["check-perf"], 100_000)

    def test_invalid_windows_are_refused(self):
        self.run_cli("preset", "balanced")
        for step, value in [("implementer", "50k"), ("implementer", "2m"),
                            ("implementer", "big"), ("explore", "200k"),
                            ("nobody", "200k")]:
            code, out = self.run_cli("window", step, value)
            self.assertEqual(code, 1, (step, value))
            self.assertIn("gh-models:", out)
        gh_models.write_models(self.root, {"reviewer": "10k"}, "windows")
        code, out = self.run_cli("check")
        self.assertEqual(code, 1)
        self.assertIn("reviewer = '10k'", out)

    def test_check_finds_a_drifted_window(self):
        self.run_cli("preset", "balanced")
        path = ".claude/agents/implementer.md"
        self.write(path, self.read(path).replace("autoCompactWindow: 200000",
                                                 "autoCompactWindow: 500000"))
        code, out = self.run_cli("check")
        self.assertEqual(code, 1)
        self.assertIn("implementer.md: autoCompactWindow 500000 instead of 200000", out)

    def test_summary_names_windows_and_the_env_override(self):
        self.run_cli("preset", "balanced")
        self.run_cli("window", "reviewer", "300k")
        text = gh_models.summary(self.root)
        self.assertIn("Context windows: main 400k; 300k: reviewer; 200k: plan-checker", text)
        os.environ[gh_models.ENV_WINDOW] = "150000"
        try:
            self.assertIn(f"{gh_models.ENV_WINDOW}=150000 is set",
                          gh_models.summary(self.root))
        finally:
            del os.environ[gh_models.ENV_WINDOW]

    def test_summary_notes_agent_windows_above_the_main_session(self):
        self.run_cli("preset", "economy")
        self.assertNotIn("Note:", gh_models.summary(self.root))
        self.run_cli("window", "reviewer", "300k")
        self.assertIn("Note: reviewer above the main session's 200k run at 200k",
                      gh_models.summary(self.root))

    def test_window_values(self):
        self.assertEqual(gh_models.window_tokens("200k"), 200_000)
        self.assertEqual(gh_models.window_tokens("1m"), 1_000_000)
        self.assertEqual(gh_models.window_tokens("250000"), 250_000)
        self.assertIsNone(gh_models.window_tokens("99k"))
        self.assertEqual(gh_models.window_text(250_000), "250k")
        self.assertEqual(gh_models.window_text(1_000_000), "1m")

    def test_not_chosen_changes_nothing(self):
        self.assertEqual(self.run_cli("check")[0], 0)
        self.assertIn("not chosen", gh_models.summary(self.root))
        self.assertIn("model: inherit", self.read(".claude/agents/plan-checker.md"))


if __name__ == "__main__":
    unittest.main()
