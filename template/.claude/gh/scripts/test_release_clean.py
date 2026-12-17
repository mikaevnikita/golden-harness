"""Tests for release_clean.py (needs git). Run: python3 -I -m unittest discover -s scripts"""
import io
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import release_clean as rc  # noqa: E402

PROJECT = """# PROJECT.md

## Release exclusions

```
CLAUDE.md
PROJECT.md
.claude/
openspec/changes/
openspec/schemas/
openspec/config.yaml
vendor/
gh.mk
docs/build/
.env*
*.jsonl
```

File size limit: 1 KiB. Larger files are excluded and reported.

## Deliverables
"""


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True,
                          text=True).stdout


class PolicyTests(unittest.TestCase):
    PATTERNS = ["CLAUDE.md", ".claude/", "docs/build/", ".env*", "*.jsonl",
                ".github/workflows/gh.yml"]

    def test_exclusion_rules(self):
        cases = {
            "CLAUDE.md": True, "src/CLAUDE.md": True, ".claude/phase": True,
            "pkg/.claude/x": True, "docs/build/c/review.md": True, "docs/buildx.md": False,
            "x/docs/build/a": False, ".env": True, "deploy/.env.prod": True,
            "logs/s.jsonl": True, ".github/workflows/gh.yml": True,
            ".github/workflows/ci.yml": False, "src/app.py": False, "openspec/specs/a.md": False,
        }
        for path, want in cases.items():
            with self.subTest(path=path):
                self.assertEqual(bool(rc.excluded(path, self.PATTERNS)), want)

    def test_policy_from_project_md(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, ".claude", "gh"))
            with open(os.path.join(d, ".claude", "gh", "PROJECT.md"), "w", encoding="utf-8") as f:
                f.write(PROJECT)
            patterns, limit = rc.load_policy(d)
        self.assertIn("vendor/", patterns)
        self.assertEqual(limit, 1024)

    def test_verify_does_not_rerun_what_verify_stage_ran(self):
        with tempfile.TemporaryDirectory() as d:
            cmds = [" ".join(c) for c in rc.verify_commands(d)]
            self.assertEqual(cmds[:5], ["make build", "make lint", "make types", "make arch",
                                        "make test"])
            os.makedirs(os.path.join(d, ".claude", "gh"))
            open(os.path.join(d, ".claude", "gh", "commands.mk"), "w").close()
            via = rc.verify_commands(d)
        self.assertEqual(via[0][:2], ["make", "-f"])
        self.assertTrue(via[0][2].endswith(os.path.join(".claude", "gh", "commands.mk")))
        self.assertEqual(via[4][-1], "test")
        for heavy in ("make mutate", "make autotests", "make loadtests"):
            self.assertNotIn(heavy, cmds)
        self.assertEqual(cmds[-1], "openspec validate --all --strict")


