#!/usr/bin/env python3
"""How long each stage and each subagent took: `docs/build/<change>/timing.md`.

    gh_timing.py hook          a SubagentStart / SubagentStop hook (JSON on stdin)
    gh_timing.py stage         record a stage change, if `.claude/phase` moved
    gh_timing.py summary [--change <name>]   totals per stage and the top agents

Stage changes are seen after every shell command: the path guard's `post` hook
(`.claude/hooks/guard_paths.py`) calls `observe_stage`, so a stage written by `gh_phase.py` and
one written by `printf ... > .claude/phase` are both recorded. Subagents are timed by the
SubagentStart and SubagentStop hooks of `.claude/settings.json` (`agent_id` pairs them; a
resumed subagent is a new pair); with the done gate installed (`.claude/hooks/done_gate.py`)
the stop comes from it, once the subagent may really stop. What is open (the current stage, running subagents) is kept
in `.claude/timing.json`; each finished one becomes a row of the change's `timing.md`:

    | what | name | start | end | duration |
    | stage | design:plan | 2026-12-14T10:02:11+01:00 | 2026-12-14T10:40:03+01:00 | 37m 52s |
    | agent | planner | ... | ... | 9m 05s |

Times are wall clock: a stage left open overnight counts the night. Without an active change
nothing is written (the stage is still tracked, so the first stage of a change is timed from
when the change appears). The hook never blocks and never fails the tool call.
Standard library only, Python 3.9.
"""
import argparse
import datetime
import json
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import gh_wave  # the wave's agent bindings, dropped when a subagent stops
except ImportError:  # pragma: no cover
    gh_wave = None

PHASE_FILE = ".claude/phase"
CHANGE_FILE = ".claude/change"
STATE_FILE = ".claude/timing.json"
LOCK_FILE = ".claude/timing.lock"  # parallel SubagentStart/Stop hooks: one at a time
REPORT = "docs/build/{change}/timing.md"
HEADER = "| what | name | start | end | duration |\n|---|---|---|---|---|\n"
CHANGE_NAME = re.compile(r"^[a-z0-9][a-z0-9-]*$")
ROW = re.compile(r"^\|\s*(stage|agent)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|")
TOP_AGENTS = 5
# The done gate may send a stopping subagent back to run its tests; it calls on_event itself
# once the subagent really stops, so the SubagentStop hook here leaves the stop to it.
DONE_GATE = ".claude/hooks/done_gate.py"


def now():
    return datetime.datetime.now().astimezone().replace(microsecond=0)


def parse_time(text):
    try:
        return datetime.datetime.fromisoformat(text)
    except (TypeError, ValueError):
        return None


def read_word(root, name):
    try:
        with open(os.path.join(root, name), encoding="utf-8") as f:
            return f.read().strip()
    except (FileNotFoundError, IsADirectoryError):
        return ""


def active_change(root):
    change = read_word(root, CHANGE_FILE)
    return change if CHANGE_NAME.match(change) else ""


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
    """The lock every read-modify-write of timing.json and append to timing.md holds."""
    if gh_wave is None:  # pragma: no cover
        return _NoLock()
    return gh_wave._Lock(root, LOCK_FILE)


def duration_text(seconds):
    seconds = max(0, int(seconds))
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    if h:
        return f"{h}h {m:02d}m"
    if m:
        return f"{m}m {s:02d}s"
    return f"{s}s"


def add_row(root, change, what, name, start, end):
    """Append one finished stage or agent to the change's timing.md."""
    if not change:
        return None
    started, ended = parse_time(start), parse_time(end)
    if started is None or ended is None:
        return None
    rel = REPORT.format(change=change)
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    new = not os.path.isfile(path)
    with open(path, "a", encoding="utf-8") as f:
        if new:
            f.write(f"# Timing — {change}\n\n{HEADER}")
        f.write(f"| {what} | {name} | {start} | {end} | "
                f"{duration_text((ended - started).total_seconds())} |\n")
    return rel


def observe_stage(root, when=None):
    """Close the recorded stage and open the current one when `.claude/phase` moved."""
    with locked(root):
        return _observe_stage(root, when)


def _observe_stage(root, when=None):
    phase = read_word(root, PHASE_FILE)
    if not phase:
        return False
    state = read_state(root)
    stage = state.get("stage") or {}
    change = active_change(root)
    if stage.get("name") == phase:
        if change and not stage.get("change"):  # the change appeared during the stage
            stage["change"] = change
            state["stage"] = stage
            write_state(root, state)
        return False
    stamp = (when or now()).isoformat()
    if stage.get("name"):
        add_row(root, stage.get("change") or change, "stage", stage["name"],
                stage.get("start"), stamp)
    state["stage"] = {"name": phase, "start": stamp, "change": change}
    write_state(root, state)
    return True


