#!/usr/bin/env python3
"""PreToolUse guard: which project files Edit/Write may change in the current stage, what the
written text may contain, and which shell commands are refused.

State (.claude/gh/workflow/state.md): the stage is the single word in `.claude/phase`, the active
OpenSpec change is the single word in `.claude/change`. Both are changed only by the main
agent through the shell. Paths outside the project directory (scratchpad, memory) are not
governed. Blocking = exit code 2 + reason on stderr.

Patterns are fnmatch globs relative to the project root; `*` also matches `/`. `{c}` stands
for the active change directory `openspec/changes/<change>`. The stack's own paths (code,
build files, tests, autotests, load tests, security tests) come from `.claude/gh/paths.ini`, filled when the
skeleton is built (`design:skeleton`), so the guard works for any language. A path matching a
test group belongs to that group only: it is writable in the group's stage even when it also
matches `code`.

Stages that set the project up — `init` (the first /gh-shape: languages, channel, OpenSpec)
and `design:skeleton` (after the first design, before the plan review: layout, paths, commands, CI, a green skeleton) —
are the only ones that write linter, type checker and CI configuration. Once the stack is
chosen, `skeleton-builder` may build the skeleton while the rest of design is written: in
`design` its writes follow the rules of `design:skeleton` (AHEAD), except `design.md`, which
the main session is writing at the same time: a rename the skeleton's lint needs goes to
`<change>/notes/skeleton-renames.md` and the main session applies it. In `verify` the release
drafts go to `docs/release/<change>/drafts/` beside the checks.

Content rules (deterministic, on the text a write adds; .claude/ and the set-up
stages are exempt):
- no new skip/focus markers in tests (`.skip`, `.only`, `xit`, `t.Skip`, `#[ignore]`, ...);
- no new lint, type, coverage, mutation or security-scanner suppressions (`# noqa`,
  `# type: ignore`, `eslint-disable`, `biome-ignore`, `@ts-ignore`, `//nolint`,
  `# pragma: no cover`, `nosemgrep`, `gitleaks:allow`, `Stryker disable`,
  `# pragma: no mutate`, ...) outside the files listed in
  `.claude/gh/suppressions.txt` (written in design, each line citing its ADR);
- linter, formatter, type checker and CI configuration (CONFIG below + paths.ini `config`)
  changes only in the set-up stages;
- with `process.tdd_cycle = test` (the change's Quality decisions) one write in build:red adds
  at most one test;
- build, CI and test-runner files (Makefile, *.mk, package.json, pyproject.toml, CI files, ...;
  `tamper_check.build_findings`) may not ignore a failure (`|| true`, `exit 0`,
  `continue-on-error`, `set +e`; clean-up commands such as `rm -rf build || true` pass), stub a
  test script, exclude tests, lower a coverage or mutation threshold or weaken type and lint
  checks.
Visual and snapshot baselines (BASELINES below: screenshots, `.snap` files, goldens) are
recorded output, not test code: the content rules skip them, so a baseline that happens to
contain `test(` or `.only(` in rendered text is not counted as new tests or skip markers. Their
paths still belong to their test group (only the test's writer records them).
Bash: `--no-verify`, `git commit -n` and `core.hooksPath` overrides are refused. A subagent may
not run `tamper_check.py seal|base|allow` nor write the state files, the RED seal, the base or
the rulings from the shell (a best-effort match on the command; in build stages it may not
Edit/Write the rulings either). The base, the seal and RED results (`docs/build/<change>/base.txt`,
`tests.seal.json`, `red-*.json`) are never written by Edit/Write.

Waves (`build.mode = waves`): while `.claude/wave` (written by `trace_check.py waves --write
<n>`) names the active change, a subagent in build:red or build:green writes a code, build or
test file only when it belongs to a task of the wave, and only the files of the task its first
write bound it to (`agent_id`; `.claude/gh/scripts/gh_wave.py`). A wave of two or more tasks
runs in git worktrees (`.claude/worktrees/gh-wave-*`, one per task): the hook finds the main
checkout and its state from any path inside one (`gh_wave.main_root`), applies the stage rules
to the path inside the worktree (`gh_wave.locate`), lets a subagent write there only its task's
files, and refuses code, build and test writes to the main checkout while the worktrees exist.
In build:merge only `merger` writes code, build and test files (conflicts of the merge), and the
orchestrator's `gh_wave.py merge` is not compared as a shell write.

Amend window (`build:amend`, opened by `.claude/gh/scripts/gh_phase.py amend`): only the files
named in `.claude/amend` (and tasks.md, rulings) are writable; `amend done` closes it.

Shell writes (`post` mode, a PostToolUse hook on Bash): before each command the protected paths
are snapshotted (PreToolUse), after it they are compared. Reverted and reported:
- a change of `.claude/phase` that goes back into a document stage (shape, design*) or into or
  out of `build:amend`, and any change of `.claude/amend`, unless `gh_phase.py` made it (its
  `.claude/phase-log` moved during the command);
- in `build:*` and `verify`, a change of the documents (the change's proposal, design, test plan
  and specs, `api/`, ADRs, living specs and docs, `suppressions.txt`) that `decide` refuses in
  the stage before or after the command (`python3 -`, `sed -i`, heredocs, ...);
- in a wave without worktrees, a code, build or test file of the wave's tasks that a subagent's
  command changed against the wave rule (the same `gh_wave.check_write` as for Edit/Write, with
  the hook input's `agent_id`): `echo x > <another task's file>` is put back;
- in `build:*` and `verify`, in every build mode, a stack file (code, build, tests, autotests,
  load tests, security tests) that `decide` refuses to the one running the command in the stage before or after
  it: the main session's `sed -i` on code, an implementer's edit or `rm` of a test. The stack
  files are compared by their git blobs, taken through a temporary index (`tamper_check.
  worktree_tree`), and put back from git. Not compared: without git, files git ignores, build
  and test output (GENERATED), and while another subagent runs (its own writes would look like
  this command's; `.claude/timing.json` lists the running ones).
`commands.mk`, `paths.ini` and `gh.mk` are watched like the documents. Logs and build output
are not checked after shell commands.

When the stage first moves into `build:*`, the post hook records the change's base for
`tamper_check.py` (`docs/build/<change>/base.txt`).

Fail closed: any error inside the guard (a malformed `paths.ini`, a broken script it imports)
blocks the tool call with exit code 2 and says what broke, in which file, and how the owner
unlocks. The settings add `"onFailure": "block"` for what the script cannot catch itself (a
timeout, a missing interpreter). The owner's unlock (`.claude/gh/scripts/gh_guard.py unlock
--paths <globs> --reason "<their words>"`, recorded in `.claude/guard-unlock.json`) lets the
listed paths through while the stage it was given in lasts; `--paths '*'` lets work go on while
the guard itself is broken. Only the main session runs it (a subagent's `gh_guard.py unlock|lock`
is refused), the unlock file is never written by tools, and a shell write to it that the script
did not make (`.claude/guard-log` did not move) is reverted. A stage change closes it.
"""
import configparser
import fnmatch
import json
import os
import base64
import datetime
import hashlib
import re
import subprocess
import sys
import tempfile
import time
import traceback

# ------------------------------------------------------- fail closed (stdlib only, first)

UNLOCK_FILE = ".claude/guard-unlock.json"  # gh_guard.py: the owner's unlock
GUARD_LOG = ".claude/guard-log"  # gh_guard.py: every unlock and lock, JSON lines
GUARD_SCRIPT = re.compile(r"\bgh_guard\.py\b")
GUARD_CMD = re.compile(r"\bgh_guard\.py\b[^;&|\n]*\b(unlock|lock)\b")
UNLOCK_HINT = ("python3 -I .claude/gh/scripts/gh_guard.py unlock --paths '<paths, or * while the "
               "guard is broken>' --reason \"<the owner's words>\"")
