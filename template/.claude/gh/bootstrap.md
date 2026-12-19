# First run in a repository (stage `init`)

Steps 1 and 2 (owner settings, output style) are done by `/gh-setup` right after the
install. The rest is done by the first `/gh-shape` while `.claude/phase` is `init` (or
missing), before the interview; it also does steps 1 and 2 when `[owner]` in
`.claude/gh/defaults.ini` is still empty (an install from before 1.0.1), and skips them
otherwise. Three questions to the owner (four when the components cannot be detected), the rest
is checked quietly. No gate: the owner sees the
result in the first lines of the interview.

Read `.claude/gh/project-guide.md` (what goes in each section of `PROJECT.md`) and look at the repository: empty, or existing code with its own
tests, Makefile and CI? Existing code and docs are kept; the workflow is added around them.
`python3 -I .claude/gh/scripts/gh_install.py plan --target . --json` → `detect` lists the stack,
build files, commands and CI it found (installed by `/gh-setup`: nothing of the workflow is
committed, it is listed in `.git/info/exclude`, and Claude Code settings go to
`.claude/settings.local.json`).

0. **New or existing** — quietly, no question: tracked code outside `docs/` and dot-folders →
   `python3 -I .claude/gh/scripts/gh_quality.py set project.kind adopted` and
   `… set project.base <default branch>` (`git symbolic-ref --short refs/remotes/origin/HEAD`
   without `origin/`, else `main` / `master`, whichever exists); otherwise `project.kind new`.
   An adopted repository keeps its root `CLAUDE.md` (the team's rules load beside the workflow;
   a conflict between them is asked, never settled silently), its build files and its CI; its
   stack is kept as it is (design of the first change shows it), and `.claude/gh/adopt.md` replaces the skeleton.

