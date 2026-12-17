#!/usr/bin/env python3
"""The owner's unlock of the path guard: open named paths for a while, visibly.

    gh_guard.py unlock --paths <glob>... --reason "<the owner's words>"
    gh_guard.py lock
    gh_guard.py status

The path guard (`.claude/hooks/guard_paths.py`) refuses what a stage or an agent may not
write, and blocks every write when it fails itself (fail closed). When the owner asks in their
own words to let a refused write through, or to go on while the guard is broken, the main
session runs `unlock`:
- it records who, when, why, which paths and in which stage in `.claude/guard-unlock.json`
  (never edited by tools; the guard reverts a shell write to it that this script did not make,
  `.claude/guard-log`);
- while the stage is the one recorded, the guard lets every write to the listed paths through
  (globs relative to the project, `*` also matches `/`; `--paths '*'` lets work go on while
  the guard itself is broken);
- the static second lock, `permissions.deny` in the Claude Code settings (`Edit(/.claude/
  hooks/**)`, ...), wins over any hook, so `unlock` takes out the deny rules the paths touch
  and `lock` puts them back. Claude Code reloads settings files while it runs: no restart.
- it closes itself when the stage changes (`gh_phase.py`, the guard's check after a shell
  command, the session start) or with `lock`.
The session start prints an open unlock, and the acceptance card names it (`status --short`).
A subagent may not run `unlock` or `lock` (the guard refuses the command); the orchestrator
runs `unlock` only when the owner asked for it in their own words (.claude/gh/workflow/state.md).
Standard library only.
"""
import argparse
import datetime
import fnmatch
import getpass
import json
import os
import subprocess
import sys

UNLOCK_FILE = ".claude/guard-unlock.json"
LOG_FILE = ".claude/guard-log"
PHASE_FILE = ".claude/phase"
SETTINGS_FILES = (".claude/settings.json", ".claude/settings.local.json")
# The static second lock: written into the settings by the installer (template settings.json),
# lifted for an unlock's paths and restored by `lock`. `Edit(...)` covers every built-in tool
# that edits files (Write, MultiEdit, NotebookEdit); `/` anchors at the project root.
DENY_PATHS = (".claude/hooks/**", ".claude/gh/vendor/**", ".claude/gh/scripts/**",
              ".claude/settings.json", ".claude/settings.local.json")
DENY_RULES = tuple(f"Edit(/{p})" for p in DENY_PATHS)
SCRIPT = "python3 -I .claude/gh/scripts/gh_guard.py"


def project_root():
    return os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


def read_text(root, rel):
    try:
        with open(os.path.join(root, rel), encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return None


def write_text(root, rel, text):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def stage(root):
    return (read_text(root, PHASE_FILE) or "").strip()


def read_unlock(root):
    """The recorded unlock, or None (also for a file that does not parse)."""
    try:
        data = json.loads(read_text(root, UNLOCK_FILE) or "null")
    except ValueError:
        return None
    return data if isinstance(data, dict) and isinstance(data.get("paths"), list) else None


def active(root):
    """The unlock in force: recorded, and the stage is still the one it was given in."""
    data = read_unlock(root)
    return data if data and data.get("stage") == stage(root) else None


def covers(unlock, rel):
    """True when an unlock lets `rel` (relative to the project) through."""
    rel = rel.replace(os.sep, "/")
    return bool(unlock) and rel not in (UNLOCK_FILE, LOG_FILE) and any(
        fnmatch.fnmatch(rel, str(p)) for p in unlock.get("paths") or [])


def touches(globs, deny_path):
    """True when one of `globs` opens a path the deny rule for `deny_path` covers."""
    base = deny_path[:-3] if deny_path.endswith("/**") else deny_path
    return any(fnmatch.fnmatch(base, g) or fnmatch.fnmatch(base + "/x", g)
               or g.startswith(base + "/") for g in globs)


def owner_name(root):
    try:
        name = subprocess.run(["git", "config", "user.name"], cwd=root, capture_output=True,
                              text=True).stdout.strip()
    except OSError:
        name = ""
    if name:
        return name
    try:
        return getpass.getuser()
    except Exception:
        return "unknown"


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def log(root, entry):
    path = os.path.join(root, LOG_FILE)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(dict(entry, time=now())) + "\n")


def load_settings(root, rel):
    """(data, problem) of a settings file; (None, None) when it does not exist."""
    text = read_text(root, rel)
    if text is None:
        return None, None
    try:
        data = json.loads(text or "{}")
    except ValueError as e:
        return None, f"{rel} is not valid JSON ({e}); its deny rules are unchanged"
    if not isinstance(data, dict):
        return None, f"{rel} is not a JSON object; its deny rules are unchanged"
    return data, None


