#!/usr/bin/env python3
"""The workflow stage in `.claude/phase`, and the amend window of build.

    gh_phase.py get
    gh_phase.py set <stage> [--reason <text>]
    gh_phase.py amend design|spec --files <path>... --reason <text>
    gh_phase.py amend done

Forward moves may still be written by hand (`printf 'build:red\\n' > .claude/phase`). A move
**back** into a stage that opens documents (shape, design, design:skeleton, design:plan) from
build, verify or release goes only through `set` with the owner's reason (T14, T15): the guard reverts it
when a shell command writes it by hand.

`amend` is the one narrow way to correct a document during build without the owner: allowed
only in `build:*`, it opens exactly the named files for writing (stage `build:amend`, window in
`.claude/amend`), records a ruling in the change's `notes/rulings.md`, and `amend done` returns
to the stage it came from. What may be named:
- design: the change's `design.md`, `api/*` (the contract), `openspec/adr/*`,
  `.claude/gh/suppressions.txt`;
- spec: the change's delta specs (`specs/*`).
A stage change closes an open unlock of the path guard (`gh_guard.py`).
The move from design into `build:scaffold` of a change whose setup turned the contract and
domain review on (`gh_quality.py get review.contract` prints yes) needs the change's
`contract-review.md` and a `Status: accepted by owner, <date>, contract review` line in its
`plan.md`: `set` refuses it, and the guard reverts it when a shell command writes it by hand.
Every write of this script is appended to `.claude/phase-log` (JSON lines); the guard's check
after a shell command accepts a stage change only when this log moved with it.
"""
import argparse
import datetime
import fnmatch
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import gh_guard  # .claude/gh/scripts/gh_guard.py: the owner's unlock of the path guard
except ImportError:  # pragma: no cover  (an older install without it)
    gh_guard = None

PHASE_FILE = ".claude/phase"
CHANGE_FILE = ".claude/change"
AMEND_FILE = ".claude/amend"
LOG_FILE = ".claude/phase-log"
AMEND_STAGE = "build:amend"
STAGES = ("init", "idle", "shape", "design", "design:skeleton", "design:plan",
          "build:scaffold", "build:red", "build:green", "build:merge", "build:review", "build:e2e",
          AMEND_STAGE, "verify", "release")
# Stages that open the change's documents; going back into one is the owner's call.
DOC_STAGES = ("shape", "design", "design:skeleton", "design:plan")
RANK = {"init": 0, "idle": 0, "shape": 1, "design": 2, "design:skeleton": 3, "design:plan": 4,
        "verify": 6, "release": 7}
AMEND_KINDS = {
    "design": ["openspec/changes/{c}/design.md", "api/*", "openspec/adr/*",
               ".claude/gh/suppressions.txt"],
    "spec": ["openspec/changes/{c}/specs/*"],
}
CHANGE_NAME = re.compile(r"^[a-z0-9][a-z0-9-]*$")
CONTRACT_STATUS = re.compile(r"^Status:\s*accepted by owner,.*\bcontract review\b", re.M | re.I)


def rank(stage):
    return 5 if stage.startswith("build:") else RANK.get(stage, 0)


def is_backward(old, new):
    """A move from build, verify or release back into a stage that opens documents. Moves
    inside shape and design (a gate sent back) are the stages' own business."""
    return new in DOC_STAGES and bool(old) and rank(old) >= rank("build:") and rank(new) < rank(old)


def contract_review_missing(root, change, old, new):
    """Why the move from design into build:scaffold must wait for the contract and domain
    review, or None: the change's setup turned it on, and `contract-review.md` or the owner's
    `Status: accepted by owner, <date>, contract review` line in `plan.md` is missing."""
    if new != "build:scaffold" or not old.startswith("design") or not CHANGE_NAME.match(change or ""):
        return None
    try:
        import gh_quality  # the change's setup (proposal.md ## Setup) or its lane
        if gh_quality.contract_review(root, change) != "yes":
            return None
    except Exception:  # an install without it, or a setup gate-plan reports
        return None
    folder = f"openspec/changes/{change}"
    if not os.path.isfile(os.path.join(root, folder, "contract-review.md")):
        return (f"the change has the contract and domain review, and {folder}/contract-review.md "
                "is missing: write it, show it to the owner, then build.")
    if not CONTRACT_STATUS.search(read_word(root, f"{folder}/plan.md")):
        return (f"the change has the contract and domain review, and {folder}/plan.md has no "
                "`Status: accepted by owner, <date>, contract review` line: the owner approves "
                "contract-review.md first.")
    return None


def project_root():
    return os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


def read_word(root, name):
    try:
        with open(os.path.join(root, name), encoding="utf-8") as f:
            return f.read().strip()
    except FileNotFoundError:
        return ""


