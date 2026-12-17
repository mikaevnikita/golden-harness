#!/usr/bin/env python3
"""Done gate: an agent may not finish with code or tests changed after its last test run.

One hook for four events (`.claude/settings.json`), told apart by `hook_event_name`:

- PostToolUse on Edit / Write / MultiEdit / NotebookEdit: a write to a `code` or `tests` path
  (`.claude/gh/paths.ini`; a test glob wins over code) marks the writer dirty. In a chore
  change (`/gh-chore`: a dependency, CI, a linter) a `build` or `config` path or a linter, CI
  or type checker configuration file does too, since that is what a chore changes.
- PostToolUse / PostToolUseFailure on Bash: a test run clears it. A test run is a
  `make` of `gate-fast`, `gate-task`, `gate-verify`, `gate-release`, `test` or `test-fast`, the
  `test` / `test-fast` command of `.claude/gh/PROJECT.md` *Commands* or `.claude/gh/commands.mk`,
  or a common runner (pytest, npm test, go test, cargo test, ...). It clears only when it
  passed (PostToolUse; Claude Code sends a non-zero exit as PostToolUseFailure); in
  `build:red` a failing run clears too, since the new tests are meant to fail there. A run
  whose exit code is hidden does not count: a pipe, `||`, `;`, `&` or a newline anywhere in
  the command (`make test | tail`, `pytest || true`, `pytest; echo done`).
- Stop (the main session) / SubagentStop (a subagent): while dirty, the hook blocks with a
  short reason naming the command to run. At most MAX_BLOCKS blocks in a row (`stop_hook_active`
  marks a stop that follows a block); then it lets the agent stop, appends a warning line to
  `docs/build/<change>/done-gate.md` and shows it to the owner (`systemMessage`). The same
  unchanged edits are not blocked again.

Each writer has its own record (a subagent by `agent_id`, the main session by `session_id`), so
parallel subagents do not clear or block each other. Read-only agents (reviewers, checkers)
are never dirty. Without an active change (`.claude/change`) the hook does nothing.
On SubagentStop, once the subagent may stop, its record is dropped and `gh_timing.py` drops
it from the running subagents and frees its wave task (that hook skips SubagentStop while this file exists, so a
subagent sent back to run its tests keeps its task). State: `.claude/done-gate.json` (temp
file + rename, under `.claude/done-gate.lock`). Edits made by shell commands are not tracked.
The hook never fails a tool call: on any error it lets the agent stop.
Standard library only, Python 3.9.
"""
import configparser
import datetime
import fnmatch
import json
import os
import re
import shlex
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "gh", "scripts"))
try:
    import gh_wave  # the shared file lock
except ImportError:  # pragma: no cover
    gh_wave = None
try:
    import gh_timing  # drops a stopped subagent from the running list, frees its wave task
except ImportError:  # pragma: no cover
    gh_timing = None

STATE_FILE = ".claude/done-gate.json"
LOCK_FILE = ".claude/done-gate.lock"
PHASE_FILE = ".claude/phase"
CHANGE_FILE = ".claude/change"
PATHS_FILE = ".claude/gh/paths.ini"
PROJECT_FILE = ".claude/gh/PROJECT.md"
COMMANDS_FILE = ".claude/gh/commands.mk"
LOG = "docs/build/{change}/done-gate.md"
CHANGE_NAME = re.compile(r"^[a-z0-9][a-z0-9-]*$")
MAX_BLOCKS = 2
MAX_FILES = 20
STALE_DAYS = 7
GATE = "make -f .claude/gh/gh.mk gate-fast"
WRITE_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")
# Path groups whose change needs a test run; tests first (a test glob may sit inside code).
DIRTY_GROUPS = ("tests", "code")
# In a chore change these groups (and the path guard's CONFIG files) need a test run as well.
CHORE_GROUPS = ("build", "config")
# Agents that write reports only: never dirty, never blocked.
READ_ONLY = ("reviewer", "ui-reviewer", "security-auditor", "plan-checker")
READ_ONLY_PREFIX = "check-"
# `make` targets that run tests (gh.mk gates and commands.mk targets).
TEST_TARGETS = {"gate-fast", "gate-task", "gate-verify", "gate-release", "test", "test-fast"}
# Leading words that do not change what runs: VAR=value, env, timeout 600, uv run, ...
WRAPPERS = (r"^(?:\w+=\S*\s+)*(?:(?:env|time|nice|command|timeout\s+\S+|xvfb-run"
            r"|uv\s+run|poetry\s+run|pipenv\s+run|hatch\s+run|pdm\s+run|rye\s+run"
            r"|bundle\s+exec|npx|pnpm\s+exec|pnpm\s+dlx|yarn\s+dlx|bunx)\s+(?:--\s+)?)*")
