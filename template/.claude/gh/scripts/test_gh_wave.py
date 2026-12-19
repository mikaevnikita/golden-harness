"""Tests of gh_wave.py: a wave's worktrees, the merge of their branches, the merged tests."""
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gh_wave  # noqa: E402
import tamper_check  # noqa: E402

CH = "pay"
PATHS = "[paths]\ncode =\n    src/*\ntests =\n    tests/*\n"
TASKS = {"1.1": ["src/a.py", "tests/test_a.py", "src/shared.py", "tests/test_shared.py"],
         "1.2": ["src/b.py", "tests/test_b.py", "src/shared.py", "tests/test_shared.py"]}
SHARED = "def one():\n    return 1\n"
TEST_SHARED = "def test_one():\n    assert one() == 1\n"


def quiet(*_args, **_kwargs):
    pass


class PathTests(unittest.TestCase):
    def test_a_path_in_a_wave_worktree_belongs_to_the_main_checkout(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = os.path.realpath(tmp)
            tree = os.path.join(root, ".claude", "worktrees", "gh-wave-1-1_1")
            os.makedirs(os.path.join(tree, "src"))
            self.assertEqual(gh_wave.main_root(os.path.join(tree, "src")), root)
            self.assertEqual(gh_wave.tree_root(os.path.join(tree, "src")), tree)
            self.assertEqual(gh_wave.main_root(root), root)
            self.assertIsNone(gh_wave.tree_root(root))
            other = os.path.join(root, ".claude", "worktrees", "agent-x")
            os.makedirs(other)
            self.assertEqual(gh_wave.main_root(other), other)  # not a wave's worktree

    def test_locate_names_the_task_of_a_known_worktree(self):
        with tempfile.TemporaryDirectory() as root:
            gh_wave.save_wave(root, {"change": CH, "wave": 1, "tasks": {"1.1": []},
                                     "trees": {"1.1": {"name": "gh-wave-1-1_1"}}})
            self.assertEqual(gh_wave.locate(root, ".claude/worktrees/gh-wave-1-1_1/src/a.py"),
                             ("1.1", "src/a.py"))
            self.assertEqual(gh_wave.locate(root, ".claude/worktrees/gh-wave-9-x/src/a.py"),
                             ("", "src/a.py"))
            self.assertEqual(gh_wave.locate(root, "src/a.py"), (None, "src/a.py"))

    def test_a_worktree_path_is_refused_outside_its_root(self):
        with tempfile.TemporaryDirectory() as root:
            for name in ("../x", "gh-wave-1/../../x", "other", ""):
                with self.subTest(name=name):
                    with self.assertRaises(gh_wave.WaveError):
                        gh_wave.tree_path(root, {"name": name})


class WaitingTests(unittest.TestCase):
    """A task that waits for the owner holds only itself and the tasks behind it."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.realpath(self.tmp.name)
        os.makedirs(os.path.join(self.root, ".claude"))
        os.makedirs(os.path.join(self.root, "openspec/changes", CH))
        with open(os.path.join(self.root, "openspec/changes", CH, "tasks.md"), "w",
                  encoding="utf-8") as f:
            f.write("- [ ] 1.1 a — blocked by: none\n- [ ] 1.2 b — blocked by: 1.1\n"
                    "- [ ] 1.3 c — blocked by: 1.2\n- [ ] 1.4 d — blocked by: none\n")

    def tearDown(self):
        self.tmp.cleanup()

    def test_held_follows_the_blockers_through_other_tasks(self):
        blockers = {"1.1": [], "1.2": ["1.1"], "1.3": ["1.2"], "1.4": []}
        self.assertEqual(gh_wave.held(blockers, {"1.1": {}}), {"1.1", "1.2", "1.3"})
        self.assertEqual(gh_wave.held(blockers, {}), set())

    def test_wait_needs_a_question_and_answered_a_waiting_task(self):
        with self.assertRaises(gh_wave.WaveError):
            gh_wave.wait(self.root, CH, "1.1", " ", "t")
        with self.assertRaises(gh_wave.WaveError):
            gh_wave.answered(self.root, CH, "1.1")

    def cli(self, *args):
        out = io.StringIO()
        cwd = os.getcwd()
        os.chdir(self.root)
        try:
            with redirect_stdout(out):
                code = gh_wave.main(list(args))
        finally:
            os.chdir(cwd)
        return code, out.getvalue()

    def test_the_cli_records_lists_and_releases_a_wait_in_any_stage(self):
        with open(os.path.join(self.root, ".claude/phase"), "w", encoding="utf-8") as f:
            f.write("build:green\n")
        code, out = self.cli("wait", "1.1", "--change", CH, "--question", "Round half up?")
        self.assertEqual(code, 0, out)
        code, out = self.cli("waiting", "--change", CH)
        self.assertIn("waiting 1.1", out)
        self.assertIn("Round half up?", out)
        self.assertIn("held behind them: 1.2, 1.3\n", out)
        self.assertEqual(self.cli("answered", "1.1", "--change", CH)[0], 0)
        self.assertIn("no task waits", self.cli("waiting", "--change", CH)[1])
        self.assertEqual(self.cli("answered", "1.1", "--change", CH)[0], 1)


class WaveTests(unittest.TestCase):
    """A real repository with a wave of two tasks in worktrees."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.realpath(self.tmp.name)
        self.git("init", "-q", "-b", "feature/pay")
        self.write(".claude/gh/paths.ini", PATHS)
        self.write(".claude/phase", "build:green\n")
        self.write(".claude/change", f"{CH}\n")
        exclude = os.path.join(self.root, ".git", "info", "exclude")
        os.makedirs(os.path.dirname(exclude), exist_ok=True)
        with open(exclude, "a", encoding="utf-8") as f:
            f.write("/.claude/\n")
        self.write("src/shared.py", SHARED)
        self.write("tests/test_shared.py", TEST_SHARED)
        self.git("add", "-A")
        self.git("commit", "-qm", "base")

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args, cwd=None):
        return subprocess.run(["git", "-c", "user.email=t@example.com", "-c", "user.name=t",
                               *args], cwd=cwd or self.root, check=True, capture_output=True,
                              text=True)

    def write(self, rel, text, root=None):
        path = os.path.join(root or self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def read(self, rel):
        with open(os.path.join(self.root, rel), encoding="utf-8") as f:
            return f.read()

    def start(self, tasks=None):
        trees = gh_wave.start(self.root, CH, 1, 2, tasks or TASKS, say=quiet)
        return {t: gh_wave.tree_path(self.root, tr) for t, tr in trees.items()}

    def attributes(self, text):
        rel = self.git("rev-parse", "--git-path", "info/attributes").stdout.strip()
        self.write(rel, text)

    def test_start_cuts_a_worktree_per_task_with_the_local_state_linked(self):
        self.write("src/wip.py", "wip\n")  # uncommitted work becomes the wave's base
        trees = self.start()
        self.assertEqual(sorted(trees), ["1.1", "1.2"])
        for path in trees.values():
            with open(os.path.join(path, "src/wip.py"), encoding="utf-8") as f:
                self.assertEqual(f.read(), "wip\n")
            self.assertTrue(os.path.islink(os.path.join(path, ".claude", "phase")))
            self.assertFalse(os.path.exists(os.path.join(path, ".claude", "worktrees")))
            self.assertEqual(gh_wave.main_root(os.path.join(path, "src")), self.root)
        log = self.git("log", "--format=%s").stdout
        self.assertIn(f"wip: {CH} wave 1 base", log)
        self.assertNotIn(".claude", self.git("show", "--stat", "HEAD").stdout)
        with self.assertRaises(gh_wave.WaveError):
            self.start()  # the old wave still has worktrees

    def test_branches_without_conflicts_merge_in_task_order(self):
        trees = self.start()
        self.write("src/a.py", "a\n", trees["1.1"])
        self.write("src/b.py", "b\n", trees["1.2"])
        code, files = gh_wave.merge(self.root, CH, say=quiet)
        self.assertEqual((code, files), (0, []))
        self.assertEqual((self.read("src/a.py"), self.read("src/b.py")), ("a\n", "b\n"))
        subjects = self.git("log", "--format=%s", "-3").stdout.splitlines()
        self.assertEqual(subjects[:2], [f"merge: {CH} wave 1 task 1.2",
                                        f"merge: {CH} wave 1 task 1.1"])
        self.assertEqual(gh_wave.read_wave(self.root)["merged"], ["1.1", "1.2"])
        gh_wave.clean(self.root, say=quiet)
        self.assertFalse(os.path.exists(os.path.join(self.root, gh_wave.WORKTREES)))
        self.assertNotIn("gh-wave/", self.git("branch").stdout)
        self.assertNotIn("trees", gh_wave.read_wave(self.root))

    def test_a_file_outside_the_task_is_refused_at_commit(self):
        trees = self.start()
        self.write("src/b.py", "b\n", trees["1.1"])
        with self.assertRaisesRegex(gh_wave.WaveError, "outside its `Files:`"):
            gh_wave.merge(self.root, CH, say=quiet)

    def test_a_conflict_waits_for_the_merger_then_continues(self):
        trees = self.start()
        self.write("src/shared.py", SHARED + "\ndef two():\n    return 2\n", trees["1.1"])
        self.write("src/shared.py", SHARED + "\ndef three():\n    return 3\n", trees["1.2"])
        code, files = gh_wave.merge(self.root, CH, say=quiet)
        self.assertEqual((code, files), (2, ["src/shared.py"]))
        self.assertEqual(gh_wave.read_wave(self.root)["merging"], "1.2")
        with self.assertRaisesRegex(gh_wave.WaveError, "still in conflict"):
            gh_wave.merge_continue(self.root, CH, say=quiet)
        self.write("src/shared.py", SHARED + "\ndef two():\n    return 2\n<<<<<<< HEAD\n")
        self.git("add", "src/shared.py")
        with self.assertRaisesRegex(gh_wave.WaveError, "conflict markers"):
            gh_wave.merge_continue(self.root, CH, say=quiet)
        both = SHARED + "\ndef two():\n    return 2\n\n\ndef three():\n    return 3\n"
        self.write("src/shared.py", both)
        self.git("add", "src/shared.py")
        self.assertEqual(gh_wave.merge_continue(self.root, CH, say=quiet), (0, []))
        self.assertEqual(self.read("src/shared.py"), both)

    def test_a_blocked_task_is_left_out_and_its_seal_put_back(self):
        trees = self.start()
        self.write("src/shared.py", "def one():\n    return 11\n", trees["1.1"])
        self.write("src/shared.py", "def one():\n    return 12\n", trees["1.2"])
        self.write("tests/test_b.py", "def test_b():\n    assert True\n", trees["1.2"])
        ok, _ = tamper_check.seal_tree(self.root, trees["1.2"], CH, "build:red")
        self.assertTrue(ok)
        seal = tamper_check.read_seal(self.root, CH)
        self.assertIn("tests/test_b.py", seal["files"])
        self.assertEqual(gh_wave.merge(self.root, CH, say=quiet)[0], 2)
        self.assertEqual(gh_wave.merge_skip(self.root, "1.2", CH, say=quiet), (0, []))
        wave = gh_wave.read_wave(self.root)
        self.assertEqual((wave["merged"], wave["blocked"], wave["merging"]),
                         (["1.1"], ["1.2"], None))
        self.assertEqual(self.read("src/shared.py"), "def one():\n    return 11\n")
        self.assertFalse(os.path.exists(os.path.join(self.root, "tests/test_b.py")))
        self.assertNotIn("tests/test_b.py", tamper_check.read_seal(self.root, CH)["files"])
        gh_wave.clean(self.root, say=quiet)
        self.assertNotIn("gh-wave/", self.git("branch").stdout)

    def test_an_unmerged_wave_is_cleaned_only_by_force(self):
        self.start()
        with self.assertRaisesRegex(gh_wave.WaveError, "neither merged nor skipped"):
            gh_wave.clean(self.root, say=quiet)
        gh_wave.clean(self.root, force=True, say=quiet)
        self.assertNotIn("gh-wave/", self.git("branch").stdout)

    def test_a_union_attribute_merges_without_an_agent(self):
        self.attributes("tests/test_shared.py merge=union\n")
        trees = self.start()
        for task, name in (("1.1", "two"), ("1.2", "three")):
            self.write("tests/test_shared.py",
                       TEST_SHARED + f"\n\ndef test_{name}():\n    assert True\n", trees[task])
            self.assertTrue(tamper_check.seal_tree(self.root, trees[task], CH, "build:red")[0])
        self.assertEqual(gh_wave.merge(self.root, CH, say=quiet), (0, []))
        text = self.read("tests/test_shared.py")
        self.assertIn("def test_two", text)
        self.assertIn("def test_three", text)
        sealed = tamper_check.read_seal(self.root, CH)["files"]["tests/test_shared.py"]
        self.assertEqual(sealed["sha256"], tamper_check.file_hash(self.root,
                                                                   "tests/test_shared.py"))

    def test_a_merge_that_drops_a_test_is_refused(self):
        trees = self.start()
        for task, name in (("1.1", "two"), ("1.2", "three")):
            self.write("tests/test_shared.py",
                       TEST_SHARED + f"\n\ndef test_{name}():\n    assert True\n", trees[task])
            tamper_check.seal_tree(self.root, trees[task], CH, "build:red")
        self.assertEqual(gh_wave.merge(self.root, CH, say=quiet)[0], 2)
        self.git("checkout", "--ours", "tests/test_shared.py")
        self.git("add", "tests/test_shared.py")
        code, problems = gh_wave.merge_continue(self.root, CH, say=quiet)
        self.assertEqual(code, 1)
        self.assertTrue(any("dropped a line task 1.2 added" in p for p in problems), problems)
        self.assertTrue(any("2 tests after the merge, the sides add up to 3" in p
                            for p in problems), problems)

    def test_a_test_changed_after_its_seal_is_refused(self):
        trees = self.start()
        self.write("tests/test_a.py", "def test_a():\n    assert 1 == 1\n", trees["1.1"])
        tamper_check.seal_tree(self.root, trees["1.1"], CH, "build:red")
        self.write("tests/test_a.py", "def test_a():\n    assert True\n", trees["1.1"])
        code, problems = gh_wave.merge(self.root, CH, say=quiet)
        self.assertEqual(code, 1)
        self.assertIn("tests/test_a.py: task 1.1 changed it after its RED seal", problems)

    def test_a_generated_file_is_regenerated_not_text_merged(self):
        self.write("src/gen.txt", "base\n")
        self.git("add", "src/gen.txt")
        self.git("commit", "-qm", "gen")
        self.attributes("src/gen.txt gh-regen=regen\n")
        mk = os.path.join(self.root, "regen.mk")
        with open(mk, "w", encoding="utf-8") as f:
            f.write("regen:\n\tcat src/*.py > src/gen.txt\n")
        tasks = {"1.1": ["src/a.py", "src/gen.txt"], "1.2": ["src/b.py", "src/gen.txt"]}
        trees = self.start(tasks)
        for task, name in (("1.1", "a"), ("1.2", "b")):
            self.write(f"src/{name}.py", f"{name}\n", trees[task])
            self.write("src/gen.txt", f"generated {name}\n", trees[task])
            gh_wave.commit_tree(self.root, gh_wave.read_wave(self.root), task)
        wave = gh_wave.read_wave(self.root)
        make = ("make", "-f", mk)
        for task in ("1.1", "1.2"):
            left = gh_wave.merge_branch(self.root, wave["trees"][task]["branch"], wave["base"],
                                        f"merge {task}", make=make, say=quiet)
            self.assertEqual(left, [], task)
            self.git("commit", "-qm", f"merge {task}")
        self.assertEqual(self.read("src/gen.txt"), "a\nb\n" + SHARED)

    def test_the_cli_merges_only_in_build_merge(self):
        self.start()
        cwd = os.getcwd()
        os.chdir(self.root)
        try:
            err = io.StringIO()
            with redirect_stdout(io.StringIO()):
                old, sys.stderr = sys.stderr, err
                try:
                    self.assertEqual(gh_wave.main(["merge"]), 1)
                finally:
                    sys.stderr = old
            self.assertIn("stage build:merge", err.getvalue())
            self.write(".claude/phase", "build:merge\n")
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(gh_wave.main(["merge"]), 0)
            self.assertIn("merge: PASS", out.getvalue())
        finally:
            os.chdir(cwd)


if __name__ == "__main__":
    unittest.main()
