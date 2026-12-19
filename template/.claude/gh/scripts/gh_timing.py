#!/usr/bin/env python3
"""Which subagents run now: `.claude/timing.json` → `agents`.

    gh_timing.py hook          a SubagentStart / SubagentStop hook (JSON on stdin)
    gh_timing.py idle [--minutes M]
                               each running subagent: how long its transcript has not grown
    gh_timing.py watch [--minutes M] [--every S]
                               the watchdog for the Monitor tool: one `STALLED` line per
                               subagent whose transcript has not grown for M minutes (default 10)
    gh_timing.py stopped <agent_id>
                               the orchestrator stopped a stalled subagent (TaskStop): drop it
                               from the list and free its wave task

The SubagentStart and SubagentStop hooks of `.claude/settings.json` add and drop a subagent
(`agent_id` pairs them; a resumed subagent is a new pair). On SubagentStop the subagent's wave
task is freed (`gh_wave.release`). With the done gate installed (`.claude/hooks/done_gate.py`)
the stop comes from it, once the subagent may really stop. The path guard reads the list: while
another subagent runs it does not compare stack files after a shell command.

Watchdog. On SubagentStart the hook also keeps the path of the subagent's transcript
(`<session transcript without .jsonl>/subagents/agent-<agent_id>.jsonl`, the layout Claude Code
documents; `agent_transcript_path` when the event carries it). A subagent makes progress while
its transcript grows. `idle` and `watch` read the file's modification time and its last entry:
an assistant entry with a `tool_use` means a tool is running (a long build or test run), so it
counts as stalled only after twice the limit; anything else means the subagent waits for the
model, and a request that hangs shows as a transcript that does not grow. A subagent whose
transcript cannot be found is never reported as stalled.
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
            transcript = transcript_of(event)
            if transcript:
                agents[agent_id]["transcript"] = transcript
        else:
            agents.pop(agent_id, None)
        state = {"agents": agents}  # an older install's stage timer is dropped here
        write_state(root, state)


def transcript_of(event):
    """The subagent's transcript path from a SubagentStart event, or ""."""
    direct = event.get("agent_transcript_path")
    if isinstance(direct, str) and direct:
        return direct
    session, agent_id = event.get("transcript_path"), str(event.get("agent_id") or "")
    if not isinstance(session, str) or not session.endswith(".jsonl") or not agent_id:
        return ""
    return os.path.join(session[:-len(".jsonl")], "subagents", f"agent-{agent_id}.jsonl")


TAIL_BYTES = 65536


def last_entry(path):
    """The last JSON entry of a transcript that is a message (`user` or `assistant`) or an API
    request, or None."""
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(0, size - TAIL_BYTES))
            lines = f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return None
    for line in reversed(lines):
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict) and entry.get("type") in ("user", "assistant", "api-request"):
            return entry
    return None


def running_tool(entry):
    """True when the transcript ends in the subagent's own tool call, still running."""
    if not entry or entry.get("type") != "assistant":
        return False
    content = (entry.get("message") or {}).get("content")
    return isinstance(content, list) and any(
        isinstance(c, dict) and c.get("type") == "tool_use" for c in content)


def idle(root, at=None):
    """[(agent_id, name, idle seconds or None, what it does, transcript)] of the running
    subagents. `what` is `tool` (its own tool call runs), `model` (it waits for the model) or
    `unknown` (no transcript found)."""
    at = at if at is not None else now().timestamp()
    agents = read_state(root).get("agents")
    out = []
    for agent_id, info in sorted((agents or {}).items()):
        if not isinstance(info, dict):
            continue
        path = info.get("transcript") or ""
        try:
            seconds = max(0, at - os.path.getmtime(path))
        except (OSError, TypeError, ValueError):
            out.append((agent_id, info.get("name", ""), None, "unknown", path))
            continue
        what = "tool" if running_tool(last_entry(path)) else "model"
        out.append((agent_id, info.get("name", ""), seconds, what, path))
    return out


def stalled(root, minutes, at=None):
    """The running subagents whose transcript has not grown for `minutes` (twice that while
    their own tool call runs)."""
    limit = minutes * 60
    return [row for row in idle(root, at) if row[2] is not None
            and row[2] >= (2 * limit if row[3] == "tool" else limit)]


def stall_line(row):
    agent_id, name, seconds, what, _path = row
    doing = "running a tool" if what == "tool" else "waiting for the model"
    return (f"STALLED {agent_id} {name}: no progress for {int(seconds // 60)} min "
            f"({doing}); stop it (TaskStop {agent_id}), then "
            f"`gh_timing.py stopped {agent_id}`, and start the step again")


def watch(root, minutes, every, rounds=None, sleep=None, say=print):
    """Print one STALLED line per stall: a subagent is named again only after its
    transcript grew and then stalled once more."""
    import time
    sleep = sleep or time.sleep
    told = {}  # agent_id: idle seconds when last seen stalled
    n = 0
    while rounds is None or n < rounds:
        rows = stalled(root, minutes)
        for row in rows:
            before = told.get(row[0])
            if before is None or row[2] < before:  # a new stall, or it grew in between
                say(stall_line(row))
                sys.stdout.flush()
            told[row[0]] = row[2]
        for agent_id in set(told) - {row[0] for row in rows}:
            del told[agent_id]
        n += 1
        if rounds is None or n < rounds:
            sleep(every)


def stop_agent(root, agent_id):
    """The orchestrator stopped a subagent: the same as its SubagentStop."""
    with locked(root):
        name = ((read_state(root).get("agents") or {}).get(agent_id) or {}).get("name")
    on_event(root, {"hook_event_name": "SubagentStop", "agent_id": agent_id,
                    "agent_type": name or "unknown"})


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("hook")
    for name in ("idle", "watch"):
        p = sub.add_parser(name)
        p.add_argument("--minutes", type=float, default=10)
        if name == "watch":
            p.add_argument("--every", type=float, default=60)
    p = sub.add_parser("stopped")
    p.add_argument("agent_id")
    args = parser.parse_args(argv)
    if args.command != "hook":
        root = gh_wave.main_root(os.getcwd()) if gh_wave else os.getcwd()
        if args.command == "stopped":
            stop_agent(root, args.agent_id)
            print(f"dropped {args.agent_id} from the running subagents")
        elif args.command == "idle":
            rows = idle(root)
            for agent_id, name, seconds, what, path in rows:
                age = "no transcript" if seconds is None else f"{int(seconds // 60)} min idle"
                print(f"{agent_id}\t{name}\t{age}\t{what}\t{path}")
            if not rows:
                print("no subagent runs")
        else:
            try:
                watch(root, args.minutes, args.every)
            except KeyboardInterrupt:
                pass
        return 0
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
