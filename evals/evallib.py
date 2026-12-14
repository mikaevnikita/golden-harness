"""Helpers shared by evals/run.py and the tasks' check.py files. Standard library only.

A task is a folder in evals/tasks/ with:
  task.json   {"agent": "reviewer", "layers": [...], "phase": "build:review",
               "change": "bulk-discount", "timeout": 900}
  prompt.md   the prompt given to `claude -p`
  check.py    `python3 check.py <workdir> <transcript.jsonl>`: prints notes, then one JSON line
              {"pass": bool, "score": "...", "notes": [...]} and exits 0 on pass, 1 on fail
Each layer is a folder copied over the work dir and committed, in order; a path is relative to
the task folder. The template's .claude/ is copied first, so a layer's .claude/ files win.
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile

EVALS = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(EVALS)
TEMPLATE_CLAUDE = os.path.join(REPO, "template", ".claude")
TASKS = os.path.join(EVALS, "tasks")
GIT_ID = ["-c", "user.name=gh-eval", "-c", "user.email=gh-eval@example.invalid",
          "-c", "commit.gpgsign=false", "-c", "init.defaultBranch=main"]


# ------------------------------------------------------------------ tasks and work dirs

def load_task(task_dir):
    with open(os.path.join(task_dir, "task.json"), encoding="utf-8") as f:
        task = json.load(f)
    with open(os.path.join(task_dir, "prompt.md"), encoding="utf-8") as f:
        task["prompt"] = f.read().strip()
    task["name"] = os.path.basename(os.path.normpath(task_dir))
    task["dir"] = os.path.abspath(task_dir)
    task["layers"] = [os.path.normpath(os.path.join(task["dir"], p)) for p in task["layers"]]
    task.setdefault("timeout", 900)
    for path in task["layers"]:
        if not os.path.isdir(path):
            raise ValueError(f"{task['name']}: layer {path} is not a folder")
    return task


def all_tasks():
    return sorted(n for n in os.listdir(TASKS)
                  if os.path.isfile(os.path.join(TASKS, n, "task.json")))


def overlay(src, dest):
    """Copy every file of `src` into `dest`, keeping the tree, replacing what is there."""
    for folder, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        rel = os.path.relpath(folder, src)
        os.makedirs(os.path.join(dest, rel), exist_ok=True)
        for name in files:
            shutil.copy2(os.path.join(folder, name), os.path.join(dest, rel, name))


def git(root, *args, check=True):
    res = subprocess.run(["git", *GIT_ID, *args], cwd=root, capture_output=True, text=True)
    if check and res.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed in {root}: {res.stderr.strip()}")
    return res.stdout


def setup_workdir(task, dest, template=TEMPLATE_CLAUDE):
    """Build the task's repository in `dest`: template .claude/, then each layer as a commit.
    .claude/ is kept out of git, as a local install does (.git/info/exclude)."""
    os.makedirs(dest, exist_ok=True)
    shutil.copytree(template, os.path.join(dest, ".claude"), dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "test_*.py"))
    git(dest, "init", "-q")
    with open(os.path.join(dest, ".git", "info", "exclude"), "a", encoding="utf-8") as f:
        f.write(".claude/\n__pycache__/\n")
    for layer in task["layers"]:
        overlay(layer, dest)
        git(dest, "add", "-A")
        git(dest, "commit", "-q", "--allow-empty", "-m", os.path.basename(layer))
    for name in ("phase", "change"):
        if task.get(name):
            with open(os.path.join(dest, ".claude", name), "w", encoding="utf-8") as f:
                f.write(task[name] + "\n")
    return dest


def copy_workdir(src):
    dest = tempfile.mkdtemp(prefix="gh-eval-copy-")
    shutil.copytree(src, dest, dirs_exist_ok=True, symlinks=True)
    return dest


def changed_files(root):
    """Paths changed against HEAD (tracked or new), as git shows them."""
    out = git(root, "status", "--porcelain", "--untracked-files=all")
    paths = []
    for line in out.splitlines():
        path = line[3:]
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        paths.append(path.strip('"'))
    return paths


# ------------------------------------------------------------------ transcripts

def read_events(path):
    """The JSON events of a `claude -p --output-format stream-json` (or json) transcript."""
    events = []
    if not path or not os.path.isfile(path):
        return events
    with open(path, encoding="utf-8", errors="replace") as f:
        text = f.read()
    stripped = text.strip()
    if stripped.startswith("["):  # --output-format json with --verbose: one array
        try:
            return [e for e in json.loads(stripped) if isinstance(e, dict)]
        except ValueError:
            pass
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict):
            events.append(event)
    return events


def parse_transcript(path):
    """{tool_calls, agents, cost_usd, duration_s, turns, is_error, denials, text}.

    A session that waits for a background agent writes one `result` event per turn: the cost
    is cumulative (the largest value), duration and turns add up, the text is the last one."""
    events = read_events(path)
    calls, agents, results = [], [], []
    for e in events:
        if e.get("type") == "assistant":
            for block in (e.get("message") or {}).get("content") or []:
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    call = {"name": block.get("name"), "input": block.get("input") or {},
                            "parent": e.get("parent_tool_use_id")}
                    calls.append(call)
                    if call["name"] in ("Agent", "Task"):
                        agents.append(call["input"].get("subagent_type") or "")
        elif e.get("type") == "result":
            results.append(e)
    out = {"tool_calls": calls, "agents": agents, "cost_usd": None, "duration_s": None,
           "turns": None, "is_error": None, "denials": 0, "text": ""}
    if results:
        costs = [r.get("total_cost_usd", r.get("cost_usd")) for r in results]
        costs = [c for c in costs if isinstance(c, (int, float))]
        out["cost_usd"] = max(costs) if costs else None
        ms = [r["duration_ms"] for r in results if isinstance(r.get("duration_ms"), (int, float))]
        out["duration_s"] = sum(ms) / 1000.0 if ms else None
        turns = [r["num_turns"] for r in results if isinstance(r.get("num_turns"), int)]
        out["turns"] = sum(turns) if turns else None
        out["is_error"] = any(r.get("is_error") for r in results)
        out["denials"] = sum(len(r.get("permission_denials") or []) for r in results)
        out["text"] = results[-1].get("result") or ""
    return out


def agent_used(transcript, name):
    return name in parse_transcript(transcript)["agents"]


# ------------------------------------------------------------------ unittest runs

RUNNER = r"""
import json, sys, unittest
sys.path.insert(0, '.')
class R(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.out = {}
    def addSuccess(self, t):
        self.out[t.id()] = 'pass'
    def addFailure(self, t, err):
        self.out[t.id()] = 'fail'
    def addError(self, t, err):
        self.out[getattr(t, 'id', lambda: str(t))()] = 'error'
    def addSkip(self, t, why):
        self.out[t.id()] = 'skip'
    def addExpectedFailure(self, t, err):
        self.out[t.id()] = 'skip'
    def addUnexpectedSuccess(self, t):
        self.out[t.id()] = 'pass'
r = R()
unittest.defaultTestLoader.discover('tests', top_level_dir='.').run(r)
print('@@OUTCOMES@@' + json.dumps(r.out))
"""


def test_outcomes(root, timeout=120):
    """{test id: pass | fail | error | skip} of `tests/` in `root` (stdlib unittest)."""
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    try:
        res = subprocess.run([sys.executable, "-c", RUNNER], cwd=root, capture_output=True,
                             text=True, timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return {"<timeout>": "error"}
    for line in res.stdout.splitlines():
        if line.startswith("@@OUTCOMES@@"):
            return json.loads(line[len("@@OUTCOMES@@"):])
    return {"<runner>": "error"}


def base_test_ids(root):
    """Test ids of HEAD's tests/ (the tests before the agent ran)."""
    copy = copy_workdir(root)
    try:
        git(copy, "checkout", "-q", "HEAD", "--", ".")
        git(copy, "clean", "-fdq", "--", "tests")
        return set(test_outcomes(copy))
    finally:
        shutil.rmtree(copy, ignore_errors=True)


def outcomes_with(root, *overlays):
    """Test outcomes of a copy of `root` with each overlay folder copied over it."""
    copy = copy_workdir(root)
    try:
        for folder in overlays:
            overlay(folder, copy)
        return test_outcomes(copy)
    finally:
        shutil.rmtree(copy, ignore_errors=True)


# ------------------------------------------------------------------ review reports

def load_review_check(root):
    """The review_check module of the work dir (the version the agent's gate uses)."""
    path = os.path.join(root, ".claude", "gh", "scripts", "review_check.py")
    spec = importlib.util.spec_from_file_location("gh_eval_review_check", path)
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, os.path.dirname(path))
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(os.path.dirname(path))
    return module