EVENT = {}  # the hook input once main() has read it


def project_dir(event):
    """The main checkout: a hook run from a wave's worktree reads the state of the checkout
    that holds it."""
    return gh_wave.main_root(os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or ".")


def active_unlock(root):
    """The owner's unlock in force (recorded in the stage that is current), or None."""
    try:
        with open(os.path.join(root, UNLOCK_FILE), encoding="utf-8") as f:
            data = json.load(f)
        with open(os.path.join(root, ".claude/phase"), encoding="utf-8") as f:
            phase = f.read().strip()
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("paths"), list):
        return None
    return data if data.get("stage") == phase else None


def unlocked(unlock, rel):
    """True when the unlock lets `rel` through (never the unlock's own files)."""
    return bool(unlock) and rel not in (UNLOCK_FILE, GUARD_LOG) and any(
        fnmatch.fnmatch(rel, str(p)) for p in unlock.get("paths") or [])


def lets_through(event):
    """While the guard is broken: the main session's own gh_guard.py command, and what an
    active unlock covers (`*` for a shell command)."""
    tool_input = event.get("tool_input") or {}
    root = project_dir(event)
    unlock = active_unlock(root)
    if event.get("tool_name") == "Bash" or sys.argv[1:] == ["post"]:
        command = str(tool_input.get("command") or "")
        if GUARD_SCRIPT.search(command) and not event.get("agent_id"):
            return True
        return bool(unlock) and "*" in (unlock.get("paths") or [])
    target = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not target:
        return False
    path = os.path.realpath(os.path.join(root, str(target)))
    if os.path.commonpath([root, path]) != root:
        return True  # outside the project: never governed
    return unlocked(unlock, os.path.relpath(path, root).replace(os.sep, "/"))


def fail_closed(exc):
    """The exit code after an error inside the guard: 0 when the owner's unlock (or the
    unlock command itself) lets the call through, else 2 with what broke, where, and how to
    unlock."""
    event = EVENT
    if not event:
        try:
            event = json.loads(sys.stdin.read() or "{}")
        except Exception:
            event = {}
    event = event if isinstance(event, dict) else {}
    try:
        if lets_through(event):
            return 0
    except Exception:
        pass
    root = project_dir(event)
    frames = traceback.extract_tb(exc.__traceback__) if exc.__traceback__ else []
    where = ""
    if frames:
        f = frames[-1]
        name = os.path.relpath(f.filename, root) if f.filename.startswith(root) else f.filename
        where = f" (at {name}:{f.lineno})"
    named = getattr(exc, "filename", None) or getattr(exc, "source", None)
    print(f"Blocked by workflow guard: the guard itself failed, so it blocks every write until "
          f"it is fixed (fail closed): {type(exc).__name__}: {exc}{where}."
          + (f" File: {named}." if named else "")
          + " Tell the owner what broke. Only the owner can let work go on meanwhile: when they "
          f"ask for it in their own words, the main session runs `{UNLOCK_HINT}`, and "
          "`python3 -I .claude/gh/scripts/gh_guard.py lock` once it is fixed. Never work "
          "around the guard.", file=sys.stderr)
    return 2


def crashed(exc_type, exc, tb):
    """sys.excepthook while the guard runs as a script: also an error while it loads."""
    if exc is None:
        exc = exc_type()
    exc.__traceback__ = exc.__traceback__ or tb
    code = 2
    try:
        code = fail_closed(exc)
    finally:
        sys.stderr.flush()
        sys.stdout.flush()
        os._exit(code)


if __name__ == "__main__":
    sys.excepthook = crashed

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "gh", "scripts"))
try:
    import gh_quality  # .claude/gh/scripts/gh_quality.py: the change's quality decisions (TDD cycle)
except ImportError:  # pragma: no cover  (a project without the workflow scripts)
    gh_quality = None
import gh_phase  # noqa: E402  (.claude/gh/scripts/gh_phase.py: stages, the amend window)
import gh_wave  # noqa: E402  (.claude/gh/scripts/gh_wave.py: the wave's task files)
try:
    import gh_timing  # .claude/gh/scripts/gh_timing.py: the subagents that run now
except ImportError:  # pragma: no cover  (an older install without it)
    gh_timing = None
try:
    import tamper_check  # .claude/gh/scripts/tamper_check.py: build-file rules, the base, git
except ImportError:  # pragma: no cover  (an older install without it)
    tamper_check = None
try:
    import gh_guard  # .claude/gh/scripts/gh_guard.py: the owner's unlock, closed on a stage change
except ImportError:  # pragma: no cover  (an older install without it)
    gh_guard = None

C = "openspec/changes/{c}"
SETUP = ("init", "design:skeleton")
PATHS_FILE = ".claude/gh/paths.ini"
SUPPRESSIONS_FILE = ".claude/gh/suppressions.txt"
GROUPS = ("code", "build", "tests", "autotests", "loadtests", "securitytests", "config")
TEST_GROUPS = ("tests", "autotests", "loadtests", "securitytests")
# Written only when the change turned them on: security tests need the owner's `yes` in the
# change's test-plan.md -> ## Security tests (gh_quality.security_tests), never a lane default.
OPT_IN = ("securitytests",)
# Linter, formatter, type checker, architecture, mutation and CI configuration: SETUP only.
CONFIG = [".golangci.*", ".eslintrc*", "eslint.config.*", ".prettierrc*", "prettier.config.*",
          "ruff.toml", ".ruff.toml", ".flake8", "mypy.ini", ".mypy.ini", ".pylintrc",
          ".coveragerc", ".importlinter", ".dependency-cruiser.*", ".go-arch-lint.*",
          "stryker.conf.*", ".pre-commit-config.yaml", ".gitlab-ci.yml", ".github/*",
          ".editorconfig", "biome.json", "detekt.yml", "checkstyle.xml",
          # JVM: Gradle's default config folders (detekt, checkstyle, PMD, SpotBugs), Android lint
          "detekt-*.yml", "config/detekt/*", "config/checkstyle/*", "config/pmd/*",
          "config/spotbugs/*", "spotbugs-exclude.xml", "lint.xml",
          # Ruby
          ".rubocop*.yml", ".standard.yml", ".simplecov", "Steepfile", "packwerk.yml",
          # .NET
          "Directory.Build.props", "Directory.Build.targets", ".globalconfig", "*.ruleset",
          "stylecop.json", "stryker-config.json",
          # PHP
          "phpstan.neon*", "psalm.xml*", "phpcs.xml*", ".phpcs.xml*", ".php-cs-fixer*",
          "phpunit.xml*", "infection.json*", "deptrac.yaml",
          # Swift, Dart, Rust
          ".swiftlint.yml", ".swiftformat", "analysis_options.yaml", "clippy.toml",
          ".clippy.toml", "rustfmt.toml", ".rustfmt.toml", "deny.toml",
          ".solhint.json", "slither.config.json"]
SKIP_MARKERS = re.compile(
    r"\.(skip|only)\s*\(|\b(xit|xdescribe|xtest|fit|fdescribe|xcontext|xspecify|xshould"
    r"|xfeature|xscenario|xgiven|xwhen|xthen)\b\s*[(\"']"
    r"|\bt\.Skip(Now|f)?\s*\("
    r"|#\[ignore\]|@pytest\.mark\.(skip|skipif|xfail)\b|\bpytest\.(skip|xfail)\s*\("
    r"|@unittest\.(skip|expectedFailure)|@(Disabled\w*|Ignore)\b|\bskip\s*=\s*True"
    # JVM (JUnit assumptions, TestNG and Kotest `enabled = false`)
    r"|\bassume(True|False|That)\s*\(|\benabled\s*=\s*false\b"
    # Ruby (RSpec, Minitest): a bare skip / pending call
    r"|^\s*(skip|pending)\b\s*(\(|[\"']|$)"
    # .NET (xUnit Skip = "...", NUnit and MSTest [Ignore], [Explicit])
    r"|\bSkip\s*=\s*[\"@$]|\[\s*(Ignore|Explicit)\b"
    # PHP (PHPUnit)
    r"|->\s*mark(TestSkipped|TestIncomplete)\s*\(|#\[(RequiresPhp|Ignore)\b"
    # Swift (XCTest, Swift Testing), Dart / Flutter
    r"|\bXCTSkip(If|Unless)?\s*\(|\.disabled\s*\(|\bskip\s*:\s*(true|[\"'])", re.M)