def write_text(root, name, text):
    path = os.path.join(root, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def read_window(root):
    """The open amend window: {kind, from, files, reason}, or None."""
    try:
        with open(os.path.join(root, AMEND_FILE), encoding="utf-8") as f:
            window = json.load(f)
    except (FileNotFoundError, ValueError):
        return None
    return window if isinstance(window, dict) else None


def read_log(root):
    try:
        with open(os.path.join(root, LOG_FILE), encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return ""


def log_entries(text):
    out = []
    for line in text.splitlines():
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict):
            out.append(entry)
    return out


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def set_stage(root, old, new, files=()):
    write_text(root, PHASE_FILE, new + "\n")
    entry = {"time": now(), "from": old, "to": new}
    if files:
        entry["files"] = list(files)
    with open(os.path.join(root, LOG_FILE), "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
    if gh_guard is not None:  # an owner's unlock of the guard ends with its stage
        note = gh_guard.close_if_stage_changed(root)
        if note:
            print(note)


def add_ruling(root, change, stage, call, why):
    """Append `R<k>: <date> <stage> — <call> — <why>` to the change's notes/rulings.md."""
    rel = f"openspec/changes/{change}/notes/rulings.md"
    path = os.path.join(root, rel)
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except FileNotFoundError:
        text = ""
    numbers = [int(n) for n in re.findall(r"^R(\d+):", text, re.M)]
    line = f"R{max(numbers, default=0) + 1}: {datetime.date.today()} {stage} — {call} — {why}\n"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        if text and not text.endswith("\n"):
            f.write("\n")
        f.write(line)
    return rel


def normalize(root, path):
    full = os.path.realpath(os.path.join(root, path))
    if os.path.commonpath([root, full]) != root:
        return None
    return os.path.relpath(full, root)


def cmd_get(root, _args):
    print(read_word(root, PHASE_FILE) or "missing")
    return 0


def cmd_set(root, args):
    old, new = read_word(root, PHASE_FILE), args.stage
    if new not in STAGES:
        return fail(f"unknown stage '{new}'; one of: {', '.join(STAGES)}.")
    if AMEND_STAGE in (old, new):
        return fail("the amend window opens and closes only with `gh_phase.py amend ...` and "
                    "`gh_phase.py amend done`.")
    change = read_word(root, CHANGE_FILE)
    waiting = contract_review_missing(root, change, old, new)
    if waiting:
        return fail(f"{old} → {new}: {waiting}")
    if is_backward(old, new):
        if not (args.reason or "").strip():
            return fail(f"{old} → {new} goes back to a stage that opens documents: the owner's "
                        "call (T14, T15). Give their words with --reason.")
        if change and CHANGE_NAME.match(change):
            add_ruling(root, change, old, f"stage back to {new} (owner)", args.reason.strip())
    set_stage(root, old, new)
    print(f"stage: {old or 'missing'} → {new}")
    return 0


def cmd_amend(root, args):
    old = read_word(root, PHASE_FILE)
    change = read_word(root, CHANGE_FILE)
    if args.kind == "done":
        window = read_window(root)
        if old != AMEND_STAGE or window is None:
            return fail("no amend window is open.")
        back = window.get("from") or "build:red"
        set_stage(root, old, back)
        os.remove(os.path.join(root, AMEND_FILE))
        print(f"amend closed; stage: {back}")
        if window.get("kind") == "design":
            print("Next: run `plan-checker` with the brief `amend`: compare the amended "
                  f"{', '.join(window.get('files') or [])} with the change's delta specs and "
                  "api/openapi.yaml; each mismatch is fixed before the build goes on.")
        return 0
    if not old.startswith("build:") or old == AMEND_STAGE:
        return fail(f"amend works only from a build stage (now: {old or 'missing'}); "
                    "before build the documents are open in their own stage.")
    if not change or not CHANGE_NAME.match(change):
        return fail("no active change in .claude/change.")
    reason = (args.reason or "").strip()
    if not reason:
        return fail("give the reason with --reason (it becomes the ruling's why).")
    if not args.files:
        return fail("name the files to open with --files.")
    allowed = [p.replace("{c}", change) for p in AMEND_KINDS[args.kind]]
    files = []
    for path in args.files:
        rel = normalize(root, path)
        if rel is None or not any(fnmatch.fnmatch(rel, p) for p in allowed):
            return fail(f"{path} cannot be opened by `amend {args.kind}`; it opens only "
                        f"{', '.join(allowed)}.")
        if rel not in files:
            files.append(rel)
    write_text(root, AMEND_FILE, json.dumps(
        {"kind": args.kind, "from": old, "files": files, "reason": reason}, indent=1) + "\n")
    set_stage(root, old, AMEND_STAGE, files)
    rulings = add_ruling(root, change, old, f"amend {args.kind}: {', '.join(files)}", reason)
    print(f"amend window open (from {old}): {', '.join(files)}. Ruling recorded in {rulings}. "
          "Close it with `python3 -I .claude/gh/scripts/gh_phase.py amend done`.")
    return 0


def fail(message):
    print(f"gh_phase: {message}", file=sys.stderr)
    return 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("get")
    p_set = sub.add_parser("set")
    p_set.add_argument("stage")
    p_set.add_argument("--reason")
    p_amend = sub.add_parser("amend")
    p_amend.add_argument("kind", choices=("design", "spec", "done"))
    p_amend.add_argument("--files", nargs="+", default=[])
    p_amend.add_argument("--reason")
    args = parser.parse_args(argv)
    handler = {"get": cmd_get, "set": cmd_set, "amend": cmd_amend}[args.command]
    return handler(project_root(), args)


if __name__ == "__main__":
    sys.exit(main())