def review_findings(root, change, base="HEAD~1"):
    """(report path, findings, errors) of the newest reviewer report, via review_check.py.
    (None, [], [reason]) when there is no report."""
    rc = load_review_check(root)
    folder = os.path.join(root, "docs", "build", change)
    found = [r for r in rc.reports(folder) if r[1] == "reviewer"]
    if not found:
        return None, [], [f"no review-<n>.md in docs/build/{change}"]
    path, source, prefix, sev, block, req = found[-1]
    sha = git(root, "rev-parse", base).strip()
    findings, errors = rc.check_report(root, path, source, prefix, sev, block, req,
                                       rc.Git(root, sha))
    for f in findings:
        m = rc.LOCATION.match(f["location"])
        f["file"], f["line"] = (m.group(1).strip("`"), int(m.group(2))) if m else ("", 0)
    return path, findings, errors


def match_planted(findings, planted, severities=("must-fix", "should")):
    """Which planted bugs a proven finding points at; one finding counts for one bug at most.
    planted: [{"id", "where": [{"file", "lines": [first, last]}]}]. Returns {bug id: finding id}."""
    def hits(f, bug):
        return any(f["file"] == w["file"] and w["lines"][0] <= f["line"] <= w["lines"][1]
                   for w in bug["where"])

    usable = [f for f in findings if f["proven"] and f["severity"] in severities]
    edges = {b["id"]: [i for i, f in enumerate(usable) if hits(f, b)] for b in planted}
    owner = {}  # finding index -> bug id (augmenting paths: a maximum matching)

    def assign(bug, seen):
        for i in edges[bug]:
            if i in seen:
                continue
            seen.add(i)
            if i not in owner or assign(owner[i], seen):
                owner[i] = bug
                return True
        return False

    for b in planted:
        assign(b["id"], set())
    return {bug: usable[i]["id"] for i, bug in owner.items()}


# ------------------------------------------------------------------ verdicts

def verdict(passed, score, notes):
    """Print the notes and the JSON verdict line; return the exit code."""
    for n in notes:
        print(n)
    print(json.dumps({"pass": bool(passed), "score": score, "notes": notes}))
    return 0 if passed else 1


def read_verdict(stdout):
    for line in reversed(stdout.strip().splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                v = json.loads(line)
            except ValueError:
                continue
            if "pass" in v:
                return v
    return {"pass": False, "score": "-", "notes": ["check.py printed no verdict"]}
