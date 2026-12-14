#!/usr/bin/env python3
"""Run the harness evals: each task k times through `claude -p`, then its deterministic check.

For every run: a temp dir gets the task's fixture repository (its layers as commits) and the
template's .claude/, `claude -p` runs the task prompt there (the prompt asks for one of the
harness's agents), then `check.py` reads the resulting files and the stream-json transcript.
The table at the end gives pass k/k, cost and time per run. Results go to evals/results/
(gitignored): one folder per invocation with each run's transcript and check output, plus
results.json and summary.md (short enough for release notes).

Manual and paid: it uses your own Claude login (the subscription). ANTHROPIC_API_KEY is removed
from the environment of `claude` unless --use-api-key is given. --dry-run builds the work dirs
and runs each check on the untouched setup (it must fail: the check needs the agent's work)
without calling claude.

Standard library only (Python 3.9+).
"""
import argparse
import datetime
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import evallib  # noqa: E402

RESULTS = os.path.join(evallib.EVALS, "results")
# With --permission-mode acceptEdits, the tools a run may use without a prompt; anything else is
# denied (--permission-prompts none). A compound command (`mkdir x && make ...`) matches no
# rule and is denied: pass --permission-mode bypassPermissions to allow it (your choice, not a default).
ALLOWED_TOOLS = ["Read", "Grep", "Glob", "Edit", "Write", "Agent", "Task", "TodoWrite",
                 "Bash(python3 *)", "Bash(python *)", "Bash(git *)", "Bash(make *)",
                 "Bash(ls *)", "Bash(cat *)", "Bash(mkdir *)", "Bash(cd *)", "Bash(head *)",
                 "Bash(tail *)", "Bash(grep *)", "Bash(wc *)", "Bash(tee *)"]
DROP_ENV = ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_SSE_PORT")


def claude_command(args, prompt):
    cmd = [args.claude_bin, "-p", prompt, "--output-format", "stream-json", "--verbose",
           "--include-hook-events",
           "--permission-mode", args.permission_mode, "--permission-prompts", "none"]
    if args.permission_mode != "bypassPermissions":
        cmd += ["--allowedTools", *ALLOWED_TOOLS]
    cmd += [
           # The project's settings only: not your user settings, plugins, hooks or MCP servers.
           "--setting-sources", "project,local", "--strict-mcp-config",
           "--no-session-persistence"]
    if args.model:
        cmd += ["--model", args.model]
    if args.max_budget_usd:
        cmd += ["--max-budget-usd", str(args.max_budget_usd)]
    return cmd


def claude_env(args):
    env = {k: v for k, v in os.environ.items() if k not in DROP_ENV}
    if not args.use_api_key:
        env.pop("ANTHROPIC_API_KEY", None)
    return env


def run_claude(cmd, cwd, env, timeout, transcript, stderr_path):
    """(exit code or 'timeout', wall seconds). Kills the whole process group on timeout."""
    start = time.time()
    with open(transcript, "w", encoding="utf-8") as out, \
            open(stderr_path, "w", encoding="utf-8") as err:
        proc = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=out, stderr=err,
                                stdin=subprocess.DEVNULL, start_new_session=True)
        try:
            code = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, signal.SIGTERM)
                proc.wait(timeout=10)
            except (OSError, subprocess.TimeoutExpired):
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
            code = "timeout"
    return code, time.time() - start


def run_check(task, workdir, transcript, out_path):
    res = subprocess.run([sys.executable, os.path.join(task["dir"], "check.py"), workdir,
                          transcript], capture_output=True, text=True, timeout=600)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(res.stdout + res.stderr)
    verdict = evallib.read_verdict(res.stdout)
    if res.returncode not in (0, 1) and verdict.get("pass") is None:
        verdict = {"pass": False, "score": "-", "notes": [res.stderr.strip()[-300:]]}
    return verdict


def one_run(args, task, run_dir, keep):
    os.makedirs(run_dir, exist_ok=True)
    workdir = tempfile.mkdtemp(prefix=f"gh-eval-{task['name']}-")
    evallib.setup_workdir(task, workdir, args.template)
    transcript = os.path.join(run_dir, "transcript.jsonl")
    row = {"workdir": workdir, "exit": None, "wall_s": None}
    if args.dry_run:
        open(transcript, "w").close()
        print(f"  dry run: {workdir}")
        print(f"  would run: {' '.join(claude_command(args, '<prompt.md>'))}")
    else:
        code, wall = run_claude(claude_command(args, task["prompt"]), workdir, claude_env(args),
                                args.timeout or task["timeout"], transcript,
                                os.path.join(run_dir, "stderr.txt"))
        row.update(exit=code, wall_s=round(wall, 1))
    info = evallib.parse_transcript(transcript)
    row.update(cost_usd=info["cost_usd"], duration_s=row["wall_s"] or info["duration_s"],
               turns=info["turns"], agents=info["agents"], is_error=info["is_error"],
               denials=info["denials"])
    row["check"] = run_check(task, workdir, transcript, os.path.join(run_dir, "check.txt"))
    if row["exit"] == "timeout":
        row["check"]["pass"] = False
        row["check"]["notes"].insert(0, "time limit reached")
    if info["denials"]:
        row["check"]["notes"].append(f"{info['denials']} tool call(s) denied by permissions")
    if keep or args.dry_run:
        row["kept"] = workdir
    else:
        shutil.rmtree(workdir, ignore_errors=True)
    return row