RUNNERS = re.compile(WRAPPERS + (
    r"(?:"
    r"(?:\S*/)?(?:pytest|py\.test|tox|nox|vitest|jest|mocha|ava|rspec|phpunit|pest|ctest"
    r"|behave|cucumber-js|playwright\s+test)\b"
    r"|python[0-9.]*\s+(?:-\w+\s+)*-m\s+(?:pytest|unittest|tox|nox)\b"
    r"|(?:npm|pnpm|yarn|bun)\s+(?:run\s+)?(?:test|t)\b(?!-)"
    r"|go\s+test\b|cargo\s+(?:test|nextest)\b|dotnet\s+test\b"
    r"|(?:\./)?(?:mvnw|mvn|gradlew|gradle)\b.*\b(?:test|verify|check)\b"
    r"|(?:rake|rails|bin/rails)\s+(?:test|spec)\b|mix\s+test\b|swift\s+test\b"
    r"|(?:flutter|dart|forge|deno|bun|stack|cabal|zig\s+build)\s+test\b"
    r"|(?:hardhat|composer)\s+test\b|xcodebuild\b.*\btest\b"
    r")"))
MAKE = re.compile(WRAPPERS + r"(?:\S*/)?g?make\b")
REDIRECTS = re.compile(r"\d*>&\d*-?|&>>?|>&")


def now():
    return datetime.datetime.now().astimezone().replace(microsecond=0)


def read_text(root, name):
    try:
        with open(os.path.join(root, name), encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeDecodeError):
        return ""


def active_change(root):
    change = read_text(root, CHANGE_FILE).strip()
    return change if CHANGE_NAME.match(change) else ""


def read_paths(root):
    """Globs of the dirty groups from paths.ini; {} without the file."""
    parser = configparser.ConfigParser(interpolation=None)
    try:
        parser.read_string(read_text(root, PATHS_FILE))
    except configparser.Error:
        return {}
    if not parser.has_section("paths"):
        return {}
    return {g: (parser["paths"].get(g) or "").split() for g in DIRTY_GROUPS + CHORE_GROUPS}


def dirty_group(rel, paths):
    for group in DIRTY_GROUPS:
        if any(fnmatch.fnmatch(rel, p) for p in paths.get(group, [])):
            return group
    return None


def chore_dirty(root, rel, paths):
    """In a chore change: True for a build or config path or a CONFIG file of the path guard."""
    try:
        import gh_quality  # .claude/gh/scripts: the change's lane
        if not gh_quality.chore_change(root, active_change(root)):
            return False
        import guard_paths  # next to this hook: the linter, CI and type checker files
        globs = [p for g in CHORE_GROUPS for p in paths.get(g, [])] + list(guard_paths.CONFIG)
    except Exception:  # the hook never fails a tool call
        return False
    return any(fnmatch.fnmatch(rel, p) for p in globs)


def agent_name(event):
    """The subagent's type without a plugin prefix; "" for the main session."""
    if not event.get("agent_id"):
        return ""
    return str(event.get("agent_type") or "").rsplit(":", 1)[-1]


def read_only(event):
    name = agent_name(event)
    return name in READ_ONLY or name.startswith(READ_ONLY_PREFIX)


def key_of(event):
    if event.get("agent_id"):
        return "agent:" + str(event["agent_id"])
    return "session:" + str(event.get("session_id") or "main")


# ------------------------------------------------------------------- test runs