def on_event(root, event, when=None):
    """SubagentStart / SubagentStop: open or close the subagent's timer."""
    kind = event.get("hook_event_name")
    agent_id, name = str(event.get("agent_id") or ""), event.get("agent_type") or ""
    if kind == "SubagentStop" and gh_wave is not None:
        gh_wave.release(root, agent_id)  # its task of the wave is free again
    if not agent_id or not name or kind not in ("SubagentStart", "SubagentStop"):
        return None  # internal agents of Claude Code report no agent_type
    with locked(root):
        return _on_agent(root, kind, agent_id, name, when)


def _on_agent(root, kind, agent_id, name, when):
    stamp = (when or now()).isoformat()
    _observe_stage(root, when)
    state = read_state(root)
    agents = state.get("agents") if isinstance(state.get("agents"), dict) else {}
    if kind == "SubagentStart":
        agents[agent_id] = {"name": name, "start": stamp, "change": active_change(root)}
        state["agents"] = agents
        write_state(root, state)
        return None
    opened = agents.pop(agent_id, None)
    state["agents"] = agents
    write_state(root, state)
    if not opened:
        return None
    return add_row(root, opened.get("change") or active_change(root), "agent",
                   opened.get("name") or name, opened.get("start"), stamp)


def totals(root, change, when=None):
    """(per stage [(name, seconds)], per agent [(name, runs, seconds)]), the open stage included."""
    stages, agents, order = {}, {}, []
    try:
        with open(os.path.join(root, REPORT.format(change=change)), encoding="utf-8") as f:
            lines = f.read().splitlines()
    except FileNotFoundError:
        lines = []
    for line in lines:
        m = ROW.match(line)
        if not m:
            continue
        what, name, start, end = m.groups()
        started, ended = parse_time(start), parse_time(end)
        if started is None or ended is None:
            continue
        seconds = (ended - started).total_seconds()
        if what == "stage":
            if name not in stages:
                order.append(name)
            stages[name] = stages.get(name, 0) + seconds
        else:
            runs, total = agents.get(name, (0, 0))
            agents[name] = (runs + 1, total + seconds)
    stage = read_state(root).get("stage") or {}
    started = parse_time(stage.get("start"))
    if stage.get("name") and started and (stage.get("change") or active_change(root)) == change:
        if stage["name"] not in stages:
            order.append(stage["name"])
        stages[stage["name"]] = (stages.get(stage["name"], 0)
                                 + ((when or now()) - started).total_seconds())
    by_agent = sorted(((n, r, s) for n, (r, s) in agents.items()), key=lambda x: -x[2])
    return [(n, stages[n]) for n in order], by_agent


def summary_text(root, change, when=None):
    stages, agents = totals(root, change, when)
    if not stages and not agents:
        return f"timing: nothing recorded for {change} yet."
    out = [f"timing ({REPORT.format(change=change)}): "
           f"total {duration_text(sum(s for _, s in stages))}"]
    if stages:
        out.append("  stages: " + ", ".join(f"{n} {duration_text(s)}" for n, s in stages))
    if agents:
        out.append("  top agents: " + ", ".join(
            f"{n} {duration_text(s)} ({r}x)" for n, r, s in agents[:TOP_AGENTS]))
    return "\n".join(out)


def project_root():
    return os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("hook")
    sub.add_parser("stage")
    p_sum = sub.add_parser("summary")
    p_sum.add_argument("--change")
    args = parser.parse_args(argv)
    root = project_root()
    if args.command == "hook":
        try:
            event = json.load(sys.stdin)
            root = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd")
                                    or root)
            if os.path.isdir(os.path.join(root, ".claude")) and not (
                    event.get("hook_event_name") == "SubagentStop"
                    and os.path.isfile(os.path.join(root, DONE_GATE))):
                on_event(root, event)
        except Exception:  # timing must never stop a subagent
            pass
        return 0
    if args.command == "stage":
        observe_stage(root)
        return 0
    change = args.change or active_change(root)
    if not change:
        print("timing: no active change.")
        return 0
    print(summary_text(root, change))
    return 0


if __name__ == "__main__":
    sys.exit(main())