def mean(values):
    values = [v for v in values if isinstance(v, (int, float))]
    return sum(values) / len(values) if values else None


def summarize(rows_by_task, meta):
    lines = [f"Harness evals: model {meta['model'] or 'default'}, k={meta['k']}, "
             f"{meta['date']}, template {meta['version']}" + (" (dry run)" if meta["dry_run"] else ""),
             "",
             "| Task | Agent | Pass | Scores | Cost/run (USD) | Time/run (s) |",
             "|---|---|---|---|---|---|"]
    for name, (task, rows) in rows_by_task.items():
        passed = sum(r["check"]["pass"] for r in rows)
        cost, dur = mean(r["cost_usd"] for r in rows), mean(r["duration_s"] for r in rows)
        lines.append(f"| {name} | {task['agent']} | {passed}/{len(rows)} | "
                     f"{', '.join(str(r['check'].get('score')) for r in rows)} | "
                     f"{'-' if cost is None else f'{cost:.2f}'} | "
                     f"{'-' if dur is None else f'{dur:.0f}'} |")
    total = sum(r["cost_usd"] or 0 for _, rows in rows_by_task.values() for r in rows)
    lines += ["", f"Total cost: {total:.2f} USD (as `claude -p` reports it)."]
    return "\n".join(lines)


def version(template):
    try:
        with open(os.path.join(template, "gh", "VERSION"), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return "?"


def main(argv=None):
    p = argparse.ArgumentParser(description="Run the harness evals through `claude -p`.")
    p.add_argument("tasks", nargs="*", help="task names (default: all in evals/tasks)")
    p.add_argument("--model", default=None, help="model for the session and the agents "
                   "(alias such as haiku, sonnet, opus, or a full name)")
    p.add_argument("-k", type=int, default=3, help="runs per task (default 3)")
    p.add_argument("--timeout", type=int, default=0,
                   help="time limit per run in seconds (default: the task's, 900)")
    p.add_argument("--dry-run", action="store_true",
                   help="set up the work dirs and run the checks without calling claude")
    p.add_argument("--keep", action="store_true", help="keep the work dirs (temp folders)")
    p.add_argument("--max-budget-usd", type=float, default=None,
                   help="passed to claude: the most one run may spend")
    p.add_argument("--permission-mode", default="acceptEdits",
                   help="passed to claude (default acceptEdits: Bash limited to ALLOWED_TOOLS, "
                   "compound commands denied). bypassPermissions lets the agents run any shell "
                   "command on this machine; use it only on purpose")
    p.add_argument("--use-api-key", action="store_true",
                   help="keep ANTHROPIC_API_KEY in claude's environment (default: removed)")
    p.add_argument("--claude-bin", default="claude", help="the claude executable")
    p.add_argument("--template", default=evallib.TEMPLATE_CLAUDE, help=argparse.SUPPRESS)
    p.add_argument("--results", default=RESULTS, help="results folder (default evals/results)")
    args = p.parse_args(argv)

    names = args.tasks or evallib.all_tasks()
    unknown = [n for n in names if n not in evallib.all_tasks()]
    if unknown:
        p.error(f"unknown task(s): {', '.join(unknown)}; known: {', '.join(evallib.all_tasks())}")
    if not args.dry_run and not shutil.which(args.claude_bin):
        p.error(f"{args.claude_bin} not found; install Claude Code or pass --claude-bin")
    k = 1 if args.dry_run else args.k
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    out_dir = os.path.join(args.results, f"{stamp}-{args.model or 'default'}"
                           + ("-dry" if args.dry_run else ""))
    meta = {"model": args.model, "k": k, "date": stamp, "dry_run": args.dry_run,
            "version": version(args.template)}
    rows_by_task = {}
    for name in names:
        task = evallib.load_task(os.path.join(evallib.TASKS, name))
        rows = []
        for i in range(1, k + 1):
            print(f"{name}: run {i}/{k}", flush=True)
            row = one_run(args, task, os.path.join(out_dir, name, f"run-{i}"), args.keep)
            c = row["check"]
            print(f"  {'PASS' if c['pass'] else 'FAIL'} {c.get('score')}"
                  f"  cost {row['cost_usd'] if row['cost_usd'] is not None else '-'}"
                  f"  time {row['duration_s'] if row['duration_s'] is not None else '-'}"
                  f"  agents {','.join(row['agents']) or '-'}", flush=True)
            for n in c.get("notes", []):
                print(f"    {n}")
            rows.append(row)
        rows_by_task[name] = (task, rows)
    summary = summarize(rows_by_task, meta)
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "results.json"), "w", encoding="utf-8") as f:
        json.dump({"meta": meta, "tasks": {n: rows for n, (_, rows) in rows_by_task.items()}},
                  f, indent=2)
    with open(os.path.join(out_dir, "summary.md"), "w", encoding="utf-8") as f:
        f.write(summary + "\n")
    print()
    print(summary)
    print(f"\nResults: {out_dir}")
    if args.dry_run:
        print("Dry run: every check above should FAIL (nothing was done in the work dirs).")
        return 0 if not any(r["check"]["pass"] for _, rows in rows_by_task.values() for r in rows) else 1
    return 0 if all(r["check"]["pass"] for _, rows in rows_by_task.values() for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