def project_commands(root):
    """The project's own test commands: the `test` / `test-fast` rows of PROJECT.md *Commands*
    and the commands.mk recipes of those targets, up to the first variable (placeholders and
    the template's `$(gh-todo)` left out)."""
    out = []
    for line in read_text(root, PROJECT_FILE).splitlines():
        m = re.match(r"^\|\s*`(test|test-fast)`\s*\|\s*(.+?)\s*\|\s*$", line)
        if m:
            out.append(m.group(2).strip("` "))
    target = None
    for line in read_text(root, COMMANDS_FILE).splitlines():
        m = re.match(r"^([A-Za-z0-9_-]+)\s*:", line)
        if m:
            target = m.group(1)
        elif line.startswith("\t") and target in ("test", "test-fast"):
            out.append(line.strip().lstrip("@-").strip())
        elif line.strip() and not line.startswith("\t"):
            target = None
    out = [" ".join(c.split("$", 1)[0].split()) for c in out if not c.startswith("<")]
    return [c for c in out if len(c.split()) >= 2]


def is_test_run(command, extra=()):
    """True when `command` runs tests and its exit code is the tests' exit code."""
    text = re.sub(r"'[^']*'|\"(?:\\.|[^\"\\])*\"", "Q", command or "")
    text = REDIRECTS.sub(" ", text)
    if re.search(r";|\||\n|(?<!&)&(?!&)", text):
        return False  # a pipe, ||, ; or & hides the tests' exit code
    for part in (command or "").split("&&"):
        part = " ".join(part.split())
        if RUNNERS.search(part) or any((part + " ").startswith(c + " ") for c in extra):
            return True
        if MAKE.search(part):
            try:
                words = shlex.split(part)
            except ValueError:
                words = part.split()
            if TEST_TARGETS & set(words):
                return True
    return False


def run_outcome(event):
    """'ok', 'failed' (the command ran and exited non-zero) or None (it did not finish)."""
    if event.get("hook_event_name") == "PostToolUseFailure":
        if event.get("is_interrupt"):
            return None
        first = str(event.get("error") or "").split("\n", 1)[0]
        return "failed" if re.match(r"^Exit code [1-9]\d*", first) else None
    response = event.get("tool_response")
    if isinstance(response, dict) and response.get("interrupted"):
        return None
    if isinstance(response, str):
        m = re.match(r"^Exit code (\d+)", response)
        if m and m.group(1) != "0":
            return "failed"
    return "ok"


# ----------------------------------------------------------------------- state

class _NoLock:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def locked(root):
    if gh_wave is None:  # pragma: no cover
        return _NoLock()
    return gh_wave._Lock(root, LOCK_FILE)


def read_state(root):
    try:
        state = json.loads(read_text(root, STATE_FILE) or "{}")
    except ValueError:
        return {}
    return state if isinstance(state, dict) else {}


def write_state(root, state):
    path = os.path.join(root, STATE_FILE)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".done-gate-", suffix=".tmp", dir=os.path.dirname(path))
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


def drop_stale(state, when):
    limit = (when - datetime.timedelta(days=STALE_DAYS)).isoformat()
    for key in [k for k, v in state.items()
                if not isinstance(v, dict) or str(v.get("seen") or "") < limit]:
        del state[key]


# ---------------------------------------------------------------------- events

def on_post(root, event, when=None):
    """PostToolUse / PostToolUseFailure: mark a write dirty, clear it on a test run."""
    when = when or now()
    tool = event.get("tool_name")
    tool_input = event.get("tool_input") or {}
    if not active_change(root) or read_only(event):
        return
    if tool in WRITE_TOOLS:
        if event.get("hook_event_name") != "PostToolUse":
            return
        target = tool_input.get("file_path") or tool_input.get("notebook_path")
        if not target:
            return
        path = os.path.realpath(os.path.join(root, target))
        if os.path.commonpath([root, path]) != root:
            return
        rel = os.path.relpath(path, root).replace(os.sep, "/")
        if gh_wave:
            rel = gh_wave.locate(root, rel)[1]  # in a wave's worktree: the path inside it
        paths = read_paths(root)
        if not dirty_group(rel, paths) and not chore_dirty(root, rel, paths):
            return
        with locked(root):
            state = read_state(root)
            drop_stale(state, when)
            entry = state.setdefault(key_of(event), {})
            if not entry.get("dirty"):
                entry["dirty"], entry["files"] = when.isoformat(), []
            if rel not in entry["files"] and len(entry["files"]) < MAX_FILES:
                entry["files"].append(rel)
            entry["edits"] = int(entry.get("edits") or 0) + 1
            entry["seen"] = when.isoformat()
            write_state(root, state)
        return
    if tool != "Bash" or not is_test_run(tool_input.get("command"), project_commands(root)):
        return
    outcome = run_outcome(event)
    red = read_text(root, PHASE_FILE).strip() == "build:red"
    if outcome != "ok" and not (outcome == "failed" and red):
        return
    with locked(root):
        state = read_state(root)
        entry = state.get(key_of(event))
        if entry and entry.get("dirty"):
            entry.update(dirty=None, files=[], blocks=0, seen=when.isoformat())
            write_state(root, state)


