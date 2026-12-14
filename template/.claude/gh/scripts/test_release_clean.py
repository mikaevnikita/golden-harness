"""Tests for release_clean.py (needs git). Run: python3 -I -m unittest discover -s scripts"""
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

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


FAKE_OPENSPEC = '''import os, shutil, sys
assert sys.argv[1:3] == ["archive", "add-pay"] and "--yes" in sys.argv, sys.argv
assert os.path.isfile("openspec/schemas/tdd-clean/schema.yaml")
src = "openspec/changes/add-pay"
for cap in os.listdir(os.path.join(src, "specs")):
    os.makedirs(os.path.join("openspec/specs", cap), exist_ok=True)
    shutil.copy(os.path.join(src, "specs", cap, "spec.md"), os.path.join("openspec/specs", cap, "spec.md"))
os.makedirs("openspec/changes/archive", exist_ok=True)
shutil.move(src, "openspec/changes/archive/2026-12-13-add-pay")
'''


class BuildAndCheckTests(unittest.TestCase):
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
        git(self.repo, "checkout", "-qb", "gh/add-pay")
        self.write(".claude/gh/PROJECT.md", PROJECT)
        self.write("CLAUDE.md", "rules\n")
        self.write(".claude/phase", "release\n")
        self.write(".claude/settings.json", "{\"team\": true, \"hooks\": {}}\n")
        self.write("docs/build/add-pay/review.md", "report\n")
        self.write("src/pay.py", "def pay():\n    return 1\n")
        self.write("openspec/specs/pay/spec.md", "spec\n")
        self.write("data/big.bin", "x" * 2048)
        os.remove(os.path.join(self.repo, "src/old.py"))
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "work")
        self.wt = os.path.join(self.tmp.name, "wt")
        self.cwd = os.getcwd()
        os.chdir(self.repo)

    def tearDown(self):
        os.chdir(self.cwd)
        self.tmp.cleanup()

    def write(self, rel, text):
        path = os.path.join(self.repo, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def quiet(self, argv):
        out = io.StringIO()
        with redirect_stdout(out):
            code = rc.main(argv)
        return code, out.getvalue()

    def test_build_takes_code_and_specs_and_leaves_out_workflow(self):
        code, out = self.quiet(["build", "--change", "add-pay", "--base", "main",
                                "--worktree", self.wt])
        self.assertEqual(code, 0, out)
        self.assertEqual(git(self.wt, "branch", "--show-current").strip(), "pr/add-pay")
        files = set(rc.list_files(self.wt))
        self.assertIn("src/pay.py", files)
        self.assertIn("openspec/specs/pay/spec.md", files)
        self.assertIn("README.md", files)
        self.assertNotIn("src/old.py", files)
        for gone in ("CLAUDE.md", ".claude/phase", "docs/build/add-pay/review.md",
                     "data/big.bin", ".claude/gh/PROJECT.md"):
            self.assertNotIn(gone, files)
        self.assertIn("data/big.bin (2048 bytes > limit 1024)", out)
        self.assertEqual(git(self.wt, "log", "--format=%s"), "base\n")  # nothing committed
        with open(os.path.join(self.wt, ".gitignore"), encoding="utf-8") as f:
            ignore = f.read().splitlines()
        self.assertIn("vendor/", ignore)
        self.assertNotIn(".claude/", ignore)  # the base tracks a file under it
        with open(os.path.join(self.wt, ".claude", "settings.json"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "{\"team\": true}\n")  # the workflow's merge left out

    def test_build_archives_the_change_inside_the_worktree(self):
        fake = os.path.join(self.tmp.name, "fake_openspec.py")
        with open(fake, "w", encoding="utf-8") as f:
            f.write(FAKE_OPENSPEC)
        self.write("openspec/changes/add-pay/proposal.md", "why\n")
        self.write("openspec/changes/add-pay/tasks.md", "- [x] 1.1 pay\n")
        self.write("openspec/changes/add-pay/specs/pay/spec.md", "merged spec\n")
        self.write("openspec/schemas/tdd-clean/schema.yaml", "name: tdd-clean\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "docs")
        os.environ["GH_OPENSPEC"] = f"{sys.executable} {fake}"
        try:
            code, out = self.quiet(["build", "--change", "add-pay", "--base", "main",
                                    "--worktree", self.wt])
        finally:
            del os.environ["GH_OPENSPEC"]
        self.assertEqual(code, 0, out)
        files = set(rc.list_files(self.wt))
        self.assertNotIn("openspec/changes/add-pay/tasks.md", files)
        self.assertFalse(any(p.startswith(("openspec/changes/", "openspec/schemas/"))
                             for p in files), files)
        with open(os.path.join(self.wt, "openspec/specs/pay/spec.md"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "merged spec\n")
        self.assertIn("openspec/specs/pay/spec.md",
                      git(self.wt, "diff", "--cached", "--name-only").split())
        self.assertIn("add-pay archived in the worktree", out)
        code, out = self.quiet(["check", "--dir", self.wt])
        self.assertEqual(code, 0, out)

    def test_build_fails_when_openspec_fails(self):
        self.write("openspec/changes/add-pay/proposal.md", "why\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "docs")
        os.environ["GH_OPENSPEC"] = "false"
        try:
            with self.assertRaises(SystemExit):
                self.quiet(["build", "--change", "add-pay", "--base", "main",
                            "--worktree", self.wt])
        finally:
            del os.environ["GH_OPENSPEC"]

    def test_check_passes_on_clean_worktree(self):
        self.quiet(["build", "--change", "add-pay", "--base", "main", "--worktree", self.wt])
        code, out = self.quiet(["check", "--dir", self.wt])
        self.assertEqual(code, 0, out)  # .claude/settings.json is excluded but unchanged from base

    def test_check_reports_an_excluded_path_changed_from_base(self):
        self.quiet(["build", "--change", "add-pay", "--base", "main", "--worktree", self.wt])
        with open(os.path.join(self.wt, ".claude", "settings.json"), "w", encoding="utf-8") as f:
            f.write("{}\n")
        code, out = self.quiet(["check", "--dir", self.wt])
        self.assertEqual(code, 1)
        self.assertIn(".claude/settings.json: excluded path", out)

    def test_check_reports_secrets_excluded_paths_and_size(self):
        d = os.path.join(self.tmp.name, "dirty")
        os.makedirs(os.path.join(d, ".claude"))
        files = {
            "app.py": 'API_KEY = "abcdefghijklmnop1234"\n',
            "ok.py": 'API_KEY = "abcdefghijklmnop1234"  # gh: allow-secret\n',
            "key.pem": "-----BEGIN PRIVATE KEY-----\n",
            ".claude/phase": "x\n",
            "big.txt": "y" * 2000,
        }
        for rel, text in files.items():
            with open(os.path.join(d, rel), "w", encoding="utf-8") as f:
                f.write(text)
        code, out = self.quiet(["check", "--dir", d])
        self.assertEqual(code, 1)
        self.assertIn("app.py:1: possible hardcoded credential", out)
        self.assertIn("key.pem:1: possible private key", out)
        self.assertIn(".claude/phase: excluded path", out)
        self.assertIn("big.txt: 2000 bytes > limit 1024", out)
        self.assertNotIn("ok.py", out)

    def build_error(self, *extra):
        argv = ["build", "--change", "add-pay", "--base", "main", "--worktree", self.wt, *extra]
        with self.assertRaises(SystemExit) as e:
            rc.main(argv)
        return str(e.exception.code)

    def test_build_explains_a_missing_base(self):
        msg = self.build_error("--base", "develop")
        self.assertIn("base 'develop' is not a commit", msg)
        self.assertIn("git fetch origin develop", msg)
        self.assertFalse(os.path.exists(self.wt))

    def test_build_explains_a_base_only_on_the_remote(self):
        git(self.repo, "update-ref", "refs/remotes/origin/develop", "main")
        self.assertIn("pass --base origin/develop", self.build_error("--base", "develop"))

    def test_build_explains_a_leftover_worktree_folder(self):
        os.makedirs(self.wt)
        msg = self.build_error()
        self.assertIn("already exists", msg)
        self.assertIn("git worktree remove --force", msg)

    def test_build_prunes_a_worktree_whose_folder_was_deleted(self):
        git(self.repo, "worktree", "add", "-q", "-b", "scratch", self.wt, "main")
        shutil.rmtree(self.wt)
        self.assertEqual(self.quiet(["build", "--change", "add-pay", "--base", "main",
                                     "--worktree", self.wt])[0], 0)

    def test_build_names_the_branch_by_the_team_pattern(self):
        self.write(".claude/gh/defaults.ini", "[project]\nbranch = feature/<name>  ; team\n")
        code, out = self.quiet(["build", "--change", "add-pay", "--base", "main",
                                "--worktree", self.wt])
        self.assertEqual(code, 0, out)
        self.assertEqual(git(self.wt, "branch", "--show-current").strip(), "feature/add-pay")

    def test_build_refuses_existing_branch(self):
        git(self.repo, "branch", "pr/add-pay")
        with self.assertRaises(SystemExit):
            rc.main(["build", "--change", "add-pay", "--base", "main", "--worktree", self.wt])


if __name__ == "__main__":
    unittest.main()