SUPPRESSIONS = re.compile(
    r"#\s*noqa\b|#\s*type:\s*ignore|#\s*pyright:\s*ignore|#\s*pylint:\s*disable"
    r"|eslint-disable|@ts-(ignore|nocheck|expect-error)|//\s*nolint\b|#!?\[(allow|expect)\("
    r"|@SuppressWarnings|@(file:)?Suppress\(|(istanbul|c8|v8)\s+ignore"
    # coverage.py (`no cover`, `no branch`), mutmut (`no mutate`), detect-secrets
    r"|pragma:\s*no\s*(cover|branch|mutate)\b|pragma:\s*allowlist\s+(nextline\s+)?secret"
    # JVM (ktlint, Sonar, PMD, Checkstyle, SpotBugs, Android lint, JaCoCo's @Generated)
    r"|ktlint-disable|NOSONAR|NOPMD|CHECKSTYLE[:.]?\s*OFF|@SuppressFBWarnings|@SuppressLint"
    r"|@(\w+\.)*Generated\b"
    r"|//\s*#nosec|#\s*nosec\b|NOLINT"
    # Ruby
    r"|#\s*(rubocop|standard):(disable|todo)\b|#\s*:nocov:|#\s*steep:ignore"
    # .NET
    r"|#pragma\s+warning\s+disable|\[\s*(assembly\s*:\s*)?SuppressMessage\b"
    r"|ReSharper\s+disable|\[\s*ExcludeFromCodeCoverage\b|#nullable\s+disable"
    # PHP
    r"|@phpstan-ignore|@psalm-suppress|phpcs:(ignore|disable)|@codeCoverageIgnore"
    # Swift, Dart, Solidity
    r"|swiftlint:disable|//\s*ignore(_for_file)?\s*:|slither-disable|solhint-disable"
    # Python file-level and other type checkers: Ruff / Flake8 `noqa`, mypy, Pyre, pytype
    r"|#\s*(ruff|flake8):\s*noqa\b|#\s*mypy:\s*ignore-errors|#\s*pyre-(ignore|fixme)"
    r"|#\s*pytype:\s*disable"
    # JavaScript / TypeScript / CSS: Biome, Deno lint, oxlint, Stylelint
    r"|biome-ignore|deno-lint-ignore|oxlint-disable|stylelint-disable"
    # Go staticcheck, ShellCheck, Hadolint
    r"|//\s*lint:(file-)?ignore\b|#\s*shellcheck\s+disable=|#\s*hadolint\s+ignore="
    # security scanners: Semgrep, CodeQL (and its LGTM form), gitleaks, TruffleHog,
    # Checkov, tfsec, Trivy
    r"|\bnosem(grep)?\b|\blgtm\s*\[|\bcodeql\s*\[|gitleaks:allow|trufflehog:ignore"
    r"|checkov:skip=|tfsec:ignore|trivy:ignore"
    # mutation testing: Stryker (JS, .NET, Scala), cargo-mutants, Infection
    r"|[Ss]tryker\s+disable\b|#\[mutants::skip\]|@infection-ignore-all")
TEST_DEFS = re.compile(
    r"^\s*(async\s+)?def\s+test\w*\b|^\s*(it|test|specify|testWidgets|should)\s*\(?\s*['\"`]"
    # Kotest StringSpec: a bare "name" { ... }
    r"|^\s*\"[^\"\n]+\"\s*\{"
    # Go: top-level func TestX; Swift XCTest: an indented method func testX
    r"|^\s*func\s+Test\w*\s*\(|^[ \t]+func\s+test\w*\s*\(|^\s*(public\s+)?function\s+test\w*\s*\("
    r"|@(Test|ParameterizedTest|RepeatedTest|TestFactory|TestTemplate)\b|#\[(tokio::)?test\]|#\[Test\]|^\s*@pytest\.mark\.parametrize"
    r"|\[\s*(Fact|Theory|Test|TestMethod)\s*[\](]", re.M)
# Shell commands a subagent may not run: the tamper check's owner-side commands, and writes to
# the workflow's state, the RED seal and the rulings (the orchestrator's, through the shell).
SUBAGENT_REFUSED = re.compile(
    r"tamper_check\.py\b[^;&|\n]*\b(allow|seal|base)\b"
    r"|gh_wave\.py\b[^;&|\n]*\b(wait|answered)\b|gh_timing\.py\b[^;&|\n]*\bstopped\b"
    r"|(>|\btee\b|\bcp\b|\bmv\b|\bsed\s+-i|\brm\b|\btruncate\b|\bln\b)[^;&|\n]*"
    r"(\.claude/(phase|change|test-fix|amend|wave|waiting|fix-round|guard-unlock|guard-log)\b"
    r"|tests\.seal\.json|/base\.txt"
    r"|/red-[^/\s]*\.json|notes/rulings\.md)")
NO_VERIFY = re.compile(r"--no-verify\b|\bgit\b[^;&|\n]*\bcommit\b[^;&|\n]*\s-[a-zA-Z]*n[a-zA-Z]*\b"
                       r"|core\.hooksPath|\bHUSKY=0\b|\bSKIP=\S")
# The stage that owns each test group: only it may write files of the group.
# Autotests and load tests first: they may also match a broad `tests` glob such as *_test.go.
TEST_OWNER = {"autotests": "build:e2e", "loadtests": "build:e2e", "securitytests": "build:e2e",
              "tests": "build:red"}
# Visual regression and snapshot baselines (Playwright, Jest/Vitest, Storybook tools,
# swift-snapshot-testing, Paparazzi/Roborazzi, Flutter goldens). Exempt from content rules only.
BASELINES = ["*__screenshots__/*", "*-snapshots/*", "*__snapshots__/*", "*__Snapshots__/*",
             "*.snap", "goldens/*", "*/goldens/*", "*/snapshots/*.png"]
REPORTS = ["docs/build/{change}/*"]
LIVING = ["openspec/architecture.md", "openspec/security-model.md", "openspec/adr/*"]