def reason_text(root, files):
    shown = ", ".join(files[:5]) + (f" and {len(files) - 5} more" if len(files) > 5 else "")
    red = read_text(root, PHASE_FILE).strip() == "build:red"
    return (f"Done gate: you changed {shown} after your last test run. Run the tests once more "
            f"before you finish: `{GATE} > <log> 2>&1` (or the project's test command), read the "
            "result, then finish. A run counts only when its exit code is kept: no `| tail`, "
            "`|| true` or `; ...` in the command."
            + (" In build:red a failing run counts too." if red else ""))


def warn(root, event, entry, when):
    """The agent stops after MAX_BLOCKS reminders: a line for the owner."""
    change = active_change(root)
    who = agent_name(event) or "main session"
    stage = read_text(root, PHASE_FILE).strip() or "?"
    files = ", ".join(entry.get("files") or [])
    line = (f"- {when.isoformat()} · {stage} · {who}: stopped after {MAX_BLOCKS} reminders "
            f"with no test run after changing {files}\n")
    rel = LOG.format(change=change)
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    new = not os.path.isfile(path)
    with open(path, "a", encoding="utf-8") as f:
        if new:
            f.write(f"# Done gate — {change}\n\nAgents that stopped with untested edits.\n\n")
        f.write(line)
    return (f"Done gate: {who} stopped with code or tests changed after its last test run "
            f"({files}); see {rel}.")


def on_stop(root, event, when=None):
    """Stop / SubagentStop: the hook's JSON answer, or None to let the agent stop."""
    when = when or now()
    if not active_change(root) or read_only(event):
        return None
    key = key_of(event)
    subagent = bool(event.get("agent_id"))
    with locked(root):
        state = read_state(root)
        entry = state.get(key)
        if not entry or not entry.get("dirty") or entry.get("released") == entry.get("edits"):
            if subagent and key in state:
                del state[key]
                write_state(root, state)
            return None
        if not event.get("stop_hook_active"):
            entry["blocks"] = 0
        entry["seen"] = when.isoformat()
        if int(entry.get("blocks") or 0) < MAX_BLOCKS:
            entry["blocks"] = int(entry.get("blocks") or 0) + 1
            write_state(root, state)
            return {"decision": "block", "reason": reason_text(root, entry.get("files") or [])}
        message = warn(root, event, entry, when)
        if subagent:
            del state[key]
        else:
            entry.update(blocks=0, released=entry.get("edits"))
        write_state(root, state)
        return {"systemMessage": message}


def main():
    try:
        event = json.load(sys.stdin)
        root = os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or "."
        # A subagent in a wave's worktree keeps its record in the main checkout.
        root = gh_wave.main_root(root) if gh_wave else os.path.realpath(root)
    except Exception:
        return 0
    kind = event.get("hook_event_name")
    if not os.path.isdir(os.path.join(root, ".claude")):
        return 0
    if kind in ("PostToolUse", "PostToolUseFailure"):
        try:
            on_post(root, event)
        except Exception:
            pass
        return 0
    if kind not in ("Stop", "SubagentStop"):
        return 0
    try:
        answer = on_stop(root, event)
    except Exception:
        answer = None
    if kind == "SubagentStop" and (answer or {}).get("decision") != "block" and gh_timing:
        try:
            gh_timing.on_event(root, event)
        except Exception:
            pass
    if answer:
        print(json.dumps(answer))
    return 0


if __name__ == "__main__":
    sys.exit(main())
