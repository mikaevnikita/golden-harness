"""Tests for harness_lint.py."""
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness_lint  # noqa: E402

AGENT = ("---\nname: {n}\ndescription: d\ntools: Read\ndisallowedTools: Agent\nmodel: inherit\n"
         "---\nBody.\n")
SKILL = "---\nname: {n}\ndescription: d\n---\nRun `implementer`, then `reviewer`.\n"
PACK = ("# Rule pack: x\n\nWhen.\n\n## Rules\n1. A.\n\n## Required tests\n"
        "- `RT:common/x/first-test` — a.\n\n## Tooling\nReview only.\n\n## Review checklist\n- A.\n")


class HarnessLintTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        for name in ("implementer", "reviewer"):
            self.write(f".claude/agents/{name}.md", AGENT.format(n=name))
        self.write(".claude/skills/gh-build/SKILL.md", SKILL.format(n="gh-build"))
        self.write(".claude/gh/WORKFLOW.md", "Engine in `.claude/gh/gh.mk`; run `/gh-build`.\n")
        self.write(".claude/gh/gh.mk", "gh-selftest:\n\t$(PYTHON) .claude/gh/scripts/x.py\n")
        self.write(".claude/gh/scripts/x.py", "")
        self.write(".claude/gh/rules/common/x.md", PACK)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, text):
        path = os.path.join(self.root, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def lint(self):
        return harness_lint.lint(self.root)

    def test_a_consistent_tree_has_no_problems(self):
        self.assertEqual(self.lint(), [])

    def test_agent_without_model_or_with_another_name_is_reported(self):
        self.write(".claude/agents/reviewer.md", "---\nname: critic\ndescription: d\ntools: Read\n---\n")
        problems = "\n".join(self.lint())
        self.assertIn("reviewer.md: frontmatter has no `model`", problems)
        self.assertIn("name `critic` is not the file name `reviewer`", problems)

    def test_agent_that_may_spawn_agents_is_reported(self):
        self.write(".claude/agents/reviewer.md",
                   "---\nname: reviewer\ndescription: d\ntools: Read, Task\nmodel: inherit\n---\n")
        problems = "\n".join(self.lint())
        self.assertIn("reviewer.md: `tools` allows spawning agents (Task)", problems)
        self.assertIn("reviewer.md: `disallowedTools` does not name `Agent`", problems)

    def test_agent_without_frontmatter_is_reported(self):
        self.write(".claude/agents/reviewer.md", "Just text.\n")
        self.assertIn(".claude/agents/reviewer.md: no frontmatter", self.lint())

    def test_skill_without_description_or_too_long_is_reported(self):
        body = "---\nname: gh-build\n---\n`implementer` `reviewer`\n" + "x\n" * 500
        self.write(".claude/skills/gh-build/SKILL.md", body)
        problems = "\n".join(self.lint())
        self.assertIn("frontmatter has no `description`", problems)
        self.assertIn("lines, more than 500", problems)

    def test_long_descriptions_are_reported(self):
        self.write(".claude/skills/gh-build/SKILL.md",
                   "---\nname: gh-build\ndescription: " + "x" * 251 + "\n---\n`implementer` `reviewer`\n")
        self.write(".claude/agents/reviewer.md", AGENT.format(n="reviewer").replace(
            "description: d", "description: " + "y" * 201))
        problems = "\n".join(self.lint())
        self.assertIn("SKILL.md: description has 251 characters, more than 250", problems)
        self.assertIn("reviewer.md: description has 201 characters, more than 200", problems)

    def test_missing_path_is_reported_but_placeholders_and_runtime_files_are_not(self):
        self.write(".claude/gh/WORKFLOW.md",
                   "`/gh-build` reads `.claude/gh/profiles/<profile>.md`, `.claude/change`,\n"
                   "`openspec/changes/<change>/design.md`, `openspec/architecture.md` and\n"
                   "`.claude/gh/nothing.md`, `vendor/nobody/SKILL.md`, `@rules/web/none.md`.\n")
        problems = self.lint()
        self.assertEqual(sorted(problems), sorted([
            ".claude/gh/WORKFLOW.md:3: `.claude/gh/nothing.md` does not exist",
            ".claude/gh/WORKFLOW.md:3: `.claude/gh/vendor/nobody/SKILL.md` does not exist",
            ".claude/gh/WORKFLOW.md:3: `.claude/gh/rules/web/none.md` does not exist",
        ]))

    def test_paths_in_profile_sections_kit_parts_and_skill_references_are_checked(self):
        self.write(".claude/gh/profiles/web/test-levels.md", "See `.claude/gh/gone-1.md`.\n")
        self.write(".claude/gh/security-kits/run.md", "See `.claude/gh/gone-2.md`.\n")
        self.write(".claude/skills/gh-build/SKILL.md", SKILL.format(n="gh-build"))
        self.write(".claude/skills/gh-build/extra.md", "See `.claude/gh/gone-3.md`.\n")
        self.assertEqual(sorted(self.lint()), [
            ".claude/gh/profiles/web/test-levels.md:1: `.claude/gh/gone-1.md` does not exist",
            ".claude/gh/security-kits/run.md:1: `.claude/gh/gone-2.md` does not exist",
            ".claude/skills/gh-build/extra.md:1: `.claude/gh/gone-3.md` does not exist",
        ])

    def test_missing_schema_file_is_reported(self):
        self.write(".claude/gh/WORKFLOW.md", "`/gh-build`: `openspec/schemas/tdd-clean/schema.yaml`.\n")
        self.assertEqual(len(self.lint()), 1)

    def test_hook_script_that_does_not_exist_is_reported(self):
        hook = {"type": "command", "command": 'python3 -I "$CLAUDE_PROJECT_DIR/.claude/hooks/gone.py"'}
        self.write(".claude/settings.json", json.dumps({"hooks": {"SessionStart": [{"hooks": [hook]}]}}))
        self.assertEqual(self.lint(), [
            ".claude/settings.json: SessionStart hook runs `.claude/hooks/gone.py`, which does not exist"])

    def test_enabled_plugin_missing_from_its_marketplace_is_reported(self):
        self.write(".claude/gh/vendor/acme/.claude-plugin/marketplace.json",
                   json.dumps({"plugins": [{"name": "a", "source": "./plugins/a"}]}))
        self.write(".claude/gh/vendor/acme/plugins/a/README.md", "")
        settings = {"extraKnownMarketplaces": {"acme": {"source": {"source": "directory",
                                                                   "path": "./.claude/gh/vendor/acme"}}},
                    "enabledPlugins": {"a@acme": True, "b@acme": True}}
        self.write(".claude/settings.json", json.dumps(settings))
        self.assertEqual(self.lint(), [".claude/settings.json: plugin `b@acme` is not in its marketplace"])

    def test_plugin_skill_named_by_an_agent_must_be_preloaded_or_invocable(self):
        self.write(".claude/settings.json", json.dumps({"enabledPlugins": {"mattpocock@m": True}}))
        body = "---\nname: {n}\ndescription: d\ntools: {t}\ndisallowedTools: Agent\n{s}model: inherit\n---\nUse the `mattpocock:tdd` skill.\n"
        self.write(".claude/agents/reviewer.md", body.format(n="reviewer", t="Read", s=""))
        self.assertEqual(self.lint(), [".claude/agents/reviewer.md: names skill `mattpocock:tdd` but "
                                       "neither preloads it (`skills:`) nor has the `Skill` tool"])
        self.write(".claude/agents/reviewer.md",
                   body.format(n="reviewer", t="Read", s="skills: [mattpocock:tdd]\n"))
        self.assertEqual(self.lint(), [])
        self.write(".claude/agents/reviewer.md", body.format(n="reviewer", t="Read, Skill", s=""))
        self.assertEqual(self.lint(), [])

    def test_skill_of_a_plugin_that_is_off_is_reported(self):
        self.write(".claude/settings.json", json.dumps({"enabledPlugins": {"mattpocock@m": False}}))
        self.write(".claude/skills/gh-fix/SKILL.md",
                   SKILL.format(n="gh-fix") + "Use the `mattpocock:diagnosing-bugs` skill.\n")
        self.assertEqual(self.lint(), [".claude/skills/gh-fix/SKILL.md: names skill "
                                       "`mattpocock:diagnosing-bugs` of a plugin that is off "
                                       "(read its SKILL.md by path)"])

    def test_makefile_script_that_does_not_exist_is_reported(self):
        self.write(".claude/gh/gh.mk", "# .claude/gh/old.py in a comment is fine\nx:\n\t.claude/gh/scripts/y.py\n")
        self.assertEqual(self.lint(), [".claude/gh/gh.mk:3: `.claude/gh/scripts/y.py` does not exist"])

    def test_named_agent_without_file_and_orphan_agent_are_reported(self):
        self.write(".claude/agents/ghost-writer.md", AGENT.format(n="ghost-writer"))
        self.write(".claude/gh/WORKFLOW.md", "`/gh-build` runs `check-perf`.\n")
        problems = self.lint()
        self.assertIn(".claude/gh/WORKFLOW.md:1: agent `check-perf` has no file in .claude/agents/", problems)
        self.assertIn(".claude/agents/ghost-writer.md: named neither in WORKFLOW.md nor in a skill", problems)

    def test_agent_lists_in_scripts_and_defaults_match_the_files(self):
        self.write(".claude/gh/scripts/gh_models.py",
                   'STEPS = ["implementer", "reviewer", "planner", "explore"]\nNOT_AGENTS = ("explore",)\n')
        self.write(".claude/hooks/guard_paths.py", 'AGENT_GROUPS = {"implementer": ("code",), "scaffolder": ()}\n')
        self.write(".claude/gh/defaults.ini", "[models]\npreset =\nimplementer =\nreviewer =\n")
        problems = self.lint()
        self.assertEqual(sorted(problems), [
            "gh_models.py STEPS: agent `planner` has no file in .claude/agents/",
            "guard_paths.py AGENT_GROUPS: agent `scaffolder` has no file in .claude/agents/",
        ])

    def test_unknown_command_is_reported(self):
        self.write(".claude/gh/WORKFLOW.md", "Run `/gh-build`, then `/gh-ship`; `/gh-setup` is global.\n")
        self.assertEqual(self.lint(), [".claude/gh/WORKFLOW.md:1: command `/gh-ship` is not a skill"])

    def test_rule_pack_out_of_order_or_with_a_foreign_id_is_reported(self):
        self.write(".claude/gh/rules/common/x.md", PACK.replace("## Tooling\nReview only.\n\n", "")
                   .replace("RT:common/x/first-test", "RT:common/y/First"))
        problems = "\n".join(self.lint())
        self.assertIn("expected ['Rules', 'Required tests', 'Tooling', 'Review checklist']", problems)
        self.assertIn("`RT:common/y/First` is not `RT:common/x/<kebab-slug>`", problems)

    def test_extra_sections_in_a_rule_pack_are_allowed(self):
        self.write(".claude/gh/rules/common/x.md",
                   PACK.replace("## Review checklist", "## Design checklist\n- B.\n\n## Review checklist"))
        self.assertEqual(self.lint(), [])

    def test_agent_named_only_in_an_on_demand_workflow_part_counts_as_named(self):
        self.write(".claude/agents/merger.md", AGENT.format(n="merger"))
        self.assertIn(".claude/agents/merger.md: named neither in WORKFLOW.md nor in a skill",
                      self.lint())
        self.write(".claude/gh/workflow/build.md", "`merger` merges the waves.\n")
        self.assertEqual(self.lint(), [])

    def test_always_loaded_memory_over_the_budget_is_reported(self):
        self.write(".claude/rules/golden-harness.md", "@../gh/WORKFLOW.md\n")
        self.write(".claude/gh/WORKFLOW.md", "Run `/gh-build`.\n@PROJECT.md\n`@big.md`\n")
        self.write(".claude/gh/PROJECT.md", "## Rule packs\n\n`@rules/common/x.md`\n")
        self.write(".claude/gh/big.md", "x" * 100)  # a code span: not imported
        self.write(".claude/rules/scoped.md", "---\npaths: src/**\n---\n" + "y" * 100)
        chain = [harness_lint.rel(self.root, p) for p in harness_lint.loaded_chain(self.root)]
        self.assertEqual(chain, [".claude/rules/golden-harness.md", ".claude/gh/WORKFLOW.md",
                                 ".claude/gh/PROJECT.md"])
        self.assertEqual(harness_lint.check_loaded_chain(self.root), [])
        problems = harness_lint.check_loaded_chain(self.root, budget=40)
        self.assertEqual(len(problems), 1)
        self.assertIn("always-loaded memory is", problems[0])

    def test_rule_pack_imported_by_project_md_is_reported(self):
        self.write(".claude/gh/PROJECT.md", "## Rule packs\n\n@rules/common/x.md\n")
        self.assertIn(".claude/gh/PROJECT.md:3: rule pack imported into every context; list it "
                      "as a code span (`@rules/<pack>.md`)", self.lint())

    def test_main_prints_ok_and_exits_zero(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = harness_lint.main(["--root", self.root])
        self.assertEqual(code, 0)
        self.assertIn("harness_lint: ok", out.getvalue())


class TemplateTests(unittest.TestCase):
    def test_the_template_passes_every_check(self):
        root = harness_lint.TEMPLATE
        self.assertEqual(harness_lint.lint(root, harness_lint.default_extra(root)), [])


if __name__ == "__main__":
    unittest.main()
