#!/usr/bin/env python3
"""Which subagents run now: `.claude/timing.json` → `agents`.

    gh_timing.py hook          a SubagentStart / SubagentStop hook (JSON on stdin)

The SubagentStart and SubagentStop hooks of `.claude/settings.json` add and drop a subagent
(`agent_id` pairs them; a resumed subagent is a new pair). On SubagentStop the subagent's wave
task is freed (`gh_wave.release`). With the done gate installed (`.claude/hooks/done_gate.py`)
the stop comes from it, once the subagent may really stop. The path guard reads the list: while
another subagent runs it does not compare stack files after a shell command.
The name is kept from when this file also timed the stages, so older installs keep working.
The hook never blocks and never fails the tool call. Standard library only, Python 3.9.
"""
import argparse
import datetime
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import gh_wave  # the wave's agent bindings, dropped when a subagent stops
except ImportError:  # pragma: no cover
    gh_wave = None

STATE_FILE = ".claude/timing.json"
LOCK_FILE = ".claude/timing.lock"  # parallel SubagentStart/Stop hooks: one at a time
# The done gate may send a stopping subagent back to run its tests; it calls on_event itself
# once the subagent really stops, so the SubagentStop hook here leaves the stop to it.
DONE_GATE = ".claude/hooks/done_gate.py"


def now():
    return datetime.datetime.now().astimezone().replace(microsecond=0)


def read_state(root):
    try:
        with open(os.path.join(root, STATE_FILE), encoding="utf-8") as f:
            state = json.load(f)
    except (OSError, ValueError):
        return {}
    return state if isinstance(state, dict) else {}


def write_state(root, state):
    """Replace the state file in one step (temp file + rename): a reader never sees half."""
    path = os.path.join(root, STATE_FILE)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".timing-", suffix=".tmp", dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=1)
            f.write("\n")
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


class _NoLock:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def locked(root):
    """The lock every read-modify-write of timing.json holds."""
    if gh_wave is None:  # pragma: no cover
        return _NoLock()
    return gh_wave._Lock(root, LOCK_FILE)


def on_event(root, event, when=None):
    """SubagentStart / SubagentStop: add the subagent to the running list or drop it."""
    kind = event.get("hook_event_name")
    agent_id, name = str(event.get("agent_id") or ""), event.get("agent_type") or ""
    if kind == "SubagentStop" and gh_wave is not None:
        gh_wave.release(root, agent_id)  # its task of the wave is free again
    if not agent_id or not name or kind not in ("SubagentStart", "SubagentStop"):
        return  # internal agents of Claude Code report no agent_type
    with locked(root):
        state = read_state(root)
        agents = state.get("agents") if isinstance(state.get("agents"), dict) else {}
        if kind == "SubagentStart":
            agents[agent_id] = {"name": name, "start": (when or now()).isoformat()}
        else:
            agents.pop(agent_id, None)
        state = {"agents": agents}  # an older install's stage timer is dropped here
        write_state(root, state)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("hook")
    parser.parse_args(argv)
    try:
        event = json.load(sys.stdin)
        root = os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or os.getcwd()
        # A subagent in a wave's worktree is listed in the main checkout.
        root = gh_wave.main_root(root) if gh_wave else os.path.realpath(root)
        if os.path.isdir(os.path.join(root, ".claude")) and not (
                event.get("hook_event_name") == "SubagentStop"
                and os.path.isfile(os.path.join(root, DONE_GATE))):
            on_event(root, event)
    except Exception:  # the list must never stop a subagent
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
