"""Tests for gh_timing.py (the running subagents). Run: python3 -I -m unittest discover -s .claude/gh/scripts -p 'test_*.py'"""
import datetime
import json
import multiprocessing
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gh_timing  # noqa: E402

T0 = datetime.datetime(2026, 12, 14, 10, 0, 0, tzinfo=datetime.timezone.utc)


def at(minutes, seconds=0):
    return T0 + datetime.timedelta(minutes=minutes, seconds=seconds)


def run_agents(root, worker, rounds, kind):
    """One process of the concurrency test: SubagentStart or SubagentStop for its agents."""
    for i in range(rounds):
        gh_timing.on_event(root, {"hook_event_name": kind, "agent_id": f"w{worker}-{i}",
                                  "agent_type": "implementer"}, at(i))


class TimingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.realpath(self.tmp.name)
        os.makedirs(os.path.join(self.root, ".claude"))

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, text):
        path = os.path.join(self.root, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def event(self, kind, agent_id, name):
        return {"hook_event_name": kind, "agent_id": agent_id, "agent_type": name}

    def test_subagents_are_paired_by_id(self):
        gh_timing.on_event(self.root, self.event("SubagentStart", "a1", "implementer"), at(0))
        gh_timing.on_event(self.root, self.event("SubagentStart", "a2", "test-writer"), at(1))
        gh_timing.on_event(self.root, self.event("SubagentStop", "a1", "implementer"), at(4, 10))
        gh_timing.on_event(self.root, self.event("SubagentStop", "a9", "reviewer"), at(5))
        gh_timing.on_event(self.root, self.event("SubagentStop", "x", ""), at(5))  # internal
        with open(os.path.join(self.root, ".claude/timing.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f), {"agents": {"a2": {
                "name": "test-writer", "start": "2026-12-14T10:01:00+00:00"}}})
        self.assertFalse(os.path.exists(os.path.join(self.root, "docs")))  # no report

    def test_an_older_stage_timer_is_dropped(self):
        self.write(".claude/timing.json", json.dumps({"stage": {"name": "design"}, "agents": {}}))
        gh_timing.on_event(self.root, self.event("SubagentStart", "a1", "planner"), at(0))
        self.assertEqual(list(gh_timing.read_state(self.root)), ["agents"])

    def test_a_stopped_subagent_leaves_its_wave_task(self):
        self.write(".claude/wave-agents.json", json.dumps({
            "a1": {"task": "1.1", "agent": "implementer"},
            "a2": {"task": "1.2", "agent": "implementer"}}))
        gh_timing.on_event(self.root, self.event("SubagentStop", "a1", "implementer"), at(1))
        with open(os.path.join(self.root, ".claude/wave-agents.json"), encoding="utf-8") as f:
            self.assertEqual(list(json.load(f)), ["a2"])

    def test_parallel_hooks_lose_no_agent(self):
        workers, rounds = 8, 5
        ctx = multiprocessing.get_context("spawn")
        for kind in ("SubagentStart", "SubagentStop"):
            procs = [ctx.Process(target=run_agents, args=(self.root, w, rounds, kind))
                     for w in range(workers)]
            for p in procs:
                p.start()
            for p in procs:
                p.join(60)
                self.assertEqual(p.exitcode, 0)
            if kind == "SubagentStart":
                self.assertEqual(len(gh_timing.read_state(self.root)["agents"]),
                                 workers * rounds)
        self.assertEqual(gh_timing.read_state(self.root)["agents"], {})

    def test_hook_never_fails(self):
        script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gh_timing.py")
        env = dict(os.environ, CLAUDE_PROJECT_DIR=self.root)
        for payload in ("not json", json.dumps(self.event("SubagentStart", "a", "planner"))):
            res = subprocess.run([sys.executable, "-I", script, "hook"], input=payload, env=env,
                                 capture_output=True, text=True, check=False)
            self.assertEqual((res.returncode, res.stdout), (0, ""))
        self.assertTrue(os.path.isfile(os.path.join(self.root, ".claude/timing.json")))


class WatchdogTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.realpath(self.tmp.name)
        os.makedirs(os.path.join(self.root, ".claude"))
        self.session = os.path.join(self.root, "projects", "p", "s1.jsonl")

    def tearDown(self):
        self.tmp.cleanup()

    def start(self, agent_id, name="implementer"):
        gh_timing.on_event(self.root, {"hook_event_name": "SubagentStart", "agent_id": agent_id,
                                       "agent_type": name, "transcript_path": self.session}, at(0))
        return os.path.join(self.root, "projects", "p", "s1", "subagents",
                            f"agent-{agent_id}.jsonl")

    def transcript(self, path, entries, age):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            for e in entries:
                f.write(json.dumps(e) + "\n")
        t = 1_000_000.0 - age
        os.utime(path, (t, t))

    def test_the_transcript_path_is_kept_at_start(self):
        path = self.start("a1")
        agents = gh_timing.read_state(self.root)["agents"]
        self.assertEqual(agents["a1"]["transcript"], path)
        gh_timing.on_event(self.root, {"hook_event_name": "SubagentStart", "agent_id": "a2",
                                       "agent_type": "planner",
                                       "agent_transcript_path": "/x/agent-a2.jsonl"}, at(0))
        self.assertEqual(gh_timing.read_state(self.root)["agents"]["a2"]["transcript"],
                         "/x/agent-a2.jsonl")

    def test_a_silent_wait_for_the_model_is_a_stall(self):
        waiting = self.start("a1")
        self.transcript(waiting, [{"type": "user", "message": {"content": [
            {"type": "tool_result"}]}}, {"type": "api-request"}], age=11 * 60)
        fresh = self.start("a2", "test-writer")
        self.transcript(fresh, [{"type": "api-request"}], age=60)
        rows = gh_timing.stalled(self.root, 10, at=1_000_000.0)
        self.assertEqual([(r[0], r[3]) for r in rows], [("a1", "model")])
        self.assertIn("TaskStop a1", gh_timing.stall_line(rows[0]))

    def test_a_running_tool_gets_twice_the_time(self):
        path = self.start("a1")
        call = {"type": "assistant", "message": {"content": [{"type": "tool_use"}]}}
        self.transcript(path, [call], age=15 * 60)
        self.assertEqual(gh_timing.stalled(self.root, 10, at=1_000_000.0), [])
        self.transcript(path, [call], age=21 * 60)
        self.assertEqual([r[3] for r in gh_timing.stalled(self.root, 10, at=1_000_000.0)],
                         ["tool"])

    def test_no_transcript_is_never_a_stall(self):
        self.start("a1")
        self.assertEqual(gh_timing.stalled(self.root, 10, at=1_000_000.0), [])
        self.assertEqual(gh_timing.idle(self.root, at=1_000_000.0)[0][2:4], (None, "unknown"))

    def test_watch_names_a_stall_once(self):
        path = self.start("a1")
        self.transcript(path, [{"type": "api-request"}], age=30 * 60)
        lines = []
        gh_timing.watch(self.root, 10, 0, rounds=3, sleep=lambda s: None, say=lines.append)
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith("STALLED a1 implementer"))

    def test_stopped_drops_the_agent_and_its_wave_task(self):
        self.start("a1")
        with open(os.path.join(self.root, ".claude/wave-agents.json"), "w",
                  encoding="utf-8") as f:
            json.dump({"a1": {"task": "1.1", "agent": "implementer"}}, f)
        gh_timing.stop_agent(self.root, "a1")
        self.assertEqual(gh_timing.read_state(self.root)["agents"], {})
        with open(os.path.join(self.root, ".claude/wave-agents.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f), {})


if __name__ == "__main__":
    unittest.main()
