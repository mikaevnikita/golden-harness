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


if __name__ == "__main__":
    unittest.main()