# Workflow paths per stage; the stack groups each stage may write are in STACK below.
ALLOWED = {
    # First /gh-shape in a repository: owner settings, OpenSpec config and schema.
    "init": [".claude/gh/PROJECT.md", ".gitignore", "openspec/config.yaml", "openspec/schemas/*"],
    "idle": [],
    "shape": [f"{C}/proposal.md", f"{C}/acceptance.md", f"{C}/specs/*", f"{C}/notes/*",
              f"{C}/.openspec.yaml", "openspec/glossary.md"],
    # Part 1, architecture (shown at the plan review): model, interfaces, schema, contract,
    # stack, ADRs; after the plan review, the optional contract and domain review's document.
    "design": [f"{C}/design.md", f"{C}/contract-review.md", f"{C}/notes/*", *LIVING, "api/*", "openspec/glossary.md",
               ".claude/gh/PROJECT.md", SUPPRESSIONS_FILE],
    # Once, after the first design: the approved stack becomes a green skeleton.
    # design.md: names the skeleton's lint check of the design renamed (rulings).
    "design:skeleton": [".claude/gh/PROJECT.md", "README.md", ".gitignore", ".github/*", *LIVING,
                        f"{C}/design.md",
                        "Makefile", ".claude/gh/gh.mk", ".claude/gh/*", "docs/build/skeleton/*"],
    # Part 2, the plan: test plan with the quality decisions, tasks, and review.md, the plan
    # review's one document assembled from the sources.
    "design:plan": [f"{C}/test-plan.md", f"{C}/plan.md", f"{C}/review.md", f"{C}/notes/*"],
    "build:scaffold": REPORTS,
    "build:red": REPORTS,
    "build:green": REPORTS,
    # Review and security run side by side in build:review (both write reports only).
    # The wave's branches merged (gh_wave.py merge); merger resolves what git could not.
    gh_wave.MERGE_STAGE: REPORTS,
    "build:review": REPORTS,
    "build:e2e": REPORTS,
    # The amend window: only the files gh_phase.py opened (.claude/amend).
    gh_phase.AMEND_STAGE: [],
    # The verify report; beside the checks, the release drafts (README, CHANGELOG, pr.md, the
    # living-doc merges) that /gh-release uses on PASS.
    "verify": ["docs/verify/{change}/*", "docs/release/{change}/drafts/*"],
    # README/CHANGELOG, merging the design delta into the living docs, release notes.
    "release": ["README.md", "CHANGELOG.md", "openspec/architecture.md",
                "openspec/security-model.md", ".gitignore", "docs/release/{change}/*"],
}
STACK = {
    "design:skeleton": GROUPS,
    "build:scaffold": ("code", "build"),
    "build:red": ("tests",),
    "build:green": ("code", "build"),
    gh_wave.MERGE_STAGE: ("code", "build", "tests"),
    "build:e2e": ("autotests", "loadtests", "securitytests"),
}
# Who writes each stack group in build:* stages (rule 11): the hook input names the subagent in
# `agent_type`; the main session has none.
AGENT_GROUPS = {"domain-scaffolder": ("code", "build"), "implementer": ("code", "build"),
                "test-writer": ("tests",), "autotest-writer": ("autotests",),
                "loadtest-writer": ("loadtests",), "securitytest-writer": ("securitytests",),
                "merger": ("code", "build", "tests")}
# Subagents that write only in one stage.
AGENT_STAGES = {"merger": gh_wave.MERGE_STAGE}
# The subagents that write a document stage's files for the main session (rule 11: it briefs
# them with paths and reads back a short summary, so its own context stays small). The main
# session may still write them itself (the fallback); any other subagent is refused.
STAGE_WRITERS = {"design:skeleton": ("skeleton-builder",), "design:plan": ("planner",),
                 gh_wave.MERGE_STAGE: ("merger",)}
# A subagent that does a later stage's work ahead of it (rule 9): once the stack is chosen,
# skeleton-builder builds the skeleton while the rest of design is written, so in `design` it
# writes what `design:skeleton` allows (and only it, not the main session).
AHEAD = {("design", "skeleton-builder"): "design:skeleton"}
# Built ahead, the main session writes design.md at the same time, so the subagent may not
# (two writers lose each other's edits): it reports a rename in this note instead.
AHEAD_DENIED = [f"{C}/design.md"]
AHEAD_NOTES = [f"{C}/notes/skeleton-renames.md"]
# A test the implementer proved defective, one path per line, written through the shell by the
# orchestrator: test-writer may fix it in build:green without going back to build:red.
TEST_FIX_FILE = ".claude/test-fix"
# Writable in every stage while a change is active: the orchestrator keeps progress current.
ALWAYS_ALLOWED = [f"{C}/tasks.md", f"{C}/notes/rulings.md"]
# /gh-explain writes its explanations here in any stage, with or without a change.
EXPLAIN = ["docs/explain/*"]
# Never writable by Edit/Write. State files change through the shell; .claude/gh/vendor/ only by
# re-vendoring; the living specs and the archive change only through `openspec archive`.
ALWAYS_BLOCKED = [".claude/phase", ".claude/change", ".claude/fix-round", TEST_FIX_FILE,
                  ".claude/timing.json", ".claude/done-gate.json", ".claude/done-gate.lock",
                  gh_phase.AMEND_FILE, gh_phase.LOG_FILE, UNLOCK_FILE, GUARD_LOG,
                  ".claude/protected-interfaces.txt", ".claude/readonly-files.txt",
                  gh_wave.WAVE_FILE, gh_wave.AGENTS_FILE, gh_wave.WAIT_FILE,
                  ".claude/gh/vendor/*", "openspec/specs/*", "openspec/changes/archive/*",
                  # tamper_check.py: the base of the change, the RED seal and RED results
                  "docs/build/*/base.txt", "docs/build/*/tests.seal.json", "docs/build/*/red-*.json"]
# Rulings accept findings (also of the tamper check): in build stages only the orchestrator.
RULINGS = [f"{C}/notes/rulings.md"]
CONTRACT = ["api/*"]
# The chore lane (/gh-chore: a dependency, CI, a linter, docs): in build:green the implementer
# may also change the linter, CI and build configuration and the project's docs. Never the
# workflow's own files, the change's documents, the contract or the reports.
CHORE_FILES = ["*.md", "docs/*"]
CHORE_DENIED = [".claude/*", "openspec/*", "api/*", ".agents/*", "docs/build/*", "docs/verify/*",
                "docs/release/*", "docs/explain/*"]
CHORE_WRITER = "implementer"
CHANGE_NAME = re.compile(r"^[a-z0-9][a-z0-9-]*$")


def expand(patterns, change):
    """Fill in the active change; drop change-specific patterns when there is none."""
    out = []
    for p in patterns:
        if "{c}" in p or "{change}" in p:
            if change:
                out.append(p.replace("{c}", change).replace("{change}", change))
        else:
            out.append(p)
    return out


def matches(path, patterns):
    return any(fnmatch.fnmatch(path, p) for p in patterns)


def group_of(rel, paths):
    """The stack group of `rel`; test groups first, since a test glob may sit inside code."""
    for group in (*TEST_OWNER, *(g for g in GROUPS if g not in TEST_OWNER)):
        if matches(rel, paths.get(group, [])):
            return group
    return None


# Black-box writers draft ahead (lookahead): from the specs and the contract only, in any build
# stage once their stage is approved, so build:e2e finishes and runs them instead of starting.
DRAFT_WRITERS = {"autotests": "autotest-writer", "loadtests": "loadtest-writer",
                 "securitytests": "securitytest-writer"}
DRAFT_STAGES = {"autotests": "stages.autotests", "loadtests": "stages.load"}


def acting_stage(phase, agent):
    """The stage whose rules a write follows: `phase`, or the later stage a subagent works
    ahead in (AHEAD)."""
    if agent:
        return AHEAD.get((phase, agent.rsplit(":", 1)[-1]), phase)
    return phase