def save_settings(root, rel, data):
    write_text(root, rel, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def lift(root, globs):
    """Take out the deny rules the globs touch; ({file: [rules]}, problems)."""
    lifted, problems = {}, []
    rules = [r for r, p in zip(DENY_RULES, DENY_PATHS) if touches(globs, p)]
    if not rules:
        return lifted, problems
    for rel in SETTINGS_FILES:
        data, problem = load_settings(root, rel)
        if problem:
            problems.append(problem)
        if not data:
            continue
        deny = (data.get("permissions") or {}).get("deny")
        if not isinstance(deny, list):
            continue
        gone = [r for r in deny if r in rules]
        if gone:
            data["permissions"]["deny"] = [r for r in deny if r not in rules]
            save_settings(root, rel, data)
            lifted[rel] = gone
    return lifted, problems


def restore(root, lifted):
    """Put the lifted deny rules back; the problems."""
    problems = []
    for rel, rules in (lifted or {}).items():
        data, problem = load_settings(root, rel)
        if problem or data is None:
            problems.append(problem or f"{rel} is gone; its deny rules {', '.join(rules)} "
                            "were not restored")
            continue
        deny = data.setdefault("permissions", {}).setdefault("deny", [])
        missing = [r for r in rules if r not in deny]
        if missing:
            deny.extend(missing)
            save_settings(root, rel, data)
    return problems


def close(root, why):
    """Remove the unlock and restore the deny rules; (closed, problems)."""
    data = read_unlock(root)
    if data is None and read_text(root, UNLOCK_FILE) is None:
        return False, []
    problems = restore(root, (data or {}).get("lifted"))
    try:
        os.remove(os.path.join(root, UNLOCK_FILE))
    except FileNotFoundError:
        pass
    log(root, {"action": "lock", "why": why, "paths": (data or {}).get("paths") or []})
    return True, problems


def close_if_stage_changed(root):
    """Close an unlock given in another stage; a line to show, or None."""
    data = read_unlock(root)
    if data is None or data.get("stage") == stage(root):
        return None
    closed, problems = close(root, f"stage changed: {data.get('stage')} -> {stage(root)}")
    if not closed:
        return None
    return (f"Guard unlock closed: the stage moved from {data.get('stage')} to "
            f"{stage(root) or 'missing'}; the guard and the deny rules hold again."
            + "".join(f" {p}." for p in problems))


def describe(data):
    entries = data.get("entries") or []
    reasons = "; ".join(f"\"{e.get('reason')}\" ({e.get('by')}, {e.get('time')})" for e in entries)
    return (f"paths {', '.join(data.get('paths') or [])} in stage {data.get('stage')}; "
            f"owner's words: {reasons}")


def short(root):
    """One line for the session start and the acceptance card, or None while locked."""
    data = active(root)
    if data is None:
        return None
    return (f"GUARD UNLOCKED by the owner: {describe(data)}. The guard lets these paths "
            f"through until the stage changes or `{SCRIPT} lock`.")


def cmd_unlock(root, args):
    globs = []
    for g in (g.strip() for g in args.paths):
        while g.startswith("./"):
            g = g[2:]
        if g:
            globs.append("*" if g == "**" else g)
    reason = (args.reason or "").strip()
    if not globs:
        return fail("name the paths to open with --paths (globs relative to the project; "
                    "'*' while the guard itself is broken).")
    if not reason:
        return fail("give the owner's own words with --reason; unlock only when the owner asked.")
    if not os.path.isdir(os.path.join(root, ".claude")):
        return fail(f"no .claude/ in {root}.")
    current = stage(root)
    data = active(root)
    if data is None:
        close(root, "replaced by a new unlock")  # one given in another stage

        data = {"stage": current, "paths": [], "entries": [], "lifted": {}}
    for g in globs:
        if g not in data["paths"]:
            data["paths"].append(g)
    entry = {"time": now(), "by": owner_name(root), "reason": reason, "paths": globs}
    data["entries"].append(entry)
    lifted, problems = lift(root, data["paths"])
    for rel, rules in lifted.items():
        have = data["lifted"].setdefault(rel, [])
        have.extend(r for r in rules if r not in have)
    write_text(root, UNLOCK_FILE, json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    log(root, dict(entry, action="unlock", stage=current))
    lifted_rules = sorted({r for rules in data["lifted"].values() for r in rules})
    print(f"Guard unlocked in stage {current or 'missing'} for {', '.join(data['paths'])} "
          f"(reason recorded in {UNLOCK_FILE}).")
    if lifted_rules:
        print(f"Deny rules taken out of the settings: {', '.join(lifted_rules)}. Claude Code "
              "reloads settings files while it runs, so no restart is needed; if an edit is "
              "still denied, check /status or restart the session.")
    for p in problems:
        print(f"Note: {p}.")
    print(f"It closes when the stage changes, or now with `{SCRIPT} lock`. The session start "
          "and the acceptance card show it.")
    return 0


def cmd_lock(root, _args):
    closed, problems = close(root, "lock")
    if not closed:
        print("The guard is locked (no unlock open).")
        return 0
    print("Guard locked again; the deny rules are back in the settings.")
    for p in problems:
        print(f"Note: {p}.")
    return 1 if problems else 0


def cmd_status(root, args):
    note = close_if_stage_changed(root)
    if note:
        print(note)
    line = short(root)
    if args.short:
        if line:
            print(line)
        return 0
    if line is None:
        print("Guard: locked (no unlock open).")
    else:
        print(line)
    missing = []
    for rel in SETTINGS_FILES:
        data, _ = load_settings(root, rel)
        deny = ((data or {}).get("permissions") or {}).get("deny") or []
        if data is not None and any(r in deny for r in DENY_RULES):
            missing += [f"{rel}: {r}" for r in DENY_RULES if r not in deny]
    if missing:
        print("Deny rules not in force: " + "; ".join(missing) + ".")
    return 0


def fail(message):
    print(f"gh_guard: {message}", file=sys.stderr)
    return 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p_unlock = sub.add_parser("unlock")
    p_unlock.add_argument("--paths", nargs="+", default=[])
    p_unlock.add_argument("--reason")
    sub.add_parser("lock")
    p_status = sub.add_parser("status")
    p_status.add_argument("--short", action="store_true",
                          help="one line while an unlock is open, nothing while locked")
    args = parser.parse_args(argv)
    handler = {"unlock": cmd_unlock, "lock": cmd_lock, "status": cmd_status}[args.command]
    return handler(project_root(), args)


if __name__ == "__main__":
    sys.exit(main())
