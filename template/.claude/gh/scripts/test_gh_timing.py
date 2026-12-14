"""Tests for gh_timing.py. Run: python3 -I -m unittest discover -s .claude/gh/scripts -p 'test_*.py'"""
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

CH = "add-payments"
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
        self.write(".claude/phase", "shape\n")

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, text):
        path = os.path.join(self.root, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def report(self):
        try:
            with open(os.path.join(self.root, f"docs/build/{CH}/timing.md"), encoding="utf-8") as f:
                return f.read()
        except FileNotFoundError:
            return ""

    def event(self, kind, agent_id, name):
        return {"hook_event_name": kind, "agent_id": agent_id, "agent_type": name}

    def test_stage_rows_and_the_change_appearing_during_the_first_stage(self):
        self.assertTrue(gh_timing.observe_stage(self.root, at(0)))
        self.assertFalse(gh_timing.observe_stage(self.root, at(1)))  # unchanged
        self.write(".claude/change", CH + "\n")  # shape creates the change
        gh_timing.observe_stage(self.root, at(2))
        self.write(".claude/phase", "design\n")
        self.assertTrue(gh_timing.observe_stage(self.root, at(12, 30)))
        text = self.report()
        self.assertTrue(text.startswith(f"# Timing — {CH}\n\n| what | name |"))
        self.assertIn("| stage | shape | 2026-12-14T10:00:00+00:00 | "
                      "2026-12-14T10:12:30+00:00 | 12m 30s |", text)

    def test_no_change_no_report(self):
        gh_timing.observe_stage(self.root, at(0))
        self.write(".claude/phase", "idle\n")
        gh_timing.observe_stage(self.root, at(5))
        self.assertFalse(os.path.exists(os.path.join(self.root, "docs")))

    def test_subagents_are_paired_by_id(self):
        self.write(".claude/change", CH + "\n")
        gh_timing.on_event(self.root, self.event("SubagentStart", "a1", "implementer"), at(0))
        gh_timing.on_event(self.root, self.event("SubagentStart", "a2", "test-writer"), at(1))
        gh_timing.on_event(self.root, self.event("SubagentStop", "a1", "implementer"), at(4, 10))
        gh_timing.on_event(self.root, self.event("SubagentStop", "a9", "reviewer"), at(5))
        gh_timing.on_event(self.root, self.event("SubagentStop", "x", ""), at(5))  # internal
        text = self.report()
        self.assertIn("| agent | implementer |", text)
        self.assertIn("| 4m 10s |", text)
        self.assertNotIn("reviewer", text)
        with open(os.path.join(self.root, ".claude/timing.json"), encoding="utf-8") as f:
            self.assertEqual(list(json.load(f)["agents"]), ["a2"])

    def test_summary_totals_stages_and_top_agents(self):
        self.write(".claude/change", CH + "\n")
        gh_timing.observe_stage(self.root, at(0))
        for i, (start, stop) in enumerate(((1, 3), (4, 10), (11, 12))):
            name = "planner" if i < 2 else "plan-checker"
            gh_timing.on_event(self.root, self.event("SubagentStart", f"a{i}", name), at(start))
            gh_timing.on_event(self.root, self.event("SubagentStop", f"a{i}", name), at(stop))
        self.write(".claude/phase", "design\n")
        gh_timing.observe_stage(self.root, at(20))
        self.write(".claude/phase", "shape\n")
        gh_timing.observe_stage(self.root, at(30))
        stages, agents = gh_timing.totals(self.root, CH, at(35))
        self.assertEqual(stages, [("shape", 25 * 60), ("design", 10 * 60)])
        self.assertEqual(agents[0], ("planner", 2, 8 * 60))
        text = gh_timing.summary_text(self.root, CH, at(35))
        self.assertIn("total 35m 00s", text)
        self.assertIn("stages: shape 25m 00s, design 10m 00s", text)
        self.assertIn("top agents: planner 8m 00s (2x), plan-checker 1m 00s (1x)", text)
        self.assertIn("nothing recorded", gh_timing.summary_text(self.root, "other", at(35)))

    def test_a_stopped_subagent_leaves_its_wave_task(self):
        self.write(".claude/wave-agents.json", json.dumps({
            "a1": {"task": "1.1", "agent": "implementer"},
            "a2": {"task": "1.2", "agent": "implementer"}}))
        gh_timing.on_event(self.root, self.event("SubagentStop", "a1", "implementer"), at(1))
        with open(os.path.join(self.root, ".claude/wave-agents.json"), encoding="utf-8") as f:
            self.assertEqual(list(json.load(f)), ["a2"])

    def test_parallel_hooks_lose_no_timer_and_no_row(self):
        self.write(".claude/change", CH + "\n")
        gh_timing.observe_stage(self.root, at(0))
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
        rows = [line for line in self.report().splitlines() if line.startswith("| agent |")]
        self.assertEqual(len(rows), workers * rounds)

    def test_durations(self):
        self.assertEqual(gh_timing.duration_text(5), "5s")
        self.assertEqual(gh_timing.duration_text(65), "1m 05s")
        self.assertEqual(gh_timing.duration_text(3 * 3600 + 7 * 60 + 5), "3h 07m")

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