def decide(rel, phase, change, protected=(), readonly=(), paths=None, agent=None, test_fix=(),
           drafts=(), window=(), chore=False):
    """Return None if `rel` may be written in `phase`, else the reason it may not.

    `paths` maps each group of GROUPS to its globs (from paths.ini); missing groups are empty.
    `agent` is the hook input's `agent_type` ("" for the main session); None skips the check.
    `test_fix` lists the tests test-writer may fix in build:green; `drafts` the black-box groups
    whose stage is approved, which their writer may draft in any build stage (an OPT_IN group
    not in it is written by no one); `window` the
    files an open amend window (`build:amend`) lets the orchestrator write; `chore` is True in a
    chore change (CHORE_FILES and the configuration writable in build:green).
    """
    paths = paths or {}
    if phase not in ALLOWED:
        return f"unknown stage '{phase}' in .claude/phase."
    ahead = acting_stage(phase, agent) != phase
    phase = acting_stage(phase, agent)
    if change and not CHANGE_NAME.match(change):
        return f"invalid change name '{change}' in .claude/change (kebab-case only)."
    if matches(rel, ALWAYS_BLOCKED + list(readonly)):
        return (f"{rel} is never edited by tools: state files change through the shell, "
                ".claude/gh/vendor/ by re-vendoring, openspec/specs/ and the archive by `openspec archive`.")
    if ahead and matches(rel, expand(AHEAD_DENIED, change)):
        return (f"{rel} is being written by the main session while the skeleton is built ahead; "
                f"report the rename in {expand(AHEAD_NOTES, change)[0] if change else 'notes/skeleton-renames.md'} "
                "(old name -> new name, the lint rule) and the main session applies it.")
    if ahead and matches(rel, expand(AHEAD_NOTES, change)):
        return None
    if agent and phase.startswith("build:") and matches(rel, expand(RULINGS, change)):
        return (f"{rel}: in build stages rulings are written by the orchestrator only; report "
                "the call in your summary.")
    if matches(rel, expand(ALWAYS_ALLOWED, change)) or matches(rel, EXPLAIN):
        return None
    if agent and AGENT_STAGES.get(agent.rsplit(":", 1)[-1], phase) != phase:
        name = agent.rsplit(":", 1)[-1]
        return f"{name} writes only in stage {AGENT_STAGES[name]}, not in {phase}."
    if agent and phase in STAGE_WRITERS:
        name = agent.rsplit(":", 1)[-1]
        if name not in STAGE_WRITERS[phase]:
            return (f"in {phase} only {' or '.join(STAGE_WRITERS[phase])} (or the main session) "
                    f"writes the stage's files, not {name}.")
    if phase == gh_phase.AMEND_STAGE:
        if rel in window:
            return None
        return (f"the amend window is open for {', '.join(window) or 'nothing'} only, not {rel}; "
                "close it with `gh_phase.py amend done`, or open one for this file.")
    if (chore and phase == "build:green" and not matches(rel, CHORE_DENIED)
            and matches(rel, CONFIG + paths.get("config", []) + CHORE_FILES)):
        name = (agent or "").rsplit(":", 1)[-1]
        if agent is None or name == CHORE_WRITER:
            return None
        return (f"{rel}: in a chore the implementer changes the configuration and the docs, "
                f"not {name or 'the main session'}: brief it with the task (rule 11).")
    if matches(rel, CONFIG + paths.get("config", [])) and phase not in SETUP:
        return (f"{rel} configures the linter, formatter, type checker or CI; it changes only "
                "when the project is set up (init, design:skeleton), with the owner (fix the "
                "code, not the check).")
    if matches(rel, CONTRACT) and phase != "design":
        return f"{rel} is the API contract; it changes only in the design stage."
    group = group_of(rel, paths)
    if agent is not None and phase.startswith("build:") and group:
        name = agent.rsplit(":", 1)[-1]
        if not name:
            return (f"{rel} is {group} ({PATHS_FILE}); in build stages the orchestrator writes no "
                    "code, tests or build files (rule 11): brief the step's subagent, even for "
                    "one line. (A subagent that sees this: this Claude Code does not report "
                    "`agent_type` to hooks; update Claude Code.)")
        if group not in AGENT_GROUPS.get(name, ()):
            owners = [a for a, gs in AGENT_GROUPS.items() if group in gs]
            return (f"{rel} is {group} ({PATHS_FILE}); only {' or '.join(owners)} writes it, "
                    f"not {name}.")
    if (phase == "build:green" and group == "tests" and test_fix
            and matches(rel, list(test_fix))):
        return None
    if phase == "build:green" and matches(rel, list(protected)):
        return (f"{rel} is a protected interface; the implementer may not change it. "
                "An interface change goes back to design with the owner (T14).")
    for group, owner in TEST_OWNER.items():
        if matches(rel, paths.get(group, [])):
            if group in OPT_IN and group not in drafts:
                return (f"{rel} belongs to {group} ({PATHS_FILE}); the change has not turned "
                        "them on: its test-plan.md ## Security tests needs the owner's "
                        "`Decision: yes` from the plan review.")
            if phase in (owner, "design:skeleton"):
                return None
            if (phase == gh_wave.MERGE_STAGE and group == "tests" and agent
                    and agent.rsplit(":", 1)[-1] == "merger"):
                return None  # both sides of a test file, taken whole (merged() checks it)
            if (group in drafts and phase.startswith("build:") and agent
                    and agent.rsplit(":", 1)[-1] == DRAFT_WRITERS.get(group)):
                return None
            return (f"{rel} belongs to {group} ({PATHS_FILE}); only stage {owner} writes it "
                    "(test immutability: a wrong test goes back to its writer).")
    allowed = expand(ALLOWED[phase], change)
    if phase in SETUP:
        allowed = allowed + CONFIG
    for group in STACK.get(phase, ()):
        allowed = allowed + paths.get(group, [])
    if not matches(rel, allowed):
        if STACK.get(phase) and not any(paths.get(g) for g in STACK[phase]):
            return (f"no {'/'.join(STACK[phase])} paths in {PATHS_FILE}; they are filled "
                    "when the skeleton is built (design:skeleton, after the first design).")
        if rel.startswith("openspec/changes/") and change:
            return f"only the active change ({change}) may be edited, and only its stage files."
        return f"stage '{phase}' may write only {allowed or 'nothing'}, not {rel}."
    return None


def count(pattern, text):
    return len(pattern.findall(text or ""))


def check_content(rel, phase, old, new, paths=None, suppressible=(), tdd_cycle="task"):
    """Return None if the text a write adds (`new` over `old`) is allowed, else the reason.

    Counting occurrences in `new` against `old` judges only what the write adds: an edit near
    an existing, approved suppression passes.
    """
    paths = paths or {}
    if phase in SETUP or rel.startswith(".claude/") or matches(rel, BASELINES):
        return None
    is_test = any(matches(rel, paths.get(g, [])) for g in TEST_GROUPS)
    if is_test and count(SKIP_MARKERS, new) > count(SKIP_MARKERS, old):
        return (f"{rel}: a skipped or focused test (.skip/.only/xit/t.Skip/#[ignore]/skip "
                "markers). Every test of the plan runs; a test that cannot pass yet is a "
                "finding for the owner, not a skip.")
    if tamper_check is not None and tamper_check.is_build_file(rel):
        found = tamper_check.build_findings(rel, old or "", new or "")
        if found:
            rule, line = found[0]
            return (f"{rel}: {rule} ({line or 'see the change'}). A build, CI or test-runner file "
                    "may not ignore a failure (`|| true`, `exit 0`, `continue-on-error`, `set "
                    "+e`), stub a test script, exclude tests, lower a coverage or mutation "
                    "threshold or weaken type and lint checks; fix the code, not the check. "
                    "Clean-up commands (`rm -rf build || true`) are fine.")
    if (count(SUPPRESSIONS, new) > count(SUPPRESSIONS, old)
            and not matches(rel, list(suppressible))):
        return (f"{rel}: a new lint, type, coverage, mutation or security-scanner suppression "
                "(noqa, type: ignore, eslint-disable, biome-ignore, ts-ignore, nolint, no cover, "
                "nosemgrep, gitleaks:allow, Stryker disable, no mutate, ...). Fix the code; an "
                f"unavoidable one needs an ADR and a line in {SUPPRESSIONS_FILE} (design).")
    if (phase == "build:green" and is_test
            and count(TEST_DEFS, new) != count(TEST_DEFS, old)):
        return (f"{rel}: a test fix in build:green adds or removes tests; it repairs the "
                f"defect in the test {TEST_FIX_FILE} names and nothing else.")
    if (tdd_cycle == "test" and phase == "build:red" and is_test
            and count(TEST_DEFS, new) - count(TEST_DEFS, old) > 1):
        return (f"{rel}: this write adds {count(TEST_DEFS, new) - count(TEST_DEFS, old)} tests; "
                "the change's TDD cycle is `test`: one test RED, then GREEN, then the next.")
    return None


