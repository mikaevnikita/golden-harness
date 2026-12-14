#!/usr/bin/env python3
"""The wave being built (`build.mode = waves`): which files each task of it may write.

`.claude/wave` (JSON, written only by `trace_check.py waves --write <n>`, removed by
`trace_check.py waves --clear`) holds the active change, the wave number and, per task of the
wave, the files and globs of its `Files:` line in tasks.md:

    {"change": "add-refunds", "wave": 1, "waves": 3,
     "tasks": {"1.1": ["src/refunds/*", "tests/unit/test_refunds.py"], "1.2": [...]}}

While it exists, in build:red and build:green, the path guard (`.claude/hooks/guard_paths.py`)
lets a subagent write a code, build or test file only when it belongs to a task of the wave,
and binds the subagent to that task on its first write: from then on it writes the files of
that task only, and no other subagent of the same kind (test-writer, implementer) takes the
task. Parallel subagents are told apart by the hook input's `agent_id`; the binding is kept in
`.claude/wave-agents.json` and dropped when the subagent stops (the SubagentStop hook,
`gh_timing.py hook`) or a new wave is written. (A Claude Code that reports no `agent_id`
cannot tell a subagent from the main session: the guard refuses its build writes anyway.)

Shared files (`.claude/shared-files.txt`: the router, the dependency wiring, created by the
scaffold) are written by no one in a wave of two or more tasks; a task that needs one is built
alone in its wave (`trace_check.py waves` puts it there).

Standard library only, Python 3.9.
"""
import fnmatch
import json
import os

try:
    import fcntl
except ImportError:  # pragma: no cover  (Windows: no lock, the hook still works)
    fcntl = None

WAVE_FILE = ".claude/wave"
AGENTS_FILE = ".claude/wave-agents.json"
SHARED_FILE = ".claude/shared-files.txt"
WAVE_STAGES = ("build:red", "build:green")
GUARDED_GROUPS = ("code", "build", "tests")


def covers(pattern, rel):
    """`rel` is the file, matches the glob, or sits in the folder (`src/x/`) `pattern` names."""
    pattern = pattern.strip()
    if not pattern:
        return False
    if pattern.endswith("/"):
        return rel.startswith(pattern)
    return rel == pattern or fnmatch.fnmatch(rel, pattern) or rel.startswith(pattern + "/")


def overlap(a, b):
    """Two file patterns of tasks may name the same file."""
    return covers(a, b) or covers(b, a) or fnmatch.fnmatch(a, b) or fnmatch.fnmatch(b, a)


def read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def read_wave(root):
    """The wave file as a dict with `tasks` {task: [patterns]}, or None."""
    data = read_json(os.path.join(root, WAVE_FILE))
    if not data or not isinstance(data.get("tasks"), dict):
        return None
    return data


def read_shared(root):
    try:
        with open(os.path.join(root, SHARED_FILE), encoding="utf-8") as f:
            lines = (line.split("#", 1)[0].strip() for line in f)
            return [line for line in lines if line]
    except FileNotFoundError:
        return []


def write_wave(root, change, number, total, tasks):
    os.makedirs(os.path.join(root, ".claude"), exist_ok=True)
    with open(os.path.join(root, WAVE_FILE), "w", encoding="utf-8") as f:
        json.dump({"change": change, "wave": number, "waves": total, "tasks": tasks}, f,
                  indent=1)
        f.write("\n")
    clear_agents(root)


def clear(root):
    for name in (WAVE_FILE, AGENTS_FILE, LOCK_FILE):
        try:
            os.remove(os.path.join(root, name))
        except FileNotFoundError:
            pass


def clear_agents(root):
    try:
        os.remove(os.path.join(root, AGENTS_FILE))
    except FileNotFoundError:
        pass


LOCK_FILE = ".claude/wave-agents.lock"


class _Lock:
    """An exclusive lock around a read-modify-write of a state file (by default the bindings
    file): parallel subagents and their hooks write at the same time. Not reentrant."""

    def __init__(self, root, name=LOCK_FILE):
        self.path = os.path.join(root, name)
        self.f = None

    def __enter__(self):
        if fcntl is not None:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            self.f = open(self.path, "a")
            fcntl.flock(self.f, fcntl.LOCK_EX)
        return self

    def __exit__(self, *exc):
        if self.f is not None:
            fcntl.flock(self.f, fcntl.LOCK_UN)
            self.f.close()


def save_agents(root, agents):
    with open(os.path.join(root, AGENTS_FILE), "w", encoding="utf-8") as f:
        json.dump(agents, f, indent=1)
        f.write("\n")


def release(root, agent_id):
    """Drop the subagent's binding (it stopped); never fails."""
    if not agent_id or not os.path.isfile(os.path.join(root, AGENTS_FILE)):
        return
    try:
        with _Lock(root):
            agents = read_json(os.path.join(root, AGENTS_FILE)) or {}
            if agents.pop(str(agent_id), None) is not None:
                save_agents(root, agents)
    except OSError:
        pass


def check_write(root, rel, change, phase, group, agent_type, agent_id):
    """None if the subagent may write `rel` in the current wave, else the reason.

    Applies only in build:red / build:green, to code, build and test files, while `.claude/wave`
    names the active change; the main session (`agent_type` empty) is left to the stage rules.
    """
    if phase not in WAVE_STAGES or group not in GUARDED_GROUPS or not agent_type:
        return None
    wave = read_wave(root)
    if not wave or wave.get("change") != change:
        return None
    tasks = {t: [str(p) for p in (files or [])] for t, files in wave["tasks"].items()}
    label = f"wave {wave.get('wave', '?')}"
    if len(tasks) > 1 and any(covers(p, rel) for p in read_shared(root)):
        return (f"{rel} is a shared file ({SHARED_FILE}); no agent writes it while {label} "
                f"builds {len(tasks)} tasks in parallel. A task that needs it is built alone "
                "in its wave (tasks.md `Files:`, then `trace_check.py waves`).")
    owners = [t for t, files in tasks.items() if any(covers(p, rel) for p in files)]
    if not owners:
        return (f"{rel} is not a file of any task of {label} ({', '.join(tasks)}): each task "
                "writes only the files of its `Files:` line in tasks.md. A file the task "
                "needs beyond them is a plan change: tell the orchestrator.")
    name = agent_type.rsplit(":", 1)[-1]
    with _Lock(root):
        agents = read_json(os.path.join(root, AGENTS_FILE)) or {}
        mine = agents.get(str(agent_id))
        if mine:
            task = mine.get("task")
            if task in owners:
                return None
            return (f"{rel} belongs to task {', '.join(owners)} of {label}; this {name} "
                    f"builds task {task} (its first write) and writes only its files: "
                    f"{', '.join(tasks.get(task, [])) or 'none'}.")
        taken = {a.get("task") for i, a in agents.items()
                 if i != str(agent_id) and a.get("agent") == name}
        free = [t for t in owners if t not in taken]
        if not free:
            return (f"{rel} belongs to task {', '.join(owners)} of {label}, which another "
                    f"{name} is building; each task has one {name}.")
        agents[str(agent_id)] = {"task": free[0], "agent": name}
        save_agents(root, agents)
    return None