class CheckTests(unittest.TestCase):
    """One branch per change: the check looks at what differs from the merge-base."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = os.path.join(self.tmp.name, "proj")
        os.makedirs(self.repo)
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "config", "user.email", "t@example.com")
        git(self.repo, "config", "user.name", "t")
        self.write("src/old.py", "old\n")
        self.write("README.md", "readme\n")
        self.write(".claude/settings.json", "{\"team\": true}\n")  # the team's own file
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-qm", "base")
        git(self.repo, "checkout", "-qb", "feature/add-pay")
        # The workflow's files are local, listed in .git/info/exclude (gh_install.py).
        with open(os.path.join(self.repo, ".git", "info", "exclude"), "a", encoding="utf-8") as f:
            f.write(".claude/gh/\n.claude/phase\nopenspec/changes/\ndocs/build/\n")
        self.write(".claude/gh/PROJECT.md", PROJECT)
        self.write(".claude/phase", "release\n")
        self.write("docs/build/add-pay/review.md", "owner report\n")
        self.write("openspec/changes/add-pay/tasks.md", "- [x] 1.1 pay\n")
        self.write("src/pay.py", "def pay():\n    return 1\n")
        self.write("openspec/specs/pay/spec.md", "spec\n")
        os.remove(os.path.join(self.repo, "src/old.py"))

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, rel, text):
        path = os.path.join(self.repo, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def quiet(self, *argv):
        out = io.StringIO()
        with redirect_stdout(out):
            code = rc.main([*argv, "--root", self.repo])
        return code, out.getvalue()

    def test_passes_with_only_product_files_uncommitted(self):
        code, out = self.quiet("check")
        self.assertEqual(code, 0, out)

    def test_passes_after_the_squash_into_one_commit(self):
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "wip")
        self.write("src/pay.py", "def pay():\n    return 2\n")
        git(self.repo, "commit", "-qam", "wip 2")
        mb = git(self.repo, "merge-base", "main", "HEAD").strip()
        git(self.repo, "reset", "--soft", mb)
        git(self.repo, "commit", "-qm", "feat(pay): pay")
        self.assertEqual(git(self.repo, "rev-list", "--count", "main..HEAD").strip(), "1")
        tracked = git(self.repo, "ls-files").split()
        self.assertNotIn(".claude/phase", tracked)
        self.assertNotIn("openspec/changes/add-pay/tasks.md", tracked)
        code, out = self.quiet("check", "--base", "main")
        self.assertEqual(code, 0, out)

    def test_reports_a_tracked_workflow_file(self):
        git(self.repo, "add", "-f", ".claude/phase")
        git(self.repo, "commit", "-qm", "oops")
        code, out = self.quiet("check")
        self.assertEqual(code, 1)
        self.assertIn(".claude/phase: workflow file tracked by git", out)

    def test_reports_a_workflow_file_missing_from_the_exclude_list(self):
        self.write("docs/verify/add-pay/round-1/summary.md", "PASS\n")
        code, out = self.quiet("check")
        self.assertEqual(code, 1)
        self.assertIn("docs/verify/add-pay/round-1/summary.md: workflow file not ignored", out)

    def test_the_teams_own_file_unchanged_is_not_reported_but_a_change_is(self):
        self.assertEqual(self.quiet("check")[0], 0)
        self.write(".claude/settings.json", "{}\n")
        code, out = self.quiet("check")
        self.assertEqual(code, 1)
        self.assertIn(".claude/settings.json: workflow file tracked by git", out)

    def test_reports_secrets_size_and_workflow_words(self):
        self.write("src/app.py", 'API_KEY = "abcdefghijklmnop1234"\n')
        self.write("src/ok.py", 'API_KEY = "abcdefghijklmnop1234"  # gh: allow-secret\n')
        self.write("key.pem", "-----BEGIN PRIVATE KEY-----\n")
        self.write("big.txt", "y" * 2000)
        self.write("Makefile", "test:\n\tpytest --cov-fail-under=$(GH_COVERAGE_DOMAIN)\n")
        git(self.repo, "add", "src/app.py")
        code, out = self.quiet("check")
        self.assertEqual(code, 1)
        self.assertIn("src/app.py:1: possible hardcoded credential", out)
        self.assertIn("key.pem:1: possible private key", out)
        self.assertIn("big.txt: 2000 bytes > limit 1024", out)
        self.assertIn("Makefile:2: workflow word 'GH_'", out)
        self.assertNotIn("src/ok.py", out)

    def test_old_code_on_the_base_is_not_checked_for_words(self):
        self.write("src/legacy.py", "# owner of the account\n")
        git(self.repo, "add", "src/legacy.py")
        git(self.repo, "commit", "-qm", "legacy")
        git(self.repo, "checkout", "-q", "main")
        git(self.repo, "merge", "-q", "--no-ff", "-m", "m", "feature/add-pay")
        git(self.repo, "checkout", "-qb", "feature/next")
        code, out = self.quiet("check")
        self.assertEqual(code, 0, out)

    def test_base_comes_from_defaults_then_main(self):
        self.assertEqual(rc.base_branch(self.repo), "main")
        self.write(".claude/gh/defaults.ini", "[project]\nbase = develop  ; team\n")
        self.assertEqual(rc.base_branch(self.repo), "develop")
        self.assertEqual(rc.base_branch(self.repo, "release"), "release")

    def test_explains_a_missing_base(self):
        with self.assertRaises(SystemExit) as e:
            rc.main(["check", "--base", "develop", "--root", self.repo])
        self.assertIn("base 'develop' is not a commit", str(e.exception.code))
        self.assertIn("git fetch origin develop", str(e.exception.code))

    def test_explains_a_base_only_on_the_remote(self):
        git(self.repo, "update-ref", "refs/remotes/origin/develop", "main")
        with self.assertRaises(SystemExit) as e:
            rc.main(["check", "--base", "develop", "--root", self.repo])
        self.assertIn("pass --base origin/develop", str(e.exception.code))

    def test_work_files_are_always_excluded(self):
        patterns, _ = rc.load_policy(self.repo)
        self.assertTrue(rc.excluded(".claude/settings.local.json", patterns))
        self.assertTrue(rc.excluded(".claude/change", patterns))
        for path in (".agents/skills/openspec-propose/SKILL.md", ".agents/skills/.openspec-target",
                     ".agents/skills/openspec/references/answers.md",
                     ".claude/skills/openspec-explore"):  # what `openspec init` 2.3 writes
            self.assertTrue(rc.excluded(path, patterns), path)
        self.assertFalse(rc.excluded(".agents/skills/team-skill/SKILL.md", patterns))

    def verify_with_fake_openspec(self):
        """verify with no-op make targets and an openspec that, like the real CLI, fails
        when the tree has no OpenSpec root."""
        self.write(".claude/gh/commands.mk",
                   "".join(f"{t}:\n\t@true\n" for t in ("build", "lint", "types", "arch", "test")))
        bin_dir = os.path.join(self.tmp.name, "bin")
        os.makedirs(bin_dir)
        fake = os.path.join(bin_dir, "openspec")
        with open(fake, "w", encoding="utf-8") as f:
            f.write("#!/bin/sh\n[ -d openspec ] || { echo 'No OpenSpec root found'; exit 1; }\n"
                    "echo validated\n")
        os.chmod(fake, 0o755)
        path = bin_dir + os.pathsep + os.environ.get("PATH", "")
        out = io.StringIO()
        with mock.patch.dict(os.environ, {"PATH": path}), redirect_stdout(out):
            code = rc.main(["verify", "--root", self.repo])
        return code, out.getvalue()

    def test_verify_skips_openspec_on_the_first_change_with_no_specs_tracked(self):
        code, out = self.verify_with_fake_openspec()
        self.assertEqual(code, 0, out)
        self.assertIn("skip openspec validate --all --strict", out)

    def test_verify_runs_openspec_once_specs_are_tracked(self):
        git(self.repo, "add", "openspec/specs/pay/spec.md")
        code, out = self.verify_with_fake_openspec()
        self.assertEqual(code, 0, out)
        self.assertIn("$ openspec validate --all --strict", out)
        self.assertNotIn("skip openspec", out)

    def test_there_is_no_build_command(self):
        with self.assertRaises(SystemExit), redirect_stdout(io.StringIO()), \
                redirect_stderr(io.StringIO()):
            rc.main(["build", "--change", "add-pay", "--base", "main"])


class ApprovalTests(unittest.TestCase):
    """Acceptance names the squashed commit; the push goes only when HEAD still carries it."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = os.path.join(self.tmp.name, "proj")
        os.makedirs(self.repo)
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "config", "user.email", "t@example.com")
        git(self.repo, "config", "user.name", "t")
        self.write("src/pay.py", "old\n")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-qm", "base")
        git(self.repo, "checkout", "-qb", "feature/add-pay")
        with open(os.path.join(self.repo, ".git", "info", "exclude"), "a", encoding="utf-8") as f:
            f.write("docs/release/\nopenspec/changes/\n")
        self.write("src/pay.py", "new\n")
        self.write("openspec/changes/add-pay/specs/pay/spec.md", "delta\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "feat(pay): pay")
        self.write("docs/release/add-pay/pr.md", "# PR\n\nStatus: accepted by owner, "
                   "2026-01-01, plan review\n")

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, rel, text):
        path = os.path.join(self.repo, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def quiet(self, *argv):
        out = io.StringIO()
        with redirect_stdout(out):
            code = rc.main([*argv, "--change", "add-pay", "--root", self.repo])
        return code, out.getvalue()

    def approve(self):
        code, out = self.quiet("approve")
        self.assertEqual(code, 0, out)
        return git(self.repo, "rev-parse", "HEAD").strip()

    def test_approve_names_the_commit_and_keeps_it(self):
        head = self.approve()
        with open(os.path.join(self.repo, "docs/release/add-pay/pr.md"), encoding="utf-8") as f:
            text = f.read()
        self.assertRegex(text, rf"Status: accepted by owner, \d{{4}}-\d\d-\d\d, acceptance, commit {head}\n$")
        self.assertEqual(git(self.repo, "rev-parse", "refs/gh/approved/add-pay").strip(), head)
        self.assertEqual(rc.approved_commit(self.repo, "add-pay"), head)

    def test_an_old_g4_status_line_still_names_the_approved_commit(self):
        head = git(self.repo, "rev-parse", "HEAD").strip()
        with open(os.path.join(self.repo, "docs/release/add-pay/pr.md"), "a", encoding="utf-8") as f:
            f.write(f"\nStatus: accepted by owner, 2026-01-02, G4, commit {head}\n")
        self.assertEqual(rc.approved_commit(self.repo, "add-pay"), head)

    def test_approve_refuses_uncommitted_work(self):
        self.write("src/pay.py", "newer\n")
        code, out = self.quiet("approve")
        self.assertEqual(code, 1)
        self.assertIn("uncommitted product changes", out)

    def test_passes_when_nothing_changed(self):
        self.approve()
        code, out = self.quiet("approved")
        self.assertEqual(code, 0, out)

    def test_the_archive_amend_of_living_specs_is_allowed(self):
        self.approve()
        self.write("openspec/specs/pay/spec.md", "living\n")
        git(self.repo, "add", "openspec/specs")
        git(self.repo, "commit", "-q", "--amend", "--no-edit")
        code, out = self.quiet("approved")
        self.assertEqual(code, 0, out)

    def test_a_code_change_after_approval_fails(self):
        self.approve()
        self.write("src/pay.py", "sneaky\n")
        self.write("openspec/specs/pay/spec.md", "living\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "--amend", "--no-edit")
        code, out = self.quiet("approved")
        self.assertEqual(code, 1)
        self.assertIn("src/pay.py: changed since the owner approved", out)
        self.assertNotIn("openspec/specs", out)
        self.assertIn("show the owner a new acceptance", out)

    def test_a_new_commit_on_top_fails(self):
        self.approve()
        self.write("src/extra.py", "x\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "more")
        code, out = self.quiet("approved")
        self.assertEqual(code, 1)
        self.assertIn("src/extra.py", out)
        self.assertIn("commit message changed", out)

    def test_uncommitted_work_fails(self):
        self.approve()
        self.write("src/pay.py", "dirty\n")
        code, out = self.quiet("approved")
        self.assertEqual(code, 1)
        self.assertIn("uncommitted product changes", out)

    def test_an_approval_without_a_commit_fails(self):
        code, out = self.quiet("approved")
        self.assertEqual(code, 1)
        self.assertIn("has no `Status: accepted by owner", out)

    def test_the_last_g4_line_counts(self):
        first = self.approve()
        self.write("src/pay.py", "v2\n")
        git(self.repo, "commit", "-qam", "feat(pay): pay v2")
        self.assertEqual(self.quiet("approved")[0], 1)
        second = self.approve()
        self.assertNotEqual(first, second)
        self.assertEqual(self.quiet("approved")[0], 0)


if __name__ == "__main__":
    unittest.main()