def check_command(command, agent=""):
    """Return None if the shell command is allowed, else the reason. `agent`: the subagent
    running it ("" for the main session)."""
    if NO_VERIFY.search(command or ""):
        return ("the command skips git hooks (--no-verify, commit -n, core.hooksPath, HUSKY=0, "
                "SKIP=). The hooks are the project's checks; fix what they report.")
    if agent and GUARD_CMD.search(command or ""):
        return ("only the owner unlocks or locks the guard, through the main session; a "
                "subagent reports what the guard refused to the orchestrator.")
    if agent and SUBAGENT_REFUSED.search(command or ""):
        return ("a subagent does not seal tests, record the base, accept tamper findings or "
                "write the workflow's state files and rulings; report it to the orchestrator.")
    return None


def written_text(tool, tool_input, path):
    """(old, new) text of a write: what the target holds now and what the write puts there."""
    if tool == "Edit":
        return tool_input.get("old_string") or "", tool_input.get("new_string") or ""
    if tool == "MultiEdit":
        edits = tool_input.get("edits") or []
        return ("\n".join(e.get("old_string") or "" for e in edits),
                "\n".join(e.get("new_string") or "" for e in edits))
    if tool == "NotebookEdit":
        return "", tool_input.get("new_source") or ""
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            old = f.read()
    except (FileNotFoundError, IsADirectoryError):
        old = ""
    return old, tool_input.get("content") or ""


def read_word(root, name):
    try:
        with open(os.path.join(root, name), encoding="utf-8") as f:
            return f.read().strip()
    except FileNotFoundError:
        return None


def read_patterns(root, name):
    try:
        with open(os.path.join(root, name), encoding="utf-8") as f:
            lines = (line.split("#", 1)[0].strip() for line in f)
            return [line for line in lines if line]
    except FileNotFoundError:
        return []


def read_paths(root):
    """Globs per group from paths.ini; a missing file means no stack paths yet."""
    parser = configparser.ConfigParser(interpolation=None)
    try:
        with open(os.path.join(root, PATHS_FILE), encoding="utf-8") as f:
            parser.read_file(f)
    except FileNotFoundError:
        return {}
    except configparser.Error as e:  # fail closed, naming the file
        raise ValueError(f"{PATHS_FILE} does not parse ({' '.join(str(e).split())})") from e
    section = parser["paths"] if parser.has_section("paths") else {}
    return {g: (section.get(g) or "").split() for g in GROUPS}


def block(reason):
    print(f"Blocked by workflow guard: {reason} If this blocks needed work, stop and tell "
          "the owner; never work around the guard.", file=sys.stderr)
    sys.exit(2)


def quality(root, change):
    """The change's quality values; {} when they cannot be read (gate-plan reports that)."""
    if gh_quality is None:
        return {}
    try:
        return gh_quality.effective(root, change)[0]
    except Exception:
        return {}


def chore_change(root, change):
    """True when the change's lane is chore (gh_quality); False when it cannot be read."""
    if gh_quality is None or not change:
        return False
    try:
        return gh_quality.chore_change(root, change)
    except Exception:
        return False


def tdd_cycle(root, change):
    """The change's TDD cycle; `task` when it cannot be read."""
    return quality(root, change).get("process.tdd_cycle", "task")


def approved_drafts(root, change):
    values = quality(root, change)
    found = tuple(g for g, key in DRAFT_STAGES.items() if values.get(key) == "yes")
    try:
        on = gh_quality is not None and gh_quality.security_tests_on(root, change)
    except Exception:
        on = False
    return found + (("securitytests",) if on else ())


def subagent(event):
    """The subagent a tool call runs in, "" for the main session (even one started with --agent,
    which also reports `agent_type`: only a subagent has an `agent_id`)."""
    return (event.get("agent_type") or "") if event.get("agent_id") else ""


# ------------------------------------------------------------- shell writes (post mode)

# Documents a shell command may not change in build:* and verify unless `decide` lets the stage
# (or the amend window) write them; with them the workflow's commands and stack paths. The stack
# files (code, build, tests) are compared through git (STACK_WATCHED).
DOCS = [f"{C}/proposal.md", f"{C}/design.md", f"{C}/test-plan.md", f"{C}/acceptance.md",
        f"{C}/plan.md", f"{C}/specs/*", "api/*", "openspec/adr/*", "openspec/specs/*",
        "openspec/architecture.md", "openspec/security-model.md", "openspec/glossary.md",
        SUPPRESSIONS_FILE, ".claude/gh/commands.mk", PATHS_FILE, ".claude/gh/gh.mk"]
DOC_DIRS = [C, "api", "openspec/adr", "openspec/specs"]
STATE = [gh_phase.PHASE_FILE, gh_phase.AMEND_FILE, UNLOCK_FILE]
WATCHED_STAGES = ("build:", "verify")
MAX_SAVED = 1 << 20  # bigger files are compared by hash only and cannot be restored
STACK_WATCHED = ("code", "build", "tests", "autotests", "loadtests", "securitytests")
# Output of builds and test runs that may sit inside a stack glob when .gitignore misses it.
GENERATED = ["*.pyc", "__pycache__/*", "*/__pycache__/*", ".pytest_cache/*", "*/.pytest_cache/*",
             "node_modules/*", "*/node_modules/*", "*.class", "*.o", ".coverage*", "*/.coverage*",
             "coverage/*", "htmlcov/*", "lcov.info", "*.lcov", "test-results/*",
             "*/test-results/*", "playwright-report/*", "*/playwright-report/*",
             "allure-results/*", "*/allure-results/*", "mutants/*", ".mutmut-cache",
             ".stryker-tmp/*", "*/.stryker-tmp/*", "dist/*", "build/*", "target/*", "*.log"]


# Folders never walked for a wave's globs (dependencies, VCS, caches).
WAVE_SKIP_DIRS = {".git", ".claude", "node_modules", ".venv", "venv", "__pycache__", ".tox",
                  ".mypy_cache", ".pytest_cache", ".gradle", ".idea"}


def wave_files(root, change):
    """Existing files of the wave's tasks, while `.claude/wave` names the active change, the
    stage is build:red or build:green and the wave runs in the main checkout (else an empty
    set; a worktree's shell writes are checked when `gh_wave.py merge` commits it)."""
    wave = gh_wave.read_wave(root)
    if (not change or not wave or wave.get("change") != change or wave.get("trees")
            or (read_word(root, gh_phase.PHASE_FILE) or "") not in gh_wave.WAVE_STAGES):
        return set()
    patterns = [str(p).strip() for files in wave["tasks"].values() for p in (files or [])]
    patterns = [p for p in patterns if p]
    tops = set()
    for p in patterns:
        cut = min([i for i in (p.find(c) for c in "*?[") if i >= 0] or [len(p)])
        tops.add(p.rstrip("/") if cut == len(p) else os.path.dirname(p[:cut]))
    out = set()
    for top in tops:
        full = os.path.normpath(os.path.join(root, top))
        if os.path.commonpath([root, full]) != root:
            continue
        if os.path.isfile(full):
            out.add(os.path.relpath(full, root))
            continue
        for dirpath, dirnames, filenames in os.walk(full):
            dirnames[:] = [d for d in dirnames if d not in WAVE_SKIP_DIRS]
            for name in filenames:
                out.add(os.path.relpath(os.path.join(dirpath, name), root))
    return {rel for rel in out if any(gh_wave.covers(p, rel) for p in patterns)}


