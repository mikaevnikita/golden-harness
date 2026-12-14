"""A stand-in for `claude -p` in the tests: copies GH_EVAL_FAKE_REFERENCE into the current
directory and prints a stream-json transcript that calls GH_EVAL_FAKE_AGENT."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import evallib  # noqa: E402

assert "-p" in sys.argv and "--output-format" in sys.argv, sys.argv
if os.environ.get("GH_EVAL_FAKE_REFERENCE"):
    evallib.overlay(os.environ["GH_EVAL_FAKE_REFERENCE"], os.getcwd())
agent = os.environ.get("GH_EVAL_FAKE_AGENT", "")
print(json.dumps({"type": "system", "subtype": "init", "model": "fake"}))
print(json.dumps({"type": "assistant", "parent_tool_use_id": None, "message": {"content": [
    {"type": "tool_use", "id": "t1", "name": "Agent", "input": {"subagent_type": agent}}]}}))
print(json.dumps({"type": "result", "is_error": False, "duration_ms": 1500, "num_turns": 2,
                  "result": "done", "total_cost_usd": 0.01}))
