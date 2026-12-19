# State and invariants

Part of `.claude/gh/WORKFLOW.md`, read on demand: the `/gh-*` skills that move a change read it at their start (stage files, amend window, the guard and its unlock, rulings, owner channel, approvals, who writes what, done gate); a subagent reads it only when the guard or the done gate refuses it and the message does not say enough. Rules named by number (rule 5) and sections (§5) are those of `.claude/gh/WORKFLOW.md`, which is always loaded.

- Stage: the single word in `.claude/phase` (`init | idle | shape | design | design:skeleton |
  design:plan | build:scaffold | build:red | build:green | build:merge | build:review | build:e2e |
  build:amend | verify | release`).
  Active change: `.claude/change` (one at a time). Fix rounds: `.claude/fix-round`. The
  running wave: `.claude/wave` (written and cleared by `trace_check.py waves`, with its
  worktrees and branches; merged by `gh_wave.py merge`), its agents in
  `.claude/wave-agents.json` (written by the guard, released by the `SubagentStop` hook). Tasks
  that wait for the owner's answer: `.claude/waiting.json` (`gh_wave.py wait|answered`; they
  and the tasks behind them are left out of the build, the stage does not change). The
  hooks of an agent in a wave's worktree read and write the main checkout's `.claude/`. These
  files change only through the shell, by the main agent, after the gate. A stage **back** into
  shape or design (`shape`, `design`, `design:skeleton`, `design:plan`) from build, verify or
  release is
  written only by `python3 -I .claude/gh/scripts/gh_phase.py set <stage> --reason "<the
  owner's words>"` (T14, T15; the reason goes to `notes/rulings.md`).
- **Amend window.** A document fix during build that a ruling needs — a name in `design.md`,
  an ADR and its `suppressions.txt` line, a delta spec that contradicts the design without
  changing what the owner approved — goes through `gh_phase.py amend design|spec --files
  <paths> --reason <text>`: only from `build:*`, it opens exactly the named files (stage
  `build:amend`, window in `.claude/amend`), records the ruling, and `gh_phase.py amend done`
  returns to the stage it came from. After a design amend `plan-checker` compares it with the
  delta specs. Behaviour, the contract or the plan are never amended: ask the owner (T14).
- `.claude/hooks/guard_paths.py` limits writable paths per stage; `openspec/specs/` and the
  archive change only through `openspec archive`. A refusal is the guard doing its job, not an
  obstacle: if it blocks needed work, stop and tell the owner (only the owner unlocks it, below).
  It also reads what is written: skip markers in tests,
  lint/type suppressions, more than one new test per write at RED with the TDD cycle `test`,
  linter/CI configuration outside `init` and `design:skeleton`, and shell commands that bypass
  git hooks. After every shell command it compares the stage files and the documents
  (proposal, design, test plan, specs, `api/`, ADRs, living docs, `suppressions.txt`) with a
  snapshot taken before it, and reverts what the command changed against these rules: a
  stage written back by hand, the amend window touched outside `gh_phase.py`, and in build and
  verify a document written by `sed -i`, `python3 -`, a heredoc or the like, and a stack
  file (code, build, tests) the one who ran the command may not write in that stage
  (compared through git; skipped while another subagent runs). It also refuses build files
  that hide a failure or lower a bar (`|| true`, `exit 0`, a lower `fail_under`), and records
  the change's base for `gate-tamper` when the stage first enters build. It **fails closed**:
  an error inside the guard (a malformed `paths.ini`, a broken script) blocks every write with
  what broke and in which file, and the hook settings block on a crash or a timeout
  (`"onFailure": "block"`). A second, static lock sits in the settings: `permissions.deny`
  refuses Edit and Write of `.claude/hooks/`, `.claude/gh/scripts/`, `.claude/gh/vendor/` and
  the settings files (the workflow's own scripts still write them through the shell).
- **The owner's unlock of the guard.** When the guard blocks work the owner wants done, or is
  broken itself, only the owner lets it through: the main session runs
  `python3 -I .claude/gh/scripts/gh_guard.py unlock --paths <globs> --reason "<the owner's
  words>"` **only when the owner asked for it in their own words** (quoted in `--reason`),
  never on its own initiative, never to get past a refusal it merely finds inconvenient, and
  never from a subagent (the guard refuses `gh_guard.py unlock|lock` there; a subagent reports
  what was refused). `--paths '*'` is for a broken guard. It records who, when, why, which
  paths and the stage in `.claude/guard-unlock.json`, takes out the deny rules the paths touch
  (Claude Code reloads the settings, no restart), and lets the listed paths through, also for
  the main session in build. It closes itself when the stage changes, or with `gh_guard.py
  lock` once the work is done; `gh_guard.py status` shows it, the session start prints it
  loudly and the acceptance card names it. When the guard cannot even start, Bash is blocked too: the
  owner runs the unlock in their own terminal.
- **Rulings.** Small calls the agent makes without the owner (an ambiguity a sensible builder
  settles, a refused review finding) are one line each in `<change>/notes/rulings.md`, listed
  in the plan review (*Decided for you*) and on the acceptance card so the owner can overturn them. A call that changes behaviour,
  the contract, the plan, a threshold or the stack is never a ruling: ask. For example: dropping, merging or
  weakening a test-plan row; an HTTP status or error code the contract does not name; a limit,
  timeout or retry count the specs do not give; lowering a coverage or mutation threshold; a
  new dependency. A clash with a lint or type rule found in build **is** a ruling, never a
  question about rule codes (details in `/gh-build`, *Rulings*): renaming to satisfy a rule
  (ruff N818: `InsufficientFunds` → `InsufficientFundsError`) when the name is not in the
  contract; a rule exception for one folder (S311 for a seeded random in a simulator, S603 for
  `subprocess` in autotests) — still an ADR and a line in `.claude/gh/suppressions.txt`;
  choosing among libraries already in the approved stack or already installed (reading YAML
  with a parser a test tool already pulls in). A technical edit that keeps what is built and
  tested is a ruling too, never a question: a file added to a task's `Files:` line (the
  platform module a task needs), a signature in `design.md` that no contract names, a task split
  in two with the same test-plan rows.