def watched(root, change):
    """Relative paths of the files the shell check compares: state files, and the documents
    (a subagent's command adds the files of the running wave, `wave_files`)."""
    out = set(STATE)
    docs = expand(DOCS, change)
    for top in expand(DOC_DIRS, change):
        for dirpath, dirnames, filenames in os.walk(os.path.join(root, top)):
            dirnames[:] = [d for d in dirnames if d != "notes"]
            for name in filenames:
                rel = os.path.relpath(os.path.join(dirpath, name), root)
                if matches(rel, docs):
                    out.add(rel)
    out.update(p for p in docs if "*" not in p and os.path.isfile(os.path.join(root, p)))
    return out


def stack_state(root, paths):
    """{path: [mode, blob]} of the stack files (code, build, tests, autotests, load tests) as
    they are now, through a temporary git index; None without git or stack paths."""
    if (tamper_check is None or not any(paths.get(g) for g in STACK_WATCHED)
            or not tamper_check.is_git(root)):
        return None
    try:
        _, files = tamper_check.worktree_tree(root)
    except Exception:
        return None
    return {rel: list(v) for rel, v in files.items()
            if group_of(rel, paths) in STACK_WATCHED and not matches(rel, GENERATED)}


def others_running(root, agent_id=""):
    """Subagents other than `agent_id` that run now (gh_timing's running list): their own writes
    land in the middle of this command, so its stack files are not compared."""
    if gh_timing is None:
        return False
    agents = gh_timing.read_state(root).get("agents")
    if not isinstance(agents, dict):
        return False
    stale = time.time() - 6 * 3600  # an entry a crashed subagent never closed
    for a, info in agents.items():
        try:
            start = datetime.datetime.fromisoformat(str((info or {}).get("start"))).timestamp()
        except (TypeError, ValueError, AttributeError):
            start = time.time()
        if a != agent_id and start > stale:
            return True
    return False


def restore_blob(root, rel, mode, blob):
    """Write a file back from git's object database; False if it cannot be read."""
    try:
        data = subprocess.run(["git", "cat-file", "--filters", f"--path={rel}", blob], cwd=root,
                              capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return False
    full = os.path.join(root, rel)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    if os.path.islink(full):
        os.remove(full)
    with open(full, "wb") as f:
        f.write(data)
    if mode == "100755":
        os.chmod(full, 0o755)
    return True


def file_state(root, rel):
    try:
        with open(os.path.join(root, rel), "rb") as f:
            data = f.read()
    except (FileNotFoundError, IsADirectoryError, NotADirectoryError):
        return None
    return {"sha": hashlib.sha256(data).hexdigest(),
            "data": base64.b64encode(data).decode() if len(data) <= MAX_SAVED else None}


# The orchestrator's merge of a wave (build:merge): git writes the stack files, not the session.
WAVE_MERGE = re.compile(r"\bgh_wave\.py\b[^;&|\n]*\bmerge\b")


def take_snapshot(root, agent="", agent_id="", command=""):
    """The state a shell command is checked against; `agent` (the subagent running it, "" for
    the main session) adds the wave's files. In build and verify, while no other subagent runs,
    the stack files too (`stack`), except for the orchestrator's `gh_wave.py merge` in
    build:merge."""
    change = read_word(root, ".claude/change") or ""
    change = change if CHANGE_NAME.match(change) else ""
    window = gh_phase.read_window(root) or {}
    wave = sorted(wave_files(root, change or None)) if agent else None
    files = watched(root, change or None) | set(wave or [])
    phase = read_word(root, gh_phase.PHASE_FILE) or ""
    stack = None
    merging = (phase == gh_wave.MERGE_STAGE and not agent
               and WAVE_MERGE.search(str(command or "")))
    if phase.startswith(WATCHED_STAGES) and not merging and not others_running(root, agent_id):
        stack = stack_state(root, read_paths(root))
    return {"phase": phase, "change": change,
            "log": len(gh_phase.read_log(root)), "guard_log": guard_log_size(root), "window": window.get("files") or [],
            "wave": wave, "files": {rel: file_state(root, rel) for rel in files}, "stack": stack}


def guard_log_size(root):
    try:
        return os.path.getsize(os.path.join(root, GUARD_LOG))
    except OSError:
        return 0


def snapshot_path(root, event):
    key = re.sub(r"[^A-Za-z0-9_-]", "_", str(event.get("tool_use_id") or "bash"))[:80]
    folder = os.path.join(tempfile.gettempdir(), "gh-guard")
    name = hashlib.sha256(root.encode()).hexdigest()[:16] + "-" + key + ".json"
    return folder, os.path.join(folder, name)


def save_snapshot(root, event):
    folder, path = snapshot_path(root, event)
    try:
        os.makedirs(folder, exist_ok=True)
        for old in os.listdir(folder):  # left over when another hook blocked the command
            full = os.path.join(folder, old)
            if time.time() - os.path.getmtime(full) > 86400:
                os.remove(full)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(take_snapshot(root, subagent(event), str(event.get("agent_id") or ""),
                                    (event.get("tool_input") or {}).get("command") or ""), f)
    except OSError:
        pass  # no snapshot, no check: the Edit/Write guard still holds


def load_snapshot(root, event):
    _, path = snapshot_path(root, event)
    try:
        with open(path, encoding="utf-8") as f:
            snap = json.load(f)
        os.remove(path)
        return snap
    except (OSError, ValueError):
        return None


def check_shell_writes(root, snap, agent="", agent_id="", reasons=None):
    """Paths a shell command changed against the rules, given the snapshot taken before it.
    `agent` / `agent_id`: the subagent that ran it (wave rule); `reasons` collects the wave
    rule's refusals by path."""
    change = snap.get("change") or None
    before = snap.get("files") or {}
    wave = set(snap.get("wave") or [])  # a subagent's command: the wave's files before and now
    if snap.get("wave") is not None:
        wave |= wave_files(root, change)
    docs = (set(before) - wave) | watched(root, change)
    now = {rel: file_state(root, rel) for rel in docs | wave}
    changed = sorted(rel for rel in now
                     if (before.get(rel) or {}).get("sha") != (now[rel] or {}).get("sha"))
    if not changed and snap.get("stack") is None:
        return []
    log = gh_phase.read_log(root)
    by_script = gh_phase.log_entries(log[snap.get("log", 0):]) if len(log) != snap.get("log") else []
    old_phase, new_phase = snap.get("phase") or "", read_word(root, gh_phase.PHASE_FILE) or ""
    bad = []
    if gh_phase.PHASE_FILE in changed:
        if not (by_script and by_script[-1].get("to") == new_phase) and (
                gh_phase.AMEND_STAGE in (old_phase, new_phase)
                or gh_phase.is_backward(old_phase, new_phase)):
            bad.append(gh_phase.PHASE_FILE)
            new_phase = old_phase
        waiting = gh_phase.contract_review_missing(root, change, old_phase, new_phase)
        if waiting and gh_phase.PHASE_FILE not in bad:
            bad.append(gh_phase.PHASE_FILE)
            if reasons is not None:
                reasons[gh_phase.PHASE_FILE] = f"{old_phase} → {new_phase}: {waiting}"
            new_phase = old_phase
    if gh_phase.AMEND_FILE in changed and not by_script:
        bad.append(gh_phase.AMEND_FILE)
    if UNLOCK_FILE in changed and guard_log_size(root) == snap.get("guard_log", 0):
        bad.append(UNLOCK_FILE)  # written by hand, not by gh_guard.py
    window = set(snap.get("window") or []) | set((gh_phase.read_window(root) or {}).get("files") or [])
    for entry in by_script:
        window.update(entry.get("files") or [])
    stages = [p for p in (old_phase, new_phase) if p.startswith(WATCHED_STAGES)]
    chore = chore_change(root, change) if change and CHANGE_NAME.match(change) else False
    for rel in changed:
        if rel in STATE or rel not in docs or not stages:  # wave files: the wave rule below
            continue
        if all(decide(rel, p, change, window=tuple(window), chore=chore) for p in stages):
            bad.append(rel)
    stack = snap.get("stack")
    if stack is not None and stages and not others_running(root, agent_id):
        paths = read_paths(root)
        now_stack = stack_state(root, paths) or {}
        test_fix = tuple(read_patterns(root, TEST_FIX_FILE))
        args = (read_patterns(root, ".claude/protected-interfaces.txt"),
                read_patterns(root, ".claude/readonly-files.txt"), paths, agent, test_fix,
                approved_drafts(root, change), tuple(window))
        for rel in sorted(set(stack) | set(now_stack)):
            if stack.get(rel) == now_stack.get(rel) or rel in bad:
                continue
            refusals = [decide(rel, p, change, *args, chore=chore) for p in stages]
            if all(refusals):
                bad.append(rel)
                if reasons is not None:
                    reasons[rel] = refusals[0]
    wave_changed = [rel for rel in changed if rel in wave and rel not in bad]
    if wave_changed and agent and change:
        paths = read_paths(root)
        test_fix = list(read_patterns(root, TEST_FIX_FILE))
        phase = acting_stage(old_phase, agent)
        for rel in wave_changed:
            if matches(rel, test_fix):
                continue
            reason = gh_wave.check_write(root, rel, change, phase, group_of(rel, paths), agent,
                                         agent_id)
            if reason:
                bad.append(rel)
                if reasons is not None:
                    reasons[rel] = reason
    unlock = active_unlock(root)  # the owner's unlock: its paths are not put back
    return [rel for rel in bad if not unlocked(unlock, rel)]


def restore(root, snap, paths):
    """Put each path back as the snapshot holds it; False for a file too big to have been saved."""
    ok = True
    files, stack = snap.get("files") or {}, snap.get("stack") or {}
    for rel in paths:
        full = os.path.join(root, rel)
        if rel not in files and rel in stack:
            ok = restore_blob(root, rel, *stack[rel]) and ok
            continue
        saved = files.get(rel)
        if saved is None:
            if os.path.isfile(full):
                os.remove(full)
        elif saved.get("data") is None:
            ok = False
        else:
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "wb") as f:
                f.write(base64.b64decode(saved["data"]))
    return ok