1. **Owner settings** in two `AskUserQuestion` calls. Every question is its own tab with its
   own options (recommendation first, the owner can always type another language); never
   offer bundles such as "RU + RU + RU" or "EN + EN + EN".

   First call, four questions:
   1. **Chat language** — every message and gate card. Options: the language the owner
      writes in (recommended), English, and one more likely language.
   2. **Documents language** — proposal, specs, design, test plan, tasks, ADRs, glossary,
      reports. Recommended: the chat language. If it is not English, say in one line what
      stays English in specs (headings, requirement and scenario names, which give the
      scenario IDs, SHALL / MUST, WHEN / THEN).
   3. **Commits language** — commit messages, the PR title and description, CHANGELOG.
      Recommended: the language of the repository's recent commits (`git log -20
      --format=%s`; a team's history decides), English when there is no history. The
      Conventional Commits type and scope stay English (`feat(payments): …`). Code,
      identifiers, test names and comments are always English.
   4. **Owner channel**: `plannotator` (gate cards and questions in the Plannotator Inbox,
      documents opened for annotation) or `terminal` (everything in this chat). Recommended:
      plannotator when `plannotator --version` works, else terminal. When it is not installed,
      the plannotator option says so: "not installed — I install it after your yes".
      **Plannotator missing and chosen** (rule 5: a new tool needs the owner's yes; this one
      installs for the user's machine, not the repository): show what runs, ask "Install
      Plannotator?" (`AskUserQuestion`, yes / use terminal), and on yes run
      `curl -fsSL https://plannotator.ai/install.sh | bash` (Windows PowerShell:
      `irm https://plannotator.ai/install.ps1 | iex`), then
      `claude plugin marketplace add backnotprop/plannotator` and
      `claude plugin install plannotator@plannotator`. Check `plannotator --version`; record it in
      *Approved stack*. A plugin installed from the shell loads only after `/reload-plugins` (or a
      new session): ask the owner to type `/reload-plugins` now — no restart, the
      conversation stays — and until it is done use the CLI fallbacks of `owner-gate.md` §2.
      The only restart `/gh-shape` mentions is the main session's context window (step 1). Install failed, no network, or "use terminal" → `terminal`; it
      can be switched later with `gh_quality.py set owner.channel plannotator`.

   Second call, two questions. The first — **models per step** (`.claude/gh/scripts/gh_models.py` →
   presets; the agents only: the main session keeps the owner's own model), asked as cost
   against quality:
      - **Balanced** (recommended) — thinking steps (plan check, planning, review,
        security audit) on Opus, writing code and tests on Sonnet, running checks on Haiku;
      - **Max quality** — every step one tier up (Sonnet → Opus, Opus → Fable), about twice
        the cost;
      - **Economy** — Sonnet everywhere, checks on Haiku, about half the cost;
      - **Custom** — Balanced now; the owner names the steps to change (`gh_models.py set`).
      Say in one line that with a fintech or crypto rule pack review and the security audit
      are raised (Fable; Opus in Economy), and that the implementer moves to a stronger model
      after two red gates on one task.

   The second — **context windows of the agents** (`[windows]` in `defaults.ini`: the
   auto-compact window of each agent; the main session's window is asked by `/gh-shape` at the
   start of every change). Say in one line that a bigger window means fewer compactions but
   weaker attention and a dearer turn, so above 400k it rarely pays. Options:
      - **As the preset** (recommended) — Economy: agents 100k; Balanced and Max: agents 200k;
      - **Agents 100k**;
      - **Agents 200k**;
      - **Custom windows** — a window per agent, asked next.

   **Custom windows**: `AskUserQuestion` calls of four questions each, one question (tab) per
   step in pipeline order — `plan-checker`, `skeleton-builder`, `planner`,
   `domain-scaffolder`, `test-writer`, `implementer`, `reviewer`, `ui-reviewer`,
   `security-auditor`, `autotest-writer`, `loadtest-writer`, `securitytest-writer`, `check-acceptance`,
   `check-autotests`, `check-perf` (four calls, the last with three questions). Each question names the step and what it does in a few words;
   options **100k**, **200k**, **300k**, **400k** in this order, the preset's value said in
   its option's description ("preset"); the owner's own value comes through "Other"
   (100k to 1m; outside that, say the range and ask that step again). An agent's window only
   makes it compact earlier than the main session: an option above the main session's window
   (`window main` in `gh_models.py show`) says in its description "runs at main's <value>".

   Write the answers: `python3 -I .claude/gh/scripts/gh_quality.py set owner.chat <lang>`,
   `… set owner.documents <lang>`, `… set owner.commits <lang>`, `… set owner.channel <plannotator|terminal>`,
   `python3 -I .claude/gh/scripts/gh_models.py preset <balanced|max|economy>` (Custom: `preset balanced`,
   then one `set <step> <model>/<effort>` per change the owner names), then the windows:
   nothing for "As the preset"; `gh_models.py window agents <v>` for Agents 100k or 200k;
   one `… window <step> <v>` per step for Custom windows. The preset is
   written into `.claude/agents/*.md` (`model:`, `effort:`, `autoCompactWindow:`; Claude Code
   reloads agent files, so the next subagent already uses them) and the main session's window
   into `.claude/settings.local.json` (`autoCompactWindow`: the preset's until `/gh-shape`
   asks it). The main session's window reaches only the next session: under `/gh-setup` its
   restart covers it; under `/gh-shape`, when the command prints that, keep the note for the
   end of the start screen (its window question may change the value again). The main session's model is not set by the workflow: the owner picks it with
   `/model`. From here on talk in the chat language and run gates with
   `.claude/gh/owner-gate.md`.
2. **Output style** — set `"outputStyle": "owner-brief"` in `.claude/settings.local.json` with a
   short `python3 -I -c` through the shell (the settings files are closed to Edit and Write by
   `permissions.deny`; keep every other key). It applies
   from the owner's next message (Claude Code reloads this key); say nothing about it.
3. **OpenSpec** — run `openspec --version` and look for `openspec/`.
   - Found, version >= 2.3: keep its specs, changes, default schema and installed skills.
   - Missing or older: propose installing a pinned version (`@fission-ai/openspec@<x.y.z>`,
     needs Node >= 22.20 — check `node --version`), globally or as a project dev dependency, as
     the owner chooses. This is the only install question of this step. After "yes": install,
     run `openspec init --scope project --tools claude`, and list the OpenSpec skills it
     installed: one copy in `.agents/skills/openspec*/`, linked from `.claude/skills/`; remove
     the ones the owner does not want from both folders. OpenSpec and Node get their row in
     *Approved stack* when the stack is approved (design of the first change).
   - Our commands never clash with OpenSpec's: ours are `/gh-*`, theirs `/openspec-*`.
   - OpenSpec sends anonymous usage stats by default. Ask whether to turn them off
     (`openspec config set telemetry.enabled false`).
4. **Schema** — `openspec/schemas/tdd-clean/` ships with the workflow; run
   `openspec schema validate tdd-clean`. Our rules live inside the schema's instructions, so
   `openspec/config.yaml` is never changed: OpenSpec applies its `rules` to every schema, and
   colleagues who use OpenSpec their own way must not get ours. Our changes pick the schema
   with `--schema tdd-clean`. The schema, `openspec/changes/`, and a `config.yaml` and skills
   (`.agents/skills/openspec*`, `.claude/skills/openspec*`) that `openspec init` created are
   workflow files: listed in `.git/info/exclude`, never committed.
5. **Components and profiles** — fill `.claude/gh/PROJECT.md` → *Components* (name, path, profile, rule
   packs; one row per deployable or buildable part). Adopted: also prefill *Approved stack* with
   what the repository already uses (one row per slice found, `as found, <date>`; the first design shows
   them) and *Commands* with the commands `detect` found. Detect components from the repository: a server
   with HTTP routes or a database → `backend`; a queue consumer, scheduler or batch job with no
   HTTP API → `worker`; `package.json` with React / Vue / Svelte / Angular / Next and pages →
   `web`; `ios/`, `android/`, `*.xcodeproj`, `build.gradle` with an Android app, `pubspec.yaml`,
   React Native or Expo → `mobile`; Electron, Tauri, WPF / WinUI, SwiftUI for macOS, Qt →
   `desktop`; a Unity `ProjectSettings/`, Godot `project.godot`, Unreal `*.uproject` → `game`;
   `foundry.toml`, `hardhat.config.*`, `Anchor.toml`, `*.sol` → `smart-contract`. An empty
   repository, or one where detection is unsure: ask in the same `AskUserQuestion` call as
   step 1 (or right after it), **multi-select**: "What does this project consist of?" with
   options backend, web, mobile, desktop, game, smart-contract, worker (the detected or the
   task's likely kinds marked recommended; the owner types a name or path under Other). Asked as
   what the product is (a website, a phone app, a game), never as a technology. When no task
   is known yet (no `$ARGUMENTS`, no task file), ask the open question of `/gh-shape` *Start*
   step 1 first, on its own, and take this question's likely kinds from the answer.
   For each component: read its profile index (`.claude/gh/profiles/<profile>.md`: *When*, the section files, *Default rule packs*); write the row
   (default paths: `.` for a single component, else `services/<name>/`, `web/`, `mobile/`,
   `desktop/`, `game/`, `contracts/`, `workers/<name>/`); put the profile's *Default rule
   packs* as `` `@rules/<path>.md` `` lines (code spans) in *Rule packs* (once each; keep the common ones). Domain
   packs (`.claude/gh/rules/domain/fintech/`, `.claude/gh/rules/domain/crypto/`) are proposed in shape when the task
   is about money or a chain, and enabled after the owner's "yes"; they make
   `stages.security = yes` and raise the review and security models (`gh_models.py apply`).
   The `llm-app/` packs are proposed in shape the same way when a component calls a language
   model; they force no stage. `.claude/gh/paths.ini` stays one file whose globs cover every
   component; it is filled when the skeleton is built.
6. **Project documents** — nothing is created ahead of time. `openspec/adr/` gets its first
   file with the first decision, `openspec/glossary.md` with the first domain term that needed
   settling (both in the documents language); keep an existing glossary or ADR folder of the
   repository and point to it from `.claude/gh/PROJECT.md`. If the task file lives in the repository, add it to
   `.claude/readonly-files.txt` (through the shell: the guard blocks Edit/Write there). A task
   in PDF (or another binary format) is converted **once** to text,
   `pdftotext -layout <task>.pdf .claude/gh/task.md` (poppler; `/gh-setup doctor` warns when it
   is missing; for `.docx`, `pandoc -t gfm`), checked against the original for tables and
   numbers, and also listed read-only. `.claude/gh/PROJECT.md` → *Task* names both; every
   later stage and subagent reads `.claude/gh/task.md`, in parts, never the PDF again.
   *Task* and *Domain notes* of `PROJECT.md` are written here, on the first run only (the
   guard refuses `PROJECT.md` in shape): later notes about a task or a change go to
   `openspec/changes/<name>/notes/` (`/gh-shape`).

Then `printf 'idle\n' > .claude/phase` and go on with the `/gh-shape` start. The stack, layout,
commands and CI are not decided here: the stack is chosen (new) or confirmed (adopted) in
design of the first change (part 1); right after it the skeleton is built (`.claude/gh/skeleton.md`)
or the repository is adopted (`.claude/gh/adopt.md`).
