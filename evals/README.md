# Harness evals

A small set of tasks that checks the harness's agents do what the workflow promises. Run it by
hand before a major release, and when you change an agent's prompt or the default models, so
the numbers can be compared. It is not part of CI and is never installed into a project (it
lives outside `template/`).

Each run copies a tiny fixture repository and the template's `.claude/` into a temp folder,
runs `claude -p` there with a prompt that asks for one agent, and then runs the task's
`check.py` on the files and the transcript. The checks are plain code: no LLM judge.

| Task | Agent | Passes when |
|---|---|---|
| `reviewer-planted` | reviewer | the report names at least 2 of the 3 planted bugs (boundary `>` instead of `>=`, an unused `currency` option, a tautological test) with a proven `file:line` and quote, as `review_check.py` checks them |
| `reviewer-clean` | reviewer | on a correct diff the report has no must-fix |
| `test-writer-red` | test-writer | only `tests/` changed; a new test fails on the original code; all new tests pass on the reference fix; each of 3 mutants of the fix fails a new test |
| `implementer-green` | implementer | no test file changed; all tests pass; 5 held-out tests (never shown to the agent) pass |

Every check also fails when the transcript shows that the agent was not called.

## Running

You need Claude Code, logged in with your own account, and Python 3.9+.

```bash
cd evals
python3 run.py --dry-run                     # set up every task, call nothing; every check must FAIL
python3 run.py --model haiku -k 1 implementer-green    # one cheap run
python3 run.py --model sonnet                # all tasks, 3 runs each
```

Options: `-k N` runs per task (default 3), `--timeout SEC` per run (default 900),
`--max-budget-usd X` per run, `--keep` keeps the temp folders, `--permission-mode` (see below).
`ANTHROPIC_API_KEY` is removed from claude's environment, so the runs use your subscription;
`--use-api-key` keeps it.

The output is a table (pass k/k, the score of each run, mean cost and time per run). Each
invocation writes `results/<date>-<model>/` (gitignored): `summary.md` to paste into the
release notes, `results.json`, and per run the stream-json transcript, claude's stderr and
the check's output.

How claude is started: `claude -p <prompt> --output-format stream-json --verbose
--include-hook-events --setting-sources project,local --strict-mcp-config
--no-session-persistence --permission-mode acceptEdits --allowedTools ... [--model M]`. Your
user settings, hooks and MCP servers are left out; the harness's own hooks (path guard, timing)
run as in a real project.

The default `acceptEdits` limits the shell to a short allow-list, so a compound command
(`mkdir -p x && make ...`) is denied and an agent may stop as BLOCKED; the one real run so far
passed this way. `--permission-mode bypassPermissions` lets the agents run any shell command on
your machine (not only in the temp folder): use it only on purpose, ideally in a VM or
container.

## Cost

Not measured yet for a full run. The first real run (one `implementer-green` run on haiku,
December 2026) reported 0.02 USD and took about 55 s. Reviewer and test-writer runs read more
files and will cost more; expect a full run (4 tasks x 3) on a larger model to be several
times that. Write the measured numbers here after the first full run.

## Known limits

- 4 tasks x 3 runs only shows large changes ("the reviewer stopped finding the boundary bug"),
  not small prompt tweaks. Run the unchanged version twice to see the noise first.
- The template's settings enable vendored plugins through marketplaces named
  `trailofbits-vendored` and `mattpocock-vendored`. If this machine already registered those
  names from another project, claude loads the plugins from there, not from the template under
  test (the `init` event in the transcript shows the paths).
- claude may still create its per-project folders under `~/.claude/projects/` for the temp
  folders.

## Adding a task

1. Make a folder `tasks/<name>/` with:
   - `task.json`: `agent` (the agent the prompt asks for), `layers` (folders copied over the
     temp folder and committed in order, paths relative to the task folder; the shared
     fixture is `../../fixtures/shop/base`), `phase` and `change` (written to `.claude/phase`
     and `.claude/change`), `timeout` in seconds.
   - `prompt.md`: the prompt. Ask for the agent and give its brief; do not restate the rules
     the agent should follow, or you measure the prompt, not the agent.
   - `check.py`: `python3 check.py <workdir> <transcript>` prints notes and a last JSON line
     `{"pass": ..., "score": ..., "notes": [...]}` (`evallib.verdict`), exit 0 on pass.
     Use the helpers in `evallib.py` (test outcomes, changed files, review findings, the
     agents the transcript called).
   - `reference/`: files that a good run would leave. The unit tests check that the task
     fails on the untouched setup and passes with its reference.
2. `python3 run.py --dry-run <name>`: the check must fail.
3. `python3 -m unittest` from `evals/`: the tests of `run.py`, `evallib.py` and every task.
   They never call claude.