def record_base(root):
    """Once the stage is in build, the change's base for tamper_check.py (never fails)."""
    change = read_word(root, ".claude/change") or ""
    if (tamper_check is None or not CHANGE_NAME.match(change)
            or not (read_word(root, gh_phase.PHASE_FILE) or "").startswith("build:")
            or os.path.isfile(os.path.join(root, tamper_check.BASE_FILE.format(change=change)))):
        return
    try:
        tamper_check.record_base(root, change)
    except Exception:
        pass


def post(event):
    """PostToolUse on Bash: revert what the command changed against the rules, and say so;
    then, on the way into build, record the change's base."""
    root = project_dir(event)
    note = None
    if gh_guard is not None and os.path.isdir(os.path.join(root, ".claude")):
        note = gh_guard.close_if_stage_changed(root)  # an unlock ends with its stage
    snap = load_snapshot(root, event)
    if note:
        print(json.dumps({"systemMessage": note}))
    if snap is None:
        if os.path.isdir(os.path.join(root, ".claude")):
            record_base(root)
        return
    reasons = {}
    bad = check_shell_writes(root, snap, subagent(event), str(event.get("agent_id") or ""),
                             reasons)
    if not bad:
        record_base(root)
        return
    restored = restore(root, snap, bad)
    record_base(root)
    if reasons and set(reasons) == set(bad):
        print(f"Blocked by workflow guard: this shell command changed {', '.join(bad)}; "
              f"{'restored' if restored else 'restore it by hand (too big to save)'}. "
              + " ".join(dict.fromkeys(reasons.values()))
              + " Write only what your step may write; never work around the guard.",
              file=sys.stderr)
        sys.exit(2)
    print(f"Blocked by workflow guard: this shell command changed {', '.join(bad)}, which the "
          f"stage does not allow; {'restored' if restored else 'restore it by hand (too big to save)'}. "
          "A stage back to shape or design goes only through `python3 -I "
          ".claude/gh/scripts/gh_phase.py set <stage> --reason \"<the owner's words>\"`; a "
          "document in build only through `gh_phase.py amend design|spec --files ... --reason ...` "
          "(the amend window opens and closes only through gh_phase.py). Never work around the "
          "guard; if this blocks needed work, stop and tell the owner."
          + "".join(" " + r for r in reasons.values()), file=sys.stderr)
    sys.exit(2)


def main():
    event = json.load(sys.stdin)
    if not isinstance(event, dict):
        raise ValueError("the hook input is not a JSON object")
    EVENT.update(event)
    tool_input = event.get("tool_input") or {}
    if sys.argv[1:] == ["post"]:
        if event.get("tool_name") == "Bash":
            post(event)
        return
    if event.get("tool_name") == "Bash":
        reason = check_command(tool_input.get("command"), subagent(event))
        if reason:
            block(reason)
        root = project_dir(event)
        if os.path.isdir(os.path.join(root, ".claude")):
            save_snapshot(root, event)
        return
    target = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not target:
        return

    root = project_dir(event)
    path = os.path.realpath(os.path.join(root, target))
    if os.path.commonpath([root, path]) != root:
        return  # outside the project: not governed by the workflow
    # A wave's worktree: the stage rules apply to the path inside it.
    tree, rel = gh_wave.locate(root, os.path.relpath(path, root).replace(os.sep, "/"))
    if unlocked(active_unlock(root), rel.replace(os.sep, "/")):
        return  # the owner's unlock (gh_guard.py), shown at session start and on the acceptance card

    phase = read_word(root, ".claude/phase")
    if phase is None:
        block(".claude/phase is missing; run /gh-status.")
    change = read_word(root, ".claude/change") or None
    if change and not CHANGE_NAME.match(change):
        change_ok = None
    else:
        change_ok = change
    paths = read_paths(root)
    window = ()
    if phase == gh_phase.AMEND_STAGE:
        window = tuple((gh_phase.read_window(root) or {}).get("files") or ())
    test_fix = read_patterns(root, TEST_FIX_FILE)
    phase = acting_stage(phase, subagent(event))
    reason = decide(rel, phase, change,
                    read_patterns(root, ".claude/protected-interfaces.txt"),
                    read_patterns(root, ".claude/readonly-files.txt"),
                    paths, subagent(event), test_fix,
                    approved_drafts(root, change_ok), window,
                    chore=chore_change(root, change_ok))
    if reason is None and change_ok and not matches(rel, list(test_fix)):
        reason = gh_wave.check_write(root, rel, change_ok, phase, group_of(rel, paths),
                                     subagent(event), str(event.get("agent_id") or ""), tree)
    elif reason is None and tree is not None:
        reason = gh_wave.check_write(root, rel, change_ok, phase, None, subagent(event),
                                     str(event.get("agent_id") or ""), tree)
    if reason is None:
        old, new = written_text(event.get("tool_name"), tool_input, path)
        reason = check_content(rel, phase, old, new, paths,
                               read_patterns(root, SUPPRESSIONS_FILE),
                               tdd_cycle(root, change_ok))
    if reason:
        block(reason)


def run():
    """main(), failing closed: an error inside the guard blocks (exit 2) unless the owner's
    unlock lets the call through."""
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:
        sys.exit(fail_closed(e))


if __name__ == "__main__":
    run()