- Progress lives in `openspec status --change <name> --json` and the checkboxes of
  `tasks.md`. A task is `[x]` only with gate evidence.
- **Owner channel** (`owner.channel` in `.claude/gh/defaults.ini`, asked by `/gh-setup`):
  - `plannotator` — documents open in an annotate session with `gate: true`, code in a review
    session with `gate: true`; decisions are `:::question` blocks inside the document; only an
    explicit approval passes.
  - `terminal` — a card in chat with file paths; the decisions and the approval through
    `AskUserQuestion` (recommendation first, last question "Approve?"); for acceptance a
    card with `git diff --stat`, 3–7 "look here" points with `file:line` and "Try it".
- An owner stop's approval is recorded in the artefact: `Status: accepted by owner, <date>,
  <stop>` — `plan review` in `plan.md` (the `bug` lane: in `test-plan.md`), `contract review`
  in `plan.md`, `acceptance` in `docs/release/<change>/pr.md` with the approved commit
  (`, commit <sha>`; the `chore` lane records only this one). `acceptance.md` and the fix plans carry no approval.
  A T14 that carries out exactly the option the owner picked on a card is not approved again:
  the plan keeps its `Status:` line, `gh_phase.py set` records the owner's words as a ruling,
  and the next owner card lists the change. Only a result that differs from the choice
  (another behaviour, scope, contract or threshold) goes back to the owner.
- Agents and what they write (path groups from `.claude/gh/paths.ini`): `domain-scaffolder`
  and `implementer` — `code` and `build`; `merger` — `code`, `build` and `tests` only in `build:merge` (a wave's
  conflicts; a test file only taken whole from both sides); `test-writer` — `tests` (and the component tests'
  visual baselines); `autotest-writer` — `autotests` (black-box through the API or the UI,
  never the component's code); `loadtest-writer` — `loadtests` (load, or the profile's
  performance budgets); `securitytest-writer` — `securitytests` (prompt-injection tests
  against the local app, only after the owner's yes at the plan review); `reviewer`, `ui-reviewer` (UI components: in build screenshots against the approved
  prototype and the UI packs, in verify the E2E evidence), `security-auditor`, `check-*`, `plan-checker` —
  reports only; `skeleton-builder` — what `design:skeleton` allows (layout, `paths.ini`,
  `commands.mk`, CI, living architecture and security docs), in `design:skeleton` and, built
  ahead, in `design`; `planner` — the change's `test-plan.md`, `plan.md`, `tasks.md` in
  `design:plan` (drafts in `notes/drafts/` before it); `review.md` in `design:plan` and
  `contract-review.md` in `design` by the main session or the one agent it briefs; in `verify` a `general-purpose`
  subagent writes the release drafts in `docs/release/<change>/drafts/`. `implementer` never touches tests,
  the contract or files in `.claude/protected-interfaces.txt`.
- **Done gate.** `.claude/hooks/done_gate.py` (PostToolUse, PostToolUseFailure, Stop,
  SubagentStop): an agent that changed a `code` or `tests` path (`paths.ini`) with
  Edit/Write after its last test run cannot finish. A test run is `make -f .claude/gh/gh.mk
  gate-fast | gate-task | gate-verify | gate-release`, the `test` / `test-fast` command of
  *Commands*, or a common runner (pytest, npm test, go test, …); it clears only when it
  passes (in `build:red` a failing run counts too), and never when the command hides its exit
  code (`| tail`, `|| true`, `; …`: write the log with `> <log> 2>&1`). The stop is blocked
  with the command to run, at most 2 times in a row; then the agent stops and a line goes to
  `docs/build/<change>/done-gate.md` and to the owner's screen. Each agent has its own
  record (`.claude/done-gate.json`, by `agent_id`, the main session by `session_id`);
  reviewers and checkers are never held, and nothing happens without an active change.
- **Running subagents.** `.claude/gh/scripts/gh_timing.py` keeps the subagents that run now in
  `.claude/timing.json` (never edited by hand): the `SubagentStart` hook adds one, the done
  gate's `SubagentStop` drops it and frees its wave task. The guard reads the list. The start
  hook also keeps the path of the subagent's transcript, so `gh_timing.py watch` (the build's
  watchdog) can tell a subagent that makes no progress; `gh_timing.py stopped <agent_id>`
  drops one the orchestrator stopped.
- Scope changes need the owner. `.claude/gh/vendor/` holds third-party skills unchanged; update them only
  by re-vendoring.
