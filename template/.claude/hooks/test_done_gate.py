"""Tests for done_gate.py. Run: python3 -I -m unittest discover -s .claude/hooks -p 'test_*.py'"""
import json
import multiprocessing
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import done_gate  # noqa: E402

CH = "add-payments"
PATHS = "[paths]\ncode =\n    src/*\nbuild =\n    pyproject.toml\ntests =\n    tests/*\n"
GATE = "make -f .claude/gh/gh.mk gate-fast > docs/build/x/gate-fast.log 2>&1"


def edits(root, agent_id, count):
    """One process of the parallel test: `count` writes by one subagent."""
    for i in range(count):
        done_gate.on_post(root, {"hook_event_name": "PostToolUse", "tool_name": "Write",
                                 "session_id": "s1", "agent_id": agent_id,
                                 "agent_type": "implementer",
                                 "tool_input": {"file_path": f"src/{agent_id}_{i}.py"}})


class DoneGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.realpath(self.tmp.name)
        self.write(".claude/phase", "build:green\n")
        self.write(".claude/change", CH + "\n")
        self.write(".claude/gh/paths.ini", PATHS)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, text):
        path = os.path.join(self.root, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def who(self, agent_id=None, agent_type="implementer"):
        return ({"session_id": "s1", "agent_id": agent_id, "agent_type": agent_type}
                if agent_id else {"session_id": "s1"})

    def edit(self, path, agent_id=None, agent_type="implementer", tool="Edit"):
        done_gate.on_post(self.root, dict(self.who(agent_id, agent_type),
                                          hook_event_name="PostToolUse", tool_name=tool,
                                          tool_input={"file_path": path}))

    def run_cmd(self, command, agent_id=None, failed=False):
        event = dict(self.who(agent_id), tool_name="Bash", tool_input={"command": command})
        if failed:
            event.update(hook_event_name="PostToolUseFailure", error="Exit code 1\nFAILED")
        else:
            event.update(hook_event_name="PostToolUse",
                         tool_response={"stdout": "ok", "stderr": "", "interrupted": False})
        done_gate.on_post(self.root, event)

    def stop(self, agent_id=None, active=False, agent_type="implementer"):
        kind = "SubagentStop" if agent_id else "Stop"
        return done_gate.on_stop(self.root, dict(self.who(agent_id, agent_type),
                                                 hook_event_name=kind, stop_hook_active=active))

    def blocked(self, answer):
        return bool(answer) and answer.get("decision") == "block"

    # -------------------------------------------------------------------------- cases

    def test_a_code_edit_without_a_test_run_blocks_with_the_command(self):
        self.edit("src/pay.py")
        answer = self.stop()
        self.assertTrue(self.blocked(answer))
        self.assertIn("src/pay.py", answer["reason"])
        self.assertIn("make -f .claude/gh/gh.mk gate-fast", answer["reason"])

    def test_a_passing_run_after_the_edit_lets_it_stop(self):
        self.edit("tests/test_pay.py")
        self.run_cmd(GATE)
        self.assertIsNone(self.stop())

    def test_an_edit_after_the_run_makes_it_dirty_again(self):
        self.edit("src/pay.py")
        self.run_cmd("pytest -q tests")
        self.edit("src/pay.py")
        self.assertTrue(self.blocked(self.stop()))

    def test_a_failed_run_does_not_clear(self):
        self.edit("src/pay.py")
        self.run_cmd(GATE, failed=True)
        self.assertTrue(self.blocked(self.stop()))

    def test_in_build_red_a_failing_run_clears(self):
        self.write(".claude/phase", "build:red\n")
        self.edit("tests/test_pay.py", "a1", "test-writer")
        self.run_cmd(GATE, "a1", failed=True)
        self.assertIsNone(self.stop("a1"))

    def test_a_run_with_a_hidden_exit_code_does_not_count(self):
        for command in ("make -f .claude/gh/gh.mk gate-fast | tail -20", "pytest || true",
                        "pytest; echo done", "npm test & wait", "echo pytest", "make lint"):
            with self.subTest(command=command):
                self.edit("src/pay.py")
                self.run_cmd(command)
                self.assertTrue(self.blocked(self.stop()))

    def test_test_commands_that_count(self):
        self.write(".claude/gh/PROJECT.md", "| `test` | `./scripts/run-tests --all` |\n")
        for command in (GATE, "cd api && GH_FILES='src/a.py' make -f .claude/gh/gh.mk gate-task",
                        "python3 -I -m pytest -x", "uv run pytest tests/unit", "npm run test",
                        "go test ./...", "cargo test", "./gradlew test", "dotnet test",
                        "bundle exec rspec", "timeout 600 npx vitest run",
                        "./scripts/run-tests --all > log 2>&1"):
            with self.subTest(command=command):
                self.assertTrue(done_gate.is_test_run(command, done_gate.project_commands(self.root)))

    def test_project_commands_from_commands_mk(self):
        self.write(".claude/gh/commands.mk",
                   "test:  ## all tests\n\t$(gh-todo)\ntest-fast:\n\tbin/check unit $(GH_FILES)\n")
        self.assertEqual(done_gate.project_commands(self.root), ["bin/check unit"])
        self.assertTrue(done_gate.is_test_run("bin/check unit src/a.py",
                                              done_gate.project_commands(self.root)))

    def test_at_most_two_blocks_in_a_row_then_a_warning(self):
        self.edit("src/pay.py")
        self.assertTrue(self.blocked(self.stop()))
        self.assertTrue(self.blocked(self.stop(active=True)))
        answer = self.stop(active=True)
        self.assertFalse(self.blocked(answer))
        self.assertIn("main session", answer["systemMessage"])
        with open(os.path.join(self.root, f"docs/build/{CH}/done-gate.md"), encoding="utf-8") as f:
            self.assertIn("src/pay.py", f.read())
        self.assertIsNone(self.stop())  # the same edits are not blocked again
        self.edit("src/other.py")  # a new edit is
        self.assertTrue(self.blocked(self.stop()))

    def test_a_fresh_stop_restarts_the_count(self):
        self.edit("src/pay.py")
        self.assertTrue(self.blocked(self.stop()))
        self.assertTrue(self.blocked(self.stop()))  # stop_hook_active false: a new turn
        self.assertTrue(self.blocked(self.stop()))

    def test_read_only_agents_are_never_dirty(self):
        for name in ("reviewer", "check-acceptance", "plugin:security-auditor"):
            with self.subTest(name=name):
                self.edit("src/pay.py", "r1", name)
                self.assertIsNone(self.stop("r1", agent_type=name))
        self.assertNotIn("agent:r1", done_gate.read_state(self.root))

    def test_other_paths_and_no_change_do_nothing(self):
        self.edit(f"openspec/changes/{CH}/tasks.md")
        self.edit("pyproject.toml")
        self.edit("/tmp/elsewhere/src/x.py")
        self.assertIsNone(self.stop())
        os.remove(os.path.join(self.root, ".claude/change"))
        self.edit("src/pay.py")
        self.assertIsNone(self.stop())

    def test_in_a_chore_build_and_linter_config_need_a_test_run(self):
        lanes = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "gh", "lanes.ini")
        with open(lanes, encoding="utf-8") as f:
            self.write(".claude/gh/lanes.ini", f.read())
        self.write(f"openspec/changes/{CH}/proposal.md", "## Lane\nchore - bump the linter\n")
        for path in ("pyproject.toml", "ruff.toml", ".github/workflows/ci.yml"):
            with self.subTest(path=path):
                self.edit(path, "c1")
                self.assertTrue(self.blocked(self.stop("c1")))
                self.run_cmd("make -f .claude/gh/gh.mk gate-task", "c1")
                self.assertIsNone(self.stop("c1"))
        self.edit("README.md", "c1")
        self.assertIsNone(self.stop("c1"))

    def test_parallel_agents_are_isolated(self):
        self.edit("src/a.py", "a1")
        self.edit("src/b.py", "a2")
        self.run_cmd(GATE, "a1")
        self.assertIsNone(self.stop("a1"))
        self.assertTrue(self.blocked(self.stop("a2")))
        self.assertIsNone(self.stop())  # the main session wrote nothing
        state = done_gate.read_state(self.root)
        self.assertNotIn("agent:a1", state)  # dropped when it stopped
        self.assertIn("agent:a2", state)

    def test_parallel_writers_lose_no_record(self):
        ctx = multiprocessing.get_context("spawn")
        procs = [ctx.Process(target=edits, args=(self.root, f"w{i}", 5)) for i in range(6)]
        for p in procs:
            p.start()
        for p in procs:
            p.join(60)
            self.assertEqual(p.exitcode, 0)
        state = done_gate.read_state(self.root)
        self.assertEqual(sorted(state), sorted(f"agent:w{i}" for i in range(6)))
        self.assertTrue(all(len(v["files"]) == 5 for v in state.values()))

    def test_the_hook_blocks_through_json_and_never_fails(self):
        script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "done_gate.py")
        env = dict(os.environ, CLAUDE_PROJECT_DIR=self.root)

        def hook(event):
            return subprocess.run([sys.executable, "-I", script], input=json.dumps(event),
                                  capture_output=True, text=True, env=env, timeout=30)

        hook(dict(self.who("a1"), hook_event_name="PostToolUse", tool_name="Write",
                  tool_input={"file_path": "src/a.py"}))
        out = hook(dict(self.who("a1"), hook_event_name="SubagentStop", stop_hook_active=False))
        self.assertEqual(out.returncode, 0)
        self.assertEqual(json.loads(out.stdout)["decision"], "block")
        bad = subprocess.run([sys.executable, "-I", script], input="not json",
                             capture_output=True, text=True, env=env, timeout=30)
        self.assertEqual((bad.returncode, bad.stdout), (0, ""))

    def test_a_subagent_kept_running_keeps_its_wave_task(self):
        self.write(".claude/wave-agents.json", json.dumps({"a1": "1.1"}))
        self.edit("src/a.py", "a1")
        event = dict(self.who("a1"), hook_event_name="SubagentStop", stop_hook_active=False)
        script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "done_gate.py")
        env = dict(os.environ, CLAUDE_PROJECT_DIR=self.root)
        subprocess.run([sys.executable, "-I", script], input=json.dumps(event),
                       capture_output=True, text=True, env=env, timeout=30)
        with open(os.path.join(self.root, ".claude/wave-agents.json"), encoding="utf-8") as f:
            self.assertIn("a1", json.load(f))  # blocked: still bound
        self.run_cmd(GATE, "a1")
        subprocess.run([sys.executable, "-I", script], input=json.dumps(event),
                       capture_output=True, text=True, env=env, timeout=30)
        with open(os.path.join(self.root, ".claude/wave-agents.json"), encoding="utf-8") as f:
            self.assertNotIn("a1", json.load(f))  # stopped: released

    def test_an_agent_in_a_wave_worktree_is_held_in_the_main_checkout(self):
        tree = os.path.join(self.root, ".claude/worktrees/gh-wave-1-1_1")
        os.makedirs(os.path.join(tree, "src"))
        script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "done_gate.py")
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}

        def hook(event):
            return subprocess.run([sys.executable, "-I", script], input=json.dumps(dict(
                event, cwd=tree)), capture_output=True, text=True, env=env, timeout=30)

        hook(dict(self.who("a1"), hook_event_name="PostToolUse", tool_name="Write",
                  tool_input={"file_path": os.path.join(tree, "src/a.py")}))
        out = hook(dict(self.who("a1"), hook_event_name="SubagentStop", stop_hook_active=False))
        self.assertEqual(json.loads(out.stdout)["decision"], "block")
        self.assertIn("src/a.py", json.loads(out.stdout)["reason"])
        self.assertFalse(os.path.exists(os.path.join(tree, ".claude")))


if __name__ == "__main__":
    unittest.main()
