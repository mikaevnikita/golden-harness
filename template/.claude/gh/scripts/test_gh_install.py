"""Tests of gh_install.py: temporary git repositories and a small template tree."""
import io
import json
import re
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from contextlib import redirect_stderr, redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gh_install  # noqa: E402

SETTINGS = {
    "hooks": {
        "SessionStart": [{"hooks": [{"type": "command",
                                     "command": "python3 -I .claude/hooks/session_start.py"}]}],
        "PreToolUse": [{"matcher": "Bash", "hooks": [
            {"type": "command", "command": "python3 -I .claude/hooks/guard_paths.py"}]}],
    },
    "extraKnownMarketplaces": {"trailofbits-vendored": {"source": {"source": "directory"}}},
    "enabledPlugins": {"sharp-edges@trailofbits-vendored": True},
    "attribution": {"commit": "", "pr": "", "sessionUrl": False},
}


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True,
                          text=True).stdout


def put(root, rel, text):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def read(root, rel):
    with open(os.path.join(root, rel), encoding="utf-8") as f:
        return f.read()


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = gh_install.main(list(argv))
    return code, out.getvalue() + err.getvalue()


class InstallTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.src = os.path.join(self.tmp, "template")
        for rel, text in {
            ".claude/gh/VERSION": "3.0.0\n",
            ".claude/gh/WORKFLOW.md": "# workflow\n@PROJECT.md\n",
            ".claude/gh/PROJECT.md": "# project\n",
            ".claude/gh/defaults.ini": "[owner]\n",
            ".claude/gh/scripts/tool.py": "print('v1')\n",
            ".claude/rules/golden-harness.md": "@../gh/WORKFLOW.md\n",
            ".claude/hooks/guard_paths.py": "# guard\n",
            ".claude/hooks/session_start.py": "# start\n",
            ".claude/agents/reviewer.md": "---\nname: reviewer\nmodel: sonnet\n---\nreview\n",
            ".claude/skills/gh-shape/SKILL.md": "shape\n",
            ".claude/phase": "init\n",
            "openspec/schemas/tdd-clean/schema.yaml": "name: tdd-clean\n",
            "openspec/glossary.md": "# glossary\n",
        }.items():
            put(self.src, rel, text)
        put(self.src, ".claude/settings.json", json.dumps(SETTINGS))
        self.repo = os.path.join(self.tmp, "repo")
        os.makedirs(self.repo)
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "config", "user.email", "t@example.invalid")
        git(self.repo, "config", "user.name", "t")
        # no background gc or maintenance: it races the tearDown's rmtree
        git(self.repo, "config", "gc.auto", "0")
        git(self.repo, "config", "maintenance.auto", "false")
        put(self.repo, "src/app.py", "x = 1\n")
        put(self.repo, "CLAUDE.md", "# team rules\n")
        put(self.repo, ".claude/settings.json", json.dumps({"permissions": {"allow": ["Bash(ls)"]}}))
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "init")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def cli(self, command, *extra):
        return run(command, "--target", self.repo, "--source", self.src, *extra)

    def test_local_install_leaves_the_working_tree_clean(self):
        code, out = self.cli("apply")
        self.assertEqual(code, 0, out)
        self.assertEqual(git(self.repo, "status", "--porcelain"), "")
        self.assertEqual(read(self.repo, "CLAUDE.md"), "# team rules\n")
        local = json.loads(read(self.repo, ".claude/settings.local.json"))
        self.assertIn("SessionStart", local["hooks"])
        team = json.loads(read(self.repo, ".claude/settings.json"))
        self.assertNotIn("hooks", team)
        self.assertIn("mode = local", read(self.repo, gh_install.INSTALL_FILE))
        self.assertEqual(self.cli("doctor")[0], 0)

    def test_an_install_before_1_0_is_refused(self):
        put(self.repo, ".claude/wf/install.ini", "[install]\nversion = 0.9.0\n")
        code, out = self.cli("plan", "--for", "update")
        self.assertEqual(code, 1, out)
        self.assertIn("before 1.0", out)

    def test_an_install_before_2_0_or_in_shared_mode_is_refused(self):
        self.assertEqual(self.cli("apply")[0], 0)
        text = read(self.repo, gh_install.INSTALL_FILE)
        for old in (re.sub(r"version = .*", "version = 1.4.0", text),
                    text.replace("mode = local", "mode = shared")):
            put(self.repo, gh_install.INSTALL_FILE, old)
            code, out = self.cli("update")
            self.assertEqual(code, 2, out)
            self.assertIn("2.x first", out)
        self.assertIn("2.x first", self.cli("doctor")[1])  # the shared one

    def test_local_mode_hides_change_documents_but_not_lasting_docs(self):
        self.assertEqual(self.cli("apply")[0], 0)
        ignore = read(self.repo, ".git/info/exclude").splitlines()
        self.assertIn("/openspec/changes/", ignore)
        self.assertIn("/openspec/schemas/tdd-clean/", ignore)
        self.assertIn("/openspec/config.yaml", ignore)
        self.assertNotIn("/openspec/", ignore)  # living specs, ADRs, glossary are committed

    def touch_work_files(self):
        """One file in every work path and every state file, plus a cache of our hooks."""
        for rel in gh_install.WORK_FILES + [".claude/hooks/__pycache__/g.cpython-313.pyc",
                                            ".claude/gh/task.md"]:
            put(self.repo, rel + "x.md" if rel.endswith("/") else rel, "x\n")

    def test_work_files_are_ignored_when_the_team_has_its_own_claude_folder(self):
        self.assertEqual(self.cli("apply")[0], 0)
        self.touch_work_files()
        self.assertEqual(git(self.repo, "status", "--porcelain"), "")
        self.assertNotIn("/.claude/", read(self.repo, ".git/info/exclude").splitlines())
        put(self.repo, ".claude/commands/team.md", "ours\n")  # the team's new file shows
        self.assertIn(".claude/commands/", git(self.repo, "status", "--porcelain"))

    def test_work_files_are_ignored_and_claude_is_one_line_without_team_files(self):
        git(self.repo, "rm", "-q", ".claude/settings.json")
        git(self.repo, "commit", "-qm", "no team settings")
        self.assertEqual(self.cli("apply")[0], 0)
        self.touch_work_files()
        self.assertEqual(git(self.repo, "status", "--porcelain"), "")
        self.assertIn("/.claude/", read(self.repo, ".git/info/exclude").splitlines())
        self.assertFalse(os.path.exists(os.path.join(self.repo, ".gitignore")))

    def touch_openspec_init(self):
        """What `openspec init --scope project --tools claude` 2.3 writes besides openspec/."""
        put(self.repo, ".agents/skills/.openspec-target", "claude own-files\n")
        for name in ("openspec", "openspec-propose"):
            put(self.repo, f".agents/skills/{name}/SKILL.md", "x\n")
            os.makedirs(os.path.join(self.repo, ".claude/skills"), exist_ok=True)
            os.symlink(f"../../.agents/skills/{name}",
                       os.path.join(self.repo, ".claude/skills", name))

    def test_openspec_init_skills_are_ignored(self):
        self.assertEqual(self.cli("apply")[0], 0)  # the team has its own .claude/ files
        self.touch_openspec_init()
        self.assertEqual(git(self.repo, "status", "--porcelain"), "")
        put(self.repo, ".agents/skills/team/SKILL.md", "ours\n")  # the team's own skill shows
        self.assertIn(".agents/", git(self.repo, "status", "--porcelain"))

    def test_openspec_init_skills_the_team_tracks_are_left_alone(self):
        self.touch_openspec_init()
        put(self.repo, "openspec/config.yaml", "schema: spec-driven\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "the team runs OpenSpec")
        self.assertEqual(self.cli("apply")[0], 0)
        code, out = self.cli("plan", "--json")
        self.assertEqual(code, 0, out)
        self.assertEqual(json.loads(out)["tracked_workflow_files"], [])
        self.assertNotIn("/.agents/skills/openspec*",
                         read(self.repo, ".git/info/exclude").splitlines())

    def test_every_work_file_is_in_the_default_release_exclusions(self):
        text = read(gh_install.TEMPLATE, ".claude/gh/PROJECT.md")
        block = text.split("## Release exclusions", 1)[1].split("```")[1]
        globs = [g.strip() for g in block.splitlines() if g.strip()]
        for rel in gh_install.WORK_FILES:
            self.assertTrue(any(rel.startswith(g) if g.endswith("/") else rel == g
                                for g in globs), f"{rel} is not in *Release exclusions*")

    def test_tracked_workflow_files_are_listed_and_never_untracked_by_the_installer(self):
        self.assertEqual(self.cli("apply")[0], 0)
        git(self.repo, "add", "-f", ".claude/gh/WORKFLOW.md")
        put(self.repo, "openspec/changes/a/proposal.md", "p\n")
        git(self.repo, "add", "-f", "openspec/changes/a/proposal.md")
        git(self.repo, "commit", "-qm", "chore: by mistake")
        code, out = self.cli("plan", "--json")
        self.assertEqual(code, 0, out)
        plan = json.loads(out)
        self.assertIn(".claude/gh/WORKFLOW.md", plan["tracked_workflow_files"])
        self.assertIn("openspec/changes/a/proposal.md", plan["tracked_workflow_files"])
        self.assertIn("tracked by git", self.cli("doctor")[1])
        code, out = self.cli("update")
        self.assertEqual(code, 0, out)
        self.assertIn("git rm -r -q --cached -- ", out)
        self.assertIn(".claude/gh/WORKFLOW.md", git(self.repo, "ls-files"))  # not run
        subprocess.run(plan["untrack_command"], shell=True, cwd=self.repo, check=True)
        git(self.repo, "commit", "-qm", "chore: untrack the workflow files")
        self.assertEqual(git(self.repo, "status", "--porcelain"), "")
        code, out = self.cli("doctor")
        self.assertEqual(code, 0, out)
        self.assertNotIn("tracked by git", out)

    def test_merge_twice_adds_nothing_and_keeps_user_values(self):
        current = {"enabledPlugins": {"sharp-edges@trailofbits-vendored": False}}
        once, _ = gh_install.merge_settings(current, SETTINGS)
        twice, added = gh_install.merge_settings(once, SETTINGS)
        self.assertEqual(added, [])
        self.assertFalse(twice["enabledPlugins"]["sharp-edges@trailofbits-vendored"])
        self.assertEqual(gh_install.unmerge_settings(twice), {})

    def test_the_timing_hooks_are_ours_and_go_with_the_rest(self):
        timing = {"hooks": [{"type": "command", "command":
                             'python3 -I "$CLAUDE_PROJECT_DIR/.claude/gh/scripts/gh_timing.py" hook'}]}
        ours = dict(SETTINGS, hooks=dict(SETTINGS["hooks"], SubagentStop=[timing]))
        merged, _ = gh_install.merge_settings({}, ours)
        self.assertIn("SubagentStop", merged["hooks"])
        self.assertEqual(gh_install.unmerge_settings(merged), {})

    def test_attribution_is_turned_off_unless_the_user_set_their_own(self):
        merged, added = gh_install.merge_settings({}, SETTINGS)
        self.assertEqual(merged["attribution"], {"commit": "", "pr": "", "sessionUrl": False})
        self.assertIn("attribution off (no Claude lines in commits and PRs)", added)
        own = {"attribution": {"commit": "Reviewed by a human"}}
        kept, _ = gh_install.merge_settings(own, SETTINGS)
        self.assertEqual(kept["attribution"], own["attribution"])
        self.assertEqual(gh_install.unmerge_settings(kept), own)

    def test_a_file_of_the_team_with_the_same_path_blocks_apply(self):
        put(self.repo, ".claude/agents/reviewer.md", "---\nname: reviewer\n---\nour own\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "team agent")
        code, out = self.cli("apply")
        self.assertEqual(code, 2)
        self.assertIn("reviewer.md", out)
        self.assertFalse(os.path.exists(os.path.join(self.repo, gh_install.INSTALL_FILE)))

    def test_uncommitted_changes_in_the_paths_it_writes_block_apply(self):
        put(self.repo, ".claude/settings.json", "{}\n")
        code, out = self.cli("apply")
        self.assertEqual(code, 2)
        self.assertIn("uncommitted", out)

    def test_other_uncommitted_work_does_not_block_apply_and_stays_untouched(self):
        put(self.repo, "src/app.py", "x = 2\n")
        put(self.repo, "Payments.pdf", "pdf\n")
        self.assertEqual(self.cli("apply")[0], 0)
        with open(os.path.join(self.repo, "src/app.py")) as f:
            self.assertEqual(f.read(), "x = 2\n")

    def test_update_backs_up_local_edits_keeps_project_files_and_drops_old_files(self):
        self.assertEqual(self.cli("apply")[0], 0)
        put(self.repo, ".claude/gh/scripts/tool.py", "print('mine')\n")
        put(self.repo, ".claude/gh/PROJECT.md", "# our project\n")
        put(self.src, ".claude/gh/VERSION", "3.1.0\n")
        os.remove(os.path.join(self.src, ".claude/skills/gh-shape/SKILL.md"))
        put(self.src, ".claude/gh/scripts/new.py", "print('new')\n")
        code, out = self.cli("update")
        self.assertEqual(code, 0, out)
        self.assertEqual(read(self.repo, ".claude/gh/scripts/tool.py"), "print('v1')\n")
        self.assertEqual(read(self.repo, ".claude/gh/backup/3.0.0/.claude/gh/scripts/tool.py"),
                         "print('mine')\n")
        self.assertEqual(read(self.repo, ".claude/gh/PROJECT.md"), "# our project\n")
        self.assertFalse(os.path.exists(os.path.join(self.repo, ".claude/skills/gh-shape")))
        self.assertTrue(os.path.exists(os.path.join(self.repo, ".claude/gh/scripts/new.py")))
        self.assertIn("version = 3.1.0", read(self.repo, gh_install.INSTALL_FILE))

    OLD_PROJECT = ("# our project\n\n## Rule packs\n\nKeep the import line.\n\n"
                   "@rules/common/observability.md\n  @rules/backend/http-api.md\n"
                   "`@rules/web/a11y.md`\n\n## Commands\n\n@rules/not/a-pack-section.md\n")

    def test_update_rewrites_imported_rule_pack_lines_as_code_spans(self):
        self.assertEqual(self.cli("apply")[0], 0)
        put(self.repo, ".claude/gh/PROJECT.md", self.OLD_PROJECT)
        self.assertIn("2 rule pack(s)", self.cli("doctor")[1])
        put(self.src, ".claude/gh/VERSION", "3.1.0\n")
        code, out = self.cli("update")
        self.assertEqual(code, 0, out)
        self.assertIn("2 rule pack line(s) rewritten", out)
        text = read(self.repo, ".claude/gh/PROJECT.md")
        self.assertIn("\n`@rules/common/observability.md`\n", text)
        self.assertIn("\n`@rules/backend/http-api.md`\n", text)
        self.assertIn("\n`@rules/web/a11y.md`\n", text)
        self.assertIn("\n@rules/not/a-pack-section.md\n", text)  # outside the section: untouched
        self.assertNotIn("rule pack", self.cli("doctor")[1])

    def test_pack_line_migration_is_idempotent_and_keeps_the_enabled_packs(self):
        import gh_quality
        once, count = gh_install.migrate_pack_lines(self.OLD_PROJECT)
        self.assertEqual(count, 2)
        self.assertEqual(gh_install.migrate_pack_lines(once), (once, 0))
        before = gh_quality.PACK_LINE.findall(gh_quality.section(self.OLD_PROJECT, "Rule packs"))
        after = gh_quality.PACK_LINE.findall(gh_quality.section(once, "Rule packs"))
        self.assertEqual(sorted(before), sorted(after))
        self.assertEqual(len(after), 3)

    # Two fill-in paragraphs of 3.3.2's PROJECT.md, verbatim, around the project's own data.
    OLD_PROSE_PROJECT = (
        "# PROJECT.md \u2014 Payments\n\n## Components\n\n"
        "One row per deployable or buildable part. The profile names the file\n"
        "`.claude/gh/profiles/<profile>.md` (`backend`, `web`, `mobile`, `desktop`, `game`,\n"
        "`smart-contract`, `worker`); read it for every component a change touches. Written by the first\n"
        "`/gh-shape` (`.claude/gh/bootstrap.md`: detected from the repository or asked). The *Rule packs*\n"
        "column is documentation: the import lines in *Rule packs* below are what is enabled. A\n"
        "fullstack project lists each part (e.g. `api` backend + `web` web): they share `api/openapi.yaml`\n"
        "and the web client is generated from it. `.claude/gh/paths.ini` stays one file whose globs cover\n"
        "every component.\n\n"
        "| Name | Path | Profile | Rule packs |\n|---|---|---|---|\n| api | `.` | backend | common/* |\n\n"
        "## Rule packs\n\n"
        "Enable the packs from `.claude/gh/rules/` that apply by keeping their import line; add the packs of each\n"
        "component's profile (its *Default rule packs*) and the domain packs the task needs\n"
        "(`.claude/gh/rules/README.md` lists them all; precedence domain > profile > common). These lines are the\n"
        "source of truth for `make -f .claude/gh/gh.mk gate-plan` (required tests) and `make -f .claude/gh/gh.mk gate-quality` (a `domain/fintech`\n"
        "or `domain/crypto` pack makes `stages.security = yes`). The defaults below are for one backend\n"
        "component:\n\n"
        "@rules/common/observability.md\n\n"
        "Our own note: amounts are in cents.\n")

    def test_update_replaces_the_3_3_fill_in_prose_and_keeps_the_projects_data(self):
        self.assertEqual(self.cli("apply")[0], 0)
        put(self.repo, ".claude/gh/PROJECT.md", self.OLD_PROSE_PROJECT)
        self.assertIn("2 fill-in paragraph(s) of 3.3", self.cli("doctor")[1])
        put(self.src, ".claude/gh/VERSION", "3.1.0\n")
        code, out = self.cli("update")
        self.assertEqual(code, 0, out)
        self.assertIn("2 fill-in paragraph(s) of 3.3 replaced", out)
        text = read(self.repo, ".claude/gh/PROJECT.md")
        self.assertNotIn("One row per deployable", text)
        self.assertNotIn("import line", text)
        self.assertIn(gh_install.PROJECT_POINTER, text)
        self.assertIn("| api | `.` | backend | common/* |", text)
        self.assertIn("\n`@rules/common/observability.md`\n", text)
        self.assertIn("Our own note: amounts are in cents.", text)
        self.assertIn("Enabled packs, read by the agents", text)
        self.assertEqual(gh_install.migrate_project_prose(text), (text, 0))
        self.assertNotIn("fill-in", self.cli("doctor")[1])

    def test_prose_migration_matches_every_paragraph_of_3_3_only_exactly(self):
        text, count = gh_install.migrate_project_prose(self.OLD_PROSE_PROJECT)
        self.assertEqual(count, 2)
        self.assertEqual(text.count(gh_install.PROJECT_POINTER), 1)
        self.assertEqual(gh_install.migrate_project_prose(text), (text, 0))
        edited = self.OLD_PROSE_PROJECT.replace("every component.\n", "every component, ours.\n")
        self.assertEqual(gh_install.migrate_project_prose(edited)[1], 1)
        self.assertEqual(gh_install.migrate_project_prose("# p\n\nOur text.\n"),
                         ("# p\n\nOur text.\n", 0))

    OLD_PROFILE = ("# Profile: web\n\nIntro.\n\n## When\n- a browser app\n\n"
                   "## Architecture\n| layer |\n\n## Test levels\n- unit\n")
    NEW_INDEX = ("# Profile: web\n\n## Sections\n\n| Section | File |\n|---|---|\n"
                 "| Architecture | `.claude/gh/profiles/web/architecture.md` |\n"
                 "| Test levels | `.claude/gh/profiles/web/test-levels.md` |\n")

    def test_update_names_the_section_file_of_each_edit_of_a_3_3_profile(self):
        put(self.src, ".claude/gh/profiles/web.md", self.OLD_PROFILE)
        self.assertEqual(self.cli("apply")[0], 0)
        put(self.repo, ".claude/gh/profiles/web.md",
            self.OLD_PROFILE.replace("- unit\n", "- unit\n- our contract tests\n"))
        put(self.src, ".claude/gh/profiles/web.md", self.NEW_INDEX)
        put(self.src, ".claude/gh/VERSION", "3.1.0\n")
        known = set(gh_install.OLD_PROFILE_SECTIONS)
        for part in ("# Profile: web\n\nIntro.\n", "## When\n- a browser app\n",
                     "## Architecture\n| layer |\n"):
            known.add(gh_install.short_hash(part))
        with unittest.mock.patch.object(gh_install, "OLD_PROFILE_SECTIONS", frozenset(known)):
            code, out = self.cli("update")
        self.assertEqual(code, 0, out)
        self.assertIn(".claude/gh/profiles/web.md: your edits are saved to .claude/gh/backup/", out)
        self.assertIn("## Test levels -> .claude/gh/profiles/web/test-levels.md", out)
        self.assertNotIn("## Architecture ->", out)
        self.assertIn("our contract tests",
                      read(self.repo, ".claude/gh/backup/3.0.0/.claude/gh/profiles/web.md"))

    def test_every_section_of_a_shipped_3_3_profile_is_known(self):
        old = subprocess.run(["git", "show", "v3.3.2:template/.claude/gh/profiles/game.md"],
                             cwd=os.path.dirname(os.path.abspath(__file__)),
                             capture_output=True, text=True)
        if old.returncode != 0:
            self.skipTest("no v3.3.2 tag in this checkout")
        index = os.path.join(gh_install.TEMPLATE, ".claude/gh/profiles/game.md")
        with open(index, encoding="utf-8") as f:
            index_text = f.read()
        rel = ".claude/gh/profiles/game.md"
        self.assertEqual(gh_install.edited_profile_sections(rel, old.stdout, index_text), [])
        edited = old.stdout.replace("## Release\n", "## Release\nOur store notes.\n")
        self.assertEqual(gh_install.edited_profile_sections(rel, edited, index_text),
                         [("## Release", ".claude/gh/profiles/game/release.md")])
        self.assertEqual(gh_install.edited_profile_sections(rel, index_text + "x\n", index_text), [])

    def update_with_settings(self, settings, models=None):
        """An install whose settings.local.json and [models] look like 2.x left them, updated."""
        self.assertEqual(self.cli("apply")[0], 0)
        local = json.loads(read(self.repo, gh_install.SETTINGS_FILE))
        put(self.repo, gh_install.SETTINGS_FILE, json.dumps({**local, **settings}))
        if models is not None:
            put(self.repo, ".claude/gh/defaults.ini", "[owner]\n\n[models]\n" + models)
        put(self.src, ".claude/gh/VERSION", "3.1.0\n")
        code, out = self.cli("update")
        self.assertEqual(code, 0, out)
        return json.loads(read(self.repo, gh_install.SETTINGS_FILE)), out

    def test_update_removes_the_main_model_2x_wrote_from_the_preset(self):
        for models, model in ((None, "opus"), ("preset = balanced\n", "opus"),
                              ("preset = max\nmain =\n", "fable"),
                              ("preset = economy\n", "sonnet")):
            with self.subTest(models=models):
                self.tearDown()
                self.setUp()
                settings, out = self.update_with_settings(
                    {"model": model, "effortLevel": "high", "autoCompactWindow": 400000},
                    models)
                self.assertNotIn("model", settings)
                self.assertNotIn("effortLevel", settings)
                self.assertEqual(settings["autoCompactWindow"], 400000)
                self.assertIn("SessionStart", settings["hooks"])
                self.assertIn(f'removed the main session\'s model written by 2.x ("model": '
                              f'"{model}", "effortLevel": "high")', out)

    def test_update_removes_the_main_model_2x_wrote_from_a_custom_main_key(self):
        settings, out = self.update_with_settings(
            {"model": "sonnet", "effortLevel": "xhigh"},
            "preset = custom\nmain = sonnet/xhigh  ; the main session\n")
        self.assertNotIn("model", settings)
        self.assertNotIn("effortLevel", settings)
        self.assertIn("removed the main session's model written by 2.x", out)

    def test_update_keeps_a_main_model_2x_did_not_write(self):
        for extra in ({"model": "sonnet", "effortLevel": "high"},
                      {"model": "opus"}, {"effortLevel": "high"},
                      {"model": "opus", "effortLevel": "low"}):
            with self.subTest(extra=extra):
                self.tearDown()
                self.setUp()
                settings, out = self.update_with_settings(extra, "preset = balanced\n")
                for key, value in extra.items():
                    self.assertEqual(settings[key], value)
                self.assertNotIn("removed the main session's model", out)
                self.assertIn('"model" / "effortLevel" kept', out)

    def test_apply_switches_the_security_plugins_off_until_security_is_on(self):
        here = os.path.dirname(os.path.abspath(__file__))
        put(self.src, ".claude/gh/scripts/gh_quality.py", read(here, "gh_quality.py"))
        put(self.repo, gh_install.SETTINGS_FILE, json.dumps(
            {"enabledPlugins": {"sharp-edges@trailofbits-vendored": True,
                                "mattpocock@mattpocock-vendored": True}}))
        code, out = self.cli("apply", "--allow-dirty")
        self.assertEqual(code, 0, out)
        self.assertIn("plugins: security off", out)
        plugins = json.loads(read(self.repo, gh_install.SETTINGS_FILE))["enabledPlugins"]
        self.assertFalse(plugins["sharp-edges@trailofbits-vendored"])
        self.assertFalse(plugins["mattpocock@mattpocock-vendored"])

    def test_apply_never_removes_a_model_key(self):
        put(self.repo, gh_install.SETTINGS_FILE,
            json.dumps({"model": "opus", "effortLevel": "high"}))
        self.assertEqual(self.cli("apply", "--allow-dirty")[0], 0)
        settings = json.loads(read(self.repo, gh_install.SETTINGS_FILE))
        self.assertEqual((settings["model"], settings["effortLevel"]), ("opus", "high"))

    def test_agent_model_lines_do_not_count_as_local_edits(self):
        self.assertEqual(self.cli("apply")[0], 0)
        put(self.repo, ".claude/agents/reviewer.md",
            "---\nname: reviewer\nmodel: opus\neffort: high\n---\nreview\n")
        plan = gh_install.make_plan(self.repo, self.src, action="update")
        self.assertNotIn(".claude/agents/reviewer.md", plan["engine"]["modified"])

    def test_uninstall_with_purge_restores_the_tree(self):
        self.assertEqual(self.cli("apply")[0], 0)
        put(self.repo, ".claude/gh/canaries/lint.patch", "diff --git a/x b/x\n")
        code, out = self.cli("uninstall", "--purge")
        self.assertEqual(code, 0, out)
        self.assertEqual(git(self.repo, "status", "--porcelain", "--ignored"), "")
        self.assertFalse(os.path.exists(os.path.join(self.repo, ".claude/gh")))
        self.assertEqual(json.loads(read(self.repo, ".claude/settings.json")),
                         {"permissions": {"allow": ["Bash(ls)"]}})

    def test_uninstall_keeps_files_changed_locally(self):
        self.assertEqual(self.cli("apply")[0], 0)
        put(self.repo, ".claude/gh/scripts/tool.py", "print('mine')\n")
        code, out = self.cli("uninstall")
        self.assertEqual(code, 0)
        self.assertIn("tool.py", out)
        self.assertTrue(os.path.exists(os.path.join(self.repo, ".claude/gh/scripts/tool.py")))

    def test_uninstall_without_purge_keeps_the_canaries(self):
        self.assertEqual(self.cli("apply")[0], 0)
        put(self.repo, ".claude/gh/canaries/lint.patch", "diff --git a/x b/x\n")
        self.assertEqual(self.cli("uninstall")[0], 0)
        self.assertTrue(os.path.exists(os.path.join(self.repo, ".claude/gh/canaries/lint.patch")))

    def test_doctor_fails_when_an_engine_file_is_missing(self):
        self.assertEqual(self.cli("apply")[0], 0)
        os.remove(os.path.join(self.repo, ".claude/hooks/guard_paths.py"))
        code, out = self.cli("doctor")
        self.assertEqual(code, 1)
        self.assertIn("guard_paths.py", out)

    def test_doctor_warns_about_missing_tools_the_settings_need(self):
        import configparser
        from unittest import mock
        put(self.repo, "task.pdf", "%PDF-1.4\n")
        put(self.repo, ".claude/gh/PROJECT.md", "Load tool: k6\n")
        d = configparser.ConfigParser()
        d.read_string("[quality]\nload = yes\nintegration = no\nautotests = no\n")
        with mock.patch.object(gh_install.shutil, "which", return_value=None):
            warns = gh_install.tool_warnings(self.repo, d)
        text = "\n".join(warns)
        self.assertIn("docker not found: load", text)
        self.assertIn("`k6` is not on PATH", text)
        self.assertIn("task.pdf", text)
        d.read_string("[quality]\nload = no\n")
        with mock.patch.object(gh_install.shutil, "which", return_value="/bin/x"):
            self.assertEqual(gh_install.tool_warnings(self.repo, d), [])

    def test_plan_json_reports_the_stack_and_does_not_write(self):
        put(self.repo, "go.mod", "module x\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "go")
        code, out = self.cli("plan", "--json")
        self.assertEqual(code, 0, out)
        plan = json.loads(out)
        self.assertEqual(plan["mode"], "local")
        self.assertIn("Go", plan["detect"]["stacks"])
        self.assertEqual(git(self.repo, "status", "--porcelain", "--ignored"), "")

    def test_a_new_empty_repository_installs_locally_too(self):
        empty = os.path.join(self.tmp, "empty")
        os.makedirs(empty)
        git(empty, "init", "-q", "-b", "main")
        code, out = run("apply", "--target", empty, "--source", self.src)
        self.assertEqual(code, 0, out)
        self.assertEqual(git(empty, "status", "--porcelain"), "")

    def test_the_real_template_installs_and_passes_doctor(self):
        code, out = run("apply", "--target", self.repo)
        self.assertEqual(code, 0, out)
        self.assertEqual(git(self.repo, "status", "--porcelain"), "")
        self.assertEqual(run("doctor", "--target", self.repo)[0], 0)
        dry = subprocess.run(["make", "-n", "-f", ".claude/gh/gh.mk", "gate-fast"],
                             cwd=self.repo, capture_output=True, text=True)
        self.assertIn("--no-print-directory -f .claude/gh/gh.mk test-fast", dry.stdout,
                      dry.stdout + dry.stderr)


if __name__ == "__main__":
    unittest.main()
