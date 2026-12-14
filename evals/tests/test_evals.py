"""Tests of evals/run.py, evallib.py and the tasks' checks. They never call claude: a fake
transcript and the tasks' reference outputs stand in for the agents.
Run from evals/: python3 -m unittest"""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import evallib  # noqa: E402
import run  # noqa: E402

FIXTURE = os.path.join(HERE, "fixtures", "stream-reviewer.jsonl")
REFERENCE = {"reviewer-planted": "reference", "reviewer-clean": "reference",
             "test-writer-red": "reference", "implementer-green": "reference"}


def fake_transcript(folder, agent):
    """A transcript next to the work dir (not inside it: the checks look at changed files)."""
    path = folder.rstrip("/") + ".transcript.jsonl"
    with open(path, "w", encoding="utf-8") as f:
        f.write(json.dumps({"type": "assistant", "parent_tool_use_id": None, "message": {
            "content": [{"type": "tool_use", "name": "Agent",
                         "input": {"subagent_type": agent}}]}}) + "\n")
        f.write(json.dumps({"type": "result", "total_cost_usd": 0.02, "duration_ms": 2000}) + "\n")
    return path


class TranscriptTest(unittest.TestCase):
    def test_stream_json_gives_the_agents_cost_time_and_tool_calls(self):
        info = evallib.parse_transcript(FIXTURE)
        self.assertEqual(info["agents"], ["reviewer"])
        self.assertEqual(info["cost_usd"], 0.1834)
        self.assertEqual(info["duration_s"], 81.234)
        self.assertEqual(info["turns"], 4)
        self.assertFalse(info["is_error"])
        self.assertEqual(info["denials"], 0)
        self.assertEqual([c["name"] for c in info["tool_calls"]], ["Agent", "Bash"])
        self.assertEqual(info["tool_calls"][1]["parent"], "toolu_1")

    def test_a_session_that_waits_for_a_background_agent_adds_up_its_results(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        path = os.path.join(tmp, "t.jsonl")
        with open(path, "w") as f:
            f.write(json.dumps({"type": "result", "total_cost_usd": 0.017, "duration_ms": 25000,
                                "num_turns": 2, "result": "launched",
                                "permission_denials": [{"tool_name": "Bash"}]}) + "\n")
            f.write(json.dumps({"type": "result", "total_cost_usd": 0.017, "duration_ms": 11000,
                                "num_turns": 3, "result": "BLOCKED"}) + "\n")
        info = evallib.parse_transcript(path)
        self.assertEqual((info["cost_usd"], info["duration_s"], info["turns"]), (0.017, 36.0, 5))
        self.assertEqual((info["denials"], info["text"]), (1, "BLOCKED"))

    def test_a_json_array_transcript_is_read_too(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        events = evallib.read_events(FIXTURE)
        path = os.path.join(tmp, "t.json")
        with open(path, "w") as f:
            json.dump(events, f)
        self.assertEqual(evallib.parse_transcript(path)["agents"], ["reviewer"])

    def test_a_missing_transcript_has_no_agents_and_no_cost(self):
        info = evallib.parse_transcript("/nonexistent/t.jsonl")
        self.assertEqual((info["agents"], info["cost_usd"]), ([], None))


class MatchPlantedTest(unittest.TestCase):
    PLANTED = [{"id": "a", "where": [{"file": "x.py", "lines": [1, 5]}]},
               {"id": "b", "where": [{"file": "x.py", "lines": [4, 9]}]}]

    def finding(self, fid, line, proven=True, severity="must-fix"):
        return {"id": fid, "file": "x.py", "line": line, "proven": proven, "severity": severity}

    def test_one_finding_counts_for_one_bug_only(self):
        found = evallib.match_planted([self.finding("F-1", 4)], self.PLANTED)
        self.assertEqual(len(found), 1)

    def test_two_findings_in_the_overlap_count_for_both_bugs(self):
        found = evallib.match_planted([self.finding("F-1", 4), self.finding("F-2", 5)],
                                      self.PLANTED)
        self.assertEqual(sorted(found), ["a", "b"])

    def test_unproven_and_nit_findings_do_not_count(self):
        found = evallib.match_planted([self.finding("F-1", 2, proven=False),
                                       self.finding("F-2", 2, severity="nit")], self.PLANTED)
        self.assertEqual(found, {})


class ChecksTest(unittest.TestCase):
    """Each task's check fails on the untouched setup and passes on its reference output."""

    def run_check(self, name, with_reference, agent=None):
        task = evallib.load_task(os.path.join(evallib.TASKS, name))
        work = tempfile.mkdtemp(prefix="gh-eval-test-")
        self.addCleanup(shutil.rmtree, work, True)
        evallib.setup_workdir(task, work)
        if with_reference:
            evallib.overlay(os.path.join(task["dir"], REFERENCE[name]), work)
        transcript = fake_transcript(work, agent if agent is not None else task["agent"])
        self.addCleanup(os.remove, transcript)
        res = subprocess.run([sys.executable, os.path.join(task["dir"], "check.py"), work,
                              transcript], capture_output=True, text=True, timeout=300)
        return res.returncode, evallib.read_verdict(res.stdout)

    def test_every_task_fails_untouched_and_passes_with_its_reference(self):
        for name in evallib.all_tasks():
            with self.subTest(task=name):
                code, v = self.run_check(name, with_reference=False)
                self.assertEqual((code, v["pass"]), (1, False), v)
                code, v = self.run_check(name, with_reference=True)
                self.assertEqual((code, v["pass"]), (0, True), v)

    def test_the_reference_fails_when_the_agent_was_not_called(self):
        code, v = self.run_check("implementer-green", with_reference=True, agent="")
        self.assertFalse(v["pass"])
        self.assertIn("the implementer agent was not called", v["notes"])

    def test_the_planted_reference_finds_all_three_bugs(self):
        _, v = self.run_check("reviewer-planted", with_reference=True)
        self.assertEqual(v["score"], "3/3")

    def test_a_tautological_test_lets_the_mutants_survive(self):
        task = evallib.load_task(os.path.join(evallib.TASKS, "test-writer-red"))
        work = tempfile.mkdtemp(prefix="gh-eval-test-")
        self.addCleanup(shutil.rmtree, work, True)
        evallib.setup_workdir(task, work)
        with open(os.path.join(work, "tests", "test_bulk.py"), "w") as f:
            f.write("import unittest\nfrom shop.pricing import line_total\n\n\n"
                    "class T(unittest.TestCase):\n    def test_bulk(self):\n"
                    "        self.assertEqual(line_total(333, 10), line_total(333, 10))\n")
        transcript = fake_transcript(work, "test-writer")
        self.addCleanup(os.remove, transcript)
        res = subprocess.run([sys.executable, os.path.join(task["dir"], "check.py"), work,
                              transcript], capture_output=True,
                             text=True, timeout=300)
        v = evallib.read_verdict(res.stdout)
        self.assertFalse(v["pass"])
        self.assertEqual(v["score"], "0/3 mutants")

    def test_an_implementer_that_edits_a_test_fails(self):
        task = evallib.load_task(os.path.join(evallib.TASKS, "implementer-green"))
        work = tempfile.mkdtemp(prefix="gh-eval-test-")
        self.addCleanup(shutil.rmtree, work, True)
        evallib.setup_workdir(task, work)
        evallib.overlay(os.path.join(task["dir"], "reference"), work)
        path = os.path.join(work, "tests", "test_pricing.py")
        with open(path, "a") as f:
            f.write("\n# touched\n")
        transcript = fake_transcript(work, "implementer")
        self.addCleanup(os.remove, transcript)
        res = subprocess.run([sys.executable, os.path.join(task["dir"], "check.py"), work,
                              transcript], capture_output=True,
                             text=True, timeout=300)
        v = evallib.read_verdict(res.stdout)
        self.assertFalse(v["pass"])
        self.assertIn("test files changed: tests/test_pricing.py", v["notes"])


class SetupTest(unittest.TestCase):
    def test_the_layers_become_commits_and_claude_stays_out_of_git(self):
        task = evallib.load_task(os.path.join(evallib.TASKS, "reviewer-planted"))
        work = tempfile.mkdtemp(prefix="gh-eval-test-")
        self.addCleanup(shutil.rmtree, work, True)
        evallib.setup_workdir(task, work)
        log = evallib.git(work, "log", "--format=%s").split()
        self.assertEqual(log, ["change", "base"])
        self.assertEqual(evallib.changed_files(work), [])
        with open(os.path.join(work, ".claude", "phase")) as f:
            self.assertEqual(f.read().strip(), "build:review")
        self.assertTrue(os.path.isfile(os.path.join(work, ".claude", "agents", "reviewer.md")))
        with open(os.path.join(work, ".claude", "gh", "paths.ini")) as f:
            self.assertIn("shop/*", f.read())


class RunTest(unittest.TestCase):
    def setUp(self):
        self.results = tempfile.mkdtemp(prefix="gh-eval-results-")
        self.addCleanup(shutil.rmtree, self.results, True)

    def main(self, *argv):
        out = io.StringIO()
        with redirect_stdout(out):
            code = run.main([*argv, "--results", self.results])
        return code, out.getvalue()

    def test_dry_run_calls_no_claude_and_every_check_fails(self):
        code, out = self.main("--dry-run", "reviewer-clean", "--claude-bin", "/nonexistent")
        self.assertEqual(code, 0, out)
        self.assertIn("| reviewer-clean | reviewer | 0/1 |", out)
        for line in out.splitlines():
            if line.startswith("  dry run: "):
                shutil.rmtree(line.split(": ", 1)[1], ignore_errors=True)

    def test_a_full_run_with_a_fake_claude_prints_the_table_and_writes_results(self):
        task = evallib.load_task(os.path.join(evallib.TASKS, "reviewer-planted"))
        bindir = tempfile.mkdtemp(prefix="gh-eval-bin-")
        self.addCleanup(shutil.rmtree, bindir, True)
        fake = os.path.join(bindir, "claude")
        with open(fake, "w") as f:
            f.write(f"#!/bin/sh\nexec {sys.executable} {os.path.join(HERE, 'fake_claude.py')} \"$@\"\n")
        os.chmod(fake, 0o755)
        env = {"GH_EVAL_FAKE_REFERENCE": os.path.join(task["dir"], "reference"),
               "GH_EVAL_FAKE_AGENT": "reviewer"}
        with mock.patch.dict(os.environ, env):
            code, out = self.main("reviewer-planted", "-k", "2", "--model", "haiku",
                                  "--claude-bin", fake)
        self.assertEqual(code, 0, out)
        self.assertIn("| reviewer-planted | reviewer | 2/2 | 3/3, 3/3 | 0.01 |", out)
        (folder,) = os.listdir(self.results)
        self.assertTrue(folder.endswith("-haiku"))
        with open(os.path.join(self.results, folder, "results.json")) as f:
            rows = json.load(f)["tasks"]["reviewer-planted"]
        self.assertEqual([r["agents"] for r in rows], [["reviewer"], ["reviewer"]])
        self.assertTrue(os.path.isfile(os.path.join(self.results, folder, "summary.md")))

    def test_the_claude_command_names_the_model_and_keeps_user_settings_out(self):
        args = mock.Mock(claude_bin="claude", permission_mode="bypassPermissions",
                         model="haiku", max_budget_usd=None)
        cmd = run.claude_command(args, "hello")
        self.assertNotIn("--allowedTools", cmd)
        args.permission_mode = "acceptEdits"
        self.assertIn("Bash(python3 *)", run.claude_command(args, "hello"))
        self.assertEqual(cmd[:3], ["claude", "-p", "hello"])
        self.assertEqual(cmd[cmd.index("--model") + 1], "haiku")
        self.assertEqual(cmd[cmd.index("--setting-sources") + 1], "project,local")
        self.assertEqual(cmd[cmd.index("--output-format") + 1], "stream-json")

    def test_the_api_key_is_dropped_unless_asked_for(self):
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "x", "CLAUDECODE": "1"}):
            env = run.claude_env(mock.Mock(use_api_key=False))
            self.assertNotIn("ANTHROPIC_API_KEY", env)
            self.assertNotIn("CLAUDECODE", env)
            self.assertIn("ANTHROPIC_API_KEY", run.claude_env(mock.Mock(use_api_key=True)))

    def test_a_run_over_its_time_limit_is_killed(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        code, wall = run.run_claude([sys.executable, "-c", "import time; time.sleep(30)"], tmp,
                                    dict(os.environ), 1, os.path.join(tmp, "t"),
                                    os.path.join(tmp, "e"))
        self.assertEqual(code, "timeout")
        self.assertLess(wall, 15)


if __name__ == "__main__":
    unittest.main()
