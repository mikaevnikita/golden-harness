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
        self.assertEqual(b["main"], "opus/high")
        self.assertEqual(b["implementer"], "sonnet/medium")
        self.assertEqual(b["check-perf"], "haiku/medium")
        self.assertEqual(m["reviewer"], "fable/high")
        self.assertEqual(m["test-writer"], "opus/medium")
        self.assertEqual(m["check-autotests"], "sonnet/medium")
        self.assertEqual(e["security-auditor"], "sonnet/high")
        self.assertEqual(e["check-acceptance"], "haiku/medium")
        self.assertEqual(set(b), set(m))
        self.assertEqual(set(b), set(e))

    def test_preset_writes_agents_settings_and_ini(self):
        code, out = self.run_cli("preset", "balanced")
        self.assertEqual(code, 0, out)
        agent = self.read(".claude/agents/reviewer.md")
        self.assertIn("tools: Read\nmodel: opus\neffort: high\n---\nBody reviewer.", agent)
        self.assertNotIn("inherit", agent)
        settings = json.loads(self.read(".claude/settings.json"))
        self.assertEqual(settings, {"hooks": {"x": 1}, "model": "opus", "effortLevel": "high"})
        ini = self.read(".claude/gh/defaults.ini")
        self.assertIn("[models]\npreset = balanced", ini)
        self.assertIn("mutation = 70", ini)
        self.assertEqual(self.run_cli("check")[0], 0)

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

    def test_not_chosen_changes_nothing(self):
        self.assertEqual(self.run_cli("check")[0], 0)
        self.assertIn("not chosen", gh_models.summary(self.root))
        self.assertIn("model: inherit", self.read(".claude/agents/plan-checker.md"))


if __name__ == "__main__":
    unittest.main()
