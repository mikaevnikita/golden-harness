#!/usr/bin/env python3
"""Traceability checks between OpenSpec scenarios, the test plan, tasks and tests.

Scenario ID = <capability>/<requirement-slug>/<scenario-slug>, slugs are lowercase ASCII words
joined by "-". Names are English by rule; older Cyrillic names are transliterated
("Перевод отклонён" -> "perevod-otklonen") so existing specs keep working; a name that leaves no ASCII slug fails every check.
Tests are found by the globs `tests`, `autotests`, `loadtests` and `securitytests` in .claude/gh/paths.ini
(default: the directories of those names). Commands (exit 1 on a failed check):

  criteria --change C every scenario of the change's delta specs names its acceptance
                      criteria (`Criterion: AC-n`) and every criterion of acceptance.md has a
                      scenario; no unknown, duplicate or check-less criterion; a filled
                      `## Out of scope` (one line each, or `- none`) (T3, before design;
                      gate-plan)
  interview --change C
                      every `Decision:` of the shape interview log (notes/interview.md) names
                      where it landed: a criterion or check of acceptance.md (`AC-n`,
                      `AC-n.k`), a delta scenario ID, or `Not needed: <reason>`; it names no
                      unknown criterion, check or scenario; the last `Open:` of the log is
                      empty or `none`; every line of acceptance.md -> ## Assumed for you
                      gives the assumption and why (`- <assumption> — <why>`) (T3, before
                      design)
  checks --change C   every mandatory check of acceptance.md (`- [x] AC-n.k`) has a row in
                      test-plan.md -> ## Tests that names it and a delta scenario of its
                      criterion; the test plan names no unknown check (gate-plan)
  plan   --change C   every scenario of the change's delta specs has a row in test-plan.md and
                      is cited in tasks.md; test-plan.md cites no unknown scenario; every task
                      has a `Demo:` line; plan.md and tasks.md list the same tasks; every
                      task is wired into the real program: it has a `Wires:` line, or a task
                      blocked by it (directly or through others) has one (not in the bug
                      lane); the
                      Quality decisions table is complete and valid, and `## Security tests`
                      holds the owner's yes/no when the llm kit or an llm-app pack is on
                      (gh_quality.py)
  tests  --change C   every delta scenario has at least one test carrying its ID; no test
                      carries an unknown or removed ID of a known capability, or a required
                      test ID (`RT:` belongs in the plan, never in test code); every test the
                      plan names for a required test (`<path>::<test name>`) exists; every
                      row of test-plan.md -> ## Tests (a check `AC-n.k` or `tech`) names its
                      test (`<path>::<test name>`) and that test exists (G-trace)
  results --change C --junit DIR [--group G]
                      every test the plan names (the rows of ## Tests and the RT: lines; with
                      --group only those whose path is in that paths.ini group, a path in no
                      group counting as `tests`) ran and passed in the JUnit XML reports under
                      DIR: not absent, skipped, failed or errored (junit_report.py has the
                      matching rule). A row marked `CI only` (a test on the owner's real OS
                      resources) may be absent from a local report; with the CI variable set
                      it must pass like any other. No report at all fails, unless test-plan.md ->
                      ## Test results holds the owner's `- none: <reason>` (plan review): then it
                      prints NOT CHECKED and exits 0 (gate-verify, gate-autotests,
                      gate-loadtests, gate-securitytests)
  stages --change C   prints the verification stages to run (security, autotests, load),
                      space-separated, from the plan's Quality decisions table, plus
                      securitytests when its `## Security tests` says yes
  required --change C every required test ID (`RT:<pack-path>/<slug>`) of every rule pack
                      enabled in .claude/gh/PROJECT.md appears in test-plan.md: on a line that
                      names its test, `RT:<id> → <path>::<test name>` (or a table row with
                      both; a scenario ID instead of the test when that scenario's tests prove
                      it), or on a line `RT:<id> — n/a: <reason>` (the reason must not be
                      empty). The test code never carries the RT ID. The enabled
                      packs are the `@rules/<pack>.md` lines of .claude/gh/PROJECT.md -> ## Rule
                      packs (.claude/gh/rules/README.md); the IDs are read from each pack's
                      `## Required tests` section. Run by gate-plan.
  living [--change C] [--strict]
                      the same as tests, over every living spec in openspec/specs/ (not only
                      the change): every scenario has a test carrying its ID, and no test
                      carries the ID of a scenario that no longer exists. With --change, the
                      change's delta is applied first (as archive will: ADDED and MODIFIED
                      replace, REMOVED drops). Findings are warnings (WARN, exit 0) unless
                      --strict (FAIL, exit 1). Run by gate-release (gate-trace-all)
  done   --change C   every task in tasks.md is checked off (verify)
  ids    --change C   prints the delta scenario IDs, one per line
  waves  --change C [--write N | --clear [--force]]
                      builds the waves of tasks.md from each task's `blocked by:` and `Files:`
                      (the code and test paths or globs it writes): a task goes into the first
                      wave after all its blockers in which it shares no file with another task
                      (unless one names the other on a `Parallel with:` line: a small overlap
                      the merge resolves) and that holds fewer than `build.wave_width` tasks;
                      a task without `Files:` is built alone in its wave.
                      Prints one line per wave and one `overlap:` line per pair of parallel
                      tasks that share a path (plan.md and review.md show them). Fails on a
                      dependency cycle, an unknown blocker or `Parallel with:` task, and, when
                      the build mode is `waves`, on a task without `Files:` (gate-plan).
                      --write N writes wave N to `.claude/wave` and, for two or more tasks, a
                      git worktree per task (gh_wave.py); --clear removes the worktrees of
                      merged or blocked tasks and the file (--force: every worktree, its work
                      lost; only to cancel a wave). Follow-up tasks (R-, S-, FIX-) are not in waves.
                      A task that waits for the owner (`gh_wave.py wait`) and the tasks blocked
                      by it are marked `held` and left out of the wave --write writes.

  review --change C   the plan review document review.md: its sections are there, in order
                      (REVIEW_SECTIONS; the bug lane's short version: REVIEW_SECTIONS_BUG), it
                      holds no `## API contract` or `## Domain model` section (they are
                      reviewed separately, or not at all), and no source document (proposal,
                      acceptance, design, test plan, plan, tasks, delta specs) is newer than
                      it: edits go to the sources and review.md is assembled again. Passes
                      while review.md is not written yet (gate-plan runs before it is).

A bug lane change (`skip_specs: true` in its .openspec.yaml) has no acceptance.md and no
plan.md: criteria, interview and checks pass, and plan does not compare plan.md with tasks.md.

Standard library only. Paths are relative to --root (default: current directory).
"""
import argparse
import configparser
import fnmatch
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gh_quality  # noqa: E402  (stdlib-only sibling module)
import gh_wave  # noqa: E402
import junit_report  # noqa: E402

ID_RE = re.compile(r"\b([a-z0-9]+(?:-[a-z0-9]+)*/[a-z0-9]+(?:-[a-z0-9]+)*/[a-z0-9]+(?:-[a-z0-9]+)*)\b")
TEST_GROUPS = ("tests", "autotests", "loadtests", "securitytests")
DEFAULT_TEST_GLOBS = ["tests/*", "autotests/*", "loadtests/*", "securitytests/*"]
SKIP_DIRS = {".git", ".claude", "vendor", "openspec", "docs", "node_modules", "__pycache__"}
# Source files that can carry a scenario ID, for every language a profile may use.
TEXT_EXT = (".py", ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts", ".vue",
            ".svelte", ".go", ".java", ".kt", ".kts", ".scala", ".groovy", ".rb", ".cs", ".fs",
            ".php", ".swift", ".m", ".dart", ".rs", ".c", ".cc", ".cpp", ".h", ".hpp", ".ex",
            ".exs", ".erl", ".lua", ".gd", ".sol", ".vy", ".move", ".cairo", ".feature",
            ".robot", ".yaml", ".yml", ".json", ".md")
RT_RE = re.compile(r"`RT:([a-z0-9][a-z0-9/_-]*)`")
RT_TOKEN = re.compile(r"RT:[a-z0-9][a-z0-9/_-]*")
TASK_RE = re.compile(r"^\s*- \[[ xX]\]\s*(\S+)", re.M)
FOLLOW_UP = re.compile(r"^(R|S|FIX)-\d+")
# A test named in the plan: `path::name` (in backticks, the name may hold spaces) or bare.
TEST_REF = re.compile(r"`([^`\s]+?)::([^`]+)`|(?<![`\w])([\w./-]+\.\w+)::([\w.:\[\]-]+)")
NA_RE = re.compile(r"\bn/a\b")
# acceptance.md: a criterion `- **AC-3** ...` (or a heading `### AC-3 ...`), a check
# `- [x] AC-3.2 ...` ([x] = mandatory); a spec scenario names its criteria `Criterion: AC-3, AC-5`.
CRITERION_DEF = re.compile(r"^\s*(?:[-*]\s+|#{2,4}\s+)(?:\*\*)?AC-(\d+)(?:\*\*)?(?![.\d\w-])")
CHECK_DEF = re.compile(r"^\s*[-*]\s+\[([ xX])\]\s*(?:\*\*)?AC-(\d+)\.(\d+)(?![.\d])")
CRITERION_REF = re.compile(r"^\s*(?:[-*]\s+)?(?:\*\*)?Criterion(?:\*\*)?\s*:(?:\*\*)?\s*(.*)$",
                           re.I)
AC_ID = re.compile(r"\bAC-(\d+)(?![.\d])")
CHECK_ID = re.compile(r"\bAC-(\d+)\.(\d+)(?![.\d])")
# plan.md -> ## Tasks: a table row `| 1.2 | ...`, a list item `- 1.2 ...` or a heading `### 1.2 ...`.
PLAN_TASK = re.compile(r"^\s*(?:\|\s*|[-*]\s+(?:\*\*)?|#{2,4}\s+)(\d+(?:\.\d+)+)(?![.\d])")


TRANSLIT = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюя",
                    ["a", "b", "v", "g", "d", "e", "e", "zh", "z", "i", "y", "k", "l", "m", "n",
                     "o", "p", "r", "s", "t", "u", "f", "kh", "ts", "ch", "sh", "shch", "", "y",
                     "", "e", "yu", "ya"]))


def slug(text):
    text = "".join(TRANSLIT.get(ch, ch) for ch in text.lower())
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return None


def parse_spec(text, capability, bad=None, refs=None):
    """Return {section: [scenario IDs]}; section is ADDED/MODIFIED/REMOVED/RENAMED or BASE.

    Names without an ASCII slug are appended to `bad` (if given) and get no ID. With `refs`
    (a dict), every scenario ID gets the list of criteria (`AC-n`) its `Criterion:` lines name.
    """
    out = {}
    section, requirement, scenario = "BASE", None, None
    for line in text.splitlines():
        m = re.match(r"^##\s+(ADDED|MODIFIED|REMOVED|RENAMED)\s+Requirements\b", line, re.I)
        if m:
            section, requirement, scenario = m.group(1).upper(), None, None
            continue
        if re.match(r"^##\s", line):
            section, requirement, scenario = "BASE", None, None
            continue
        m = CRITERION_REF.match(line)
        if m and scenario and refs is not None:
            refs[scenario].extend(f"AC-{n}" for n in AC_ID.findall(m.group(1)))
            continue
        m = re.match(r"^###\s+Requirement:\s*(.+?)\s*$", line)
        if m:
            scenario = None
            requirement = slug(m.group(1))
            if not requirement:
                if bad is not None:
                    bad.append(f"{capability}: requirement '{m.group(1)}' has no ASCII slug")
                requirement = None
                continue
            if section == "REMOVED":
                out.setdefault(section, []).append(f"{capability}/{requirement}/")
            continue
        m = re.match(r"^####\s+Scenario:\s*(.+?)\s*$", line)
        if m:
            scenario = None
        if m and requirement:
            name = slug(m.group(1))
            if name:
                scenario = f"{capability}/{requirement}/{name}"
                out.setdefault(section, []).append(scenario)
                if refs is not None:
                    refs.setdefault(scenario, [])
            elif bad is not None:
                bad.append(f"{capability}: scenario '{m.group(1)}' has no ASCII slug")
    return out


def spec_files(base):
    if not os.path.isdir(base):
        return
    for cap in sorted(os.listdir(base)):
        if not os.path.isdir(os.path.join(base, cap)):
            continue
        text = read(os.path.join(base, cap, "spec.md"))
        if text is not None:
            yield cap, text


def bad_names(root, change):
    """Requirement and scenario names of the change's delta specs that yield no scenario ID."""
    bad = []
    for cap, text in spec_files(os.path.join(root, "openspec", "changes", change, "specs")):
        parse_spec(text, cap, bad)
    return bad


def scenarios(root, change):
    """(delta IDs, known IDs, removed ID prefixes, known capabilities)."""
    delta, known, removed, caps = [], set(), [], set()
    for cap, text in spec_files(os.path.join(root, "openspec", "specs")):
        caps.add(cap)
        for ids in parse_spec(text, cap).values():
            known.update(ids)
    for cap, text in spec_files(os.path.join(root, "openspec", "changes", change, "specs")):
        caps.add(cap)
        parsed = parse_spec(text, cap)
        for section in ("ADDED", "MODIFIED"):
            delta.extend(parsed.get(section, []))
        removed.extend(parsed.get("REMOVED", []))
    known.update(delta)
    known = {i for i in known if not any(i.startswith(r) for r in removed)}
    return delta, known, removed, caps


def living_scenarios(root, change=None):
    """(scenario IDs of openspec/specs after the change's delta is applied, removed ID
    prefixes, known capabilities)."""
    ids, removed, caps = set(), [], set()
    for cap, text in spec_files(os.path.join(root, "openspec", "specs")):
        caps.add(cap)
        for found in parse_spec(text, cap).values():
            ids.update(found)
    if change:
        for cap, text in spec_files(os.path.join(root, "openspec", "changes", change, "specs")):
            caps.add(cap)
            parsed = parse_spec(text, cap)
            replaced = {i.rsplit("/", 1)[0] + "/" for i in parsed.get("MODIFIED", [])}
            removed.extend(parsed.get("REMOVED", []))
            gone = tuple(replaced) + tuple(parsed.get("REMOVED", []))
            ids = {i for i in ids if not i.startswith(gone)}
            for section_ in ("ADDED", "MODIFIED"):
                ids.update(parsed.get(section_, []))
    return sorted(ids), removed, caps


def cmd_living(root, change=None):
    """Warnings: living scenarios without a test, tests carrying an ID no living spec has."""
    ids, removed, caps = living_scenarios(root, change)
    known, found = set(ids), {}
    for path in test_files(root):
        text = RT_TOKEN.sub(" ", read(path) or "")
        rel = os.path.relpath(path, root).replace(os.sep, "/")
        for i in ID_RE.findall(text):
            if i.split("/", 1)[0] in caps:
                found.setdefault(i, []).append(rel)
    untested = [i for i in ids if i not in found]
    stale = sorted(i for i in found if i not in known)
    warnings = [f"scenario {i} has no test carrying its ID" for i in untested]
    for i in stale:
        what = "removed" if any(i.startswith(r) for r in removed) else "unknown"
        warnings.append(f"{found[i][0]} carries {what} scenario ID {i}")
    summary = (f"{len(ids)} living scenarios, {len(untested)} without a test, "
               f"{len(stale)} stale IDs in tests")
    return warnings, summary


def section(text, heading):
    m = re.search(rf"^##\s+{heading}\s*$(.*?)(?=^##\s|\Z)", text or "", re.M | re.S | re.I)
    return re.sub(r"<!--.*?-->", "", m.group(1), flags=re.S) if m else ""


def tasks_without_demo(tasks):
    """Labels of planned tasks whose block has no `Demo:` line (follow-up R/S/FIX tasks skip)."""
    starts = [m for m in TASK_RE.finditer(tasks)]
    out = []
    for i, m in enumerate(starts):
        end = starts[i + 1].start() if i + 1 < len(starts) else len(tasks)
        block = tasks[m.start():end]
        block = re.split(r"^\s*#", block, maxsplit=1, flags=re.M)[0]
        if not FOLLOW_UP.match(m.group(1)) and not re.search(r"\bDemo:", block):
            out.append(m.group(1))
    return out


WIRES = re.compile(r"\bWires:\s*\S")


def unwired_tasks(tasks):
    """Planned tasks that no `Wires:` line reaches: neither the task nor any task blocked by it,
    directly or through others, says how the program's entry point reaches what was built."""
    blocks = task_blocks(uncomment(tasks))
    blockers, _ = task_graph(tasks)
    wired = {t for t, block in blocks if WIRES.search(block)}
    todo = list(wired)
    while todo:
        for b in blockers.get(todo.pop(), []):
            if b in blockers and b not in wired:
                wired.add(b)
                todo.append(b)
    return [t for t, _ in blocks if t not in wired]


def legacy_unwired(tasks):
    """A plan made before `Wires:` lines existed: none of its tasks has one and some are already
    done. Its next replan in build is not failed for them."""
    text = uncomment(tasks)
    return not WIRES.search(text) and re.search(r"^\s*- \[[xX]\]", text, re.M) is not None


def change_dir(root, change):
    return os.path.join(root, gh_quality.CHANGES, change)


def lane_bug(root, change):
    """A bug lane change (`skip_specs: true`) has no acceptance criteria and no plan.md."""
    meta = read(os.path.join(change_dir(root, change), ".openspec.yaml")) or ""
    return bool(re.search(r"^skip_specs:\s*true\b", meta, re.M))


def uncomment(text):
    return re.sub(r"<!--.*?-->", "", text or "", flags=re.S)


ASSUMED = "Assumed for you"


def without_section(text, heading):
    """text without its `## <heading>` section (the heading up to the next `## `)."""
    return re.sub(rf"^##\s+{heading}\s*$.*?(?=^##\s|\Z)", "", text or "", flags=re.M | re.S | re.I)


def parse_acceptance(text):
    """(criteria in order, {check ID: mandatory}, errors) of an acceptance.md.

    The `## Assumed for you` section (the agent's own calls) holds no criteria."""
    criteria, checks, errors = [], {}, []
    for line in without_section(uncomment(text), ASSUMED).splitlines():
        m = CHECK_DEF.match(line)
        if m:
            crit, check = f"AC-{m.group(2)}", f"AC-{m.group(2)}.{m.group(3)}"
            if check in checks:
                errors.append(f"acceptance.md: check {check} appears twice")
            elif crit not in criteria:
                errors.append(f"acceptance.md: check {check} is not under criterion {crit}")
            checks[check] = m.group(1) in "xX"
            continue
        m = CRITERION_DEF.match(line)
        if m:
            crit = f"AC-{m.group(1)}"
            if crit in criteria:
                errors.append(f"acceptance.md: criterion {crit} appears twice")
            else:
                criteria.append(crit)
    errors += [f"acceptance.md: criterion {c} has no checks (`- [x] {c}.1 ...`)"
               for c in criteria if not any(k.startswith(c + ".") for k in checks)]
    return criteria, checks, errors


def scenario_criteria(root, change):
    """{delta scenario ID: [AC-n named by its `Criterion:` lines]} (ADDED and MODIFIED)."""
    out = {}
    for cap, text in spec_files(os.path.join(root, "openspec", "changes", change, "specs")):
        refs = {}
        parsed = parse_spec(text, cap, refs=refs)
        for section in ("ADDED", "MODIFIED"):
            for i in parsed.get(section, []):
                out[i] = refs.get(i, [])
    return out


def cmd_criteria(root, change):
    if lane_bug(root, change):
        return [], "bug lane: no acceptance criteria"
    text = read(os.path.join(change_dir(root, change), "acceptance.md"))
    if text is None:
        return ["acceptance.md is missing"], "no criteria"
    criteria, _, errors = parse_acceptance(text)
    if not criteria:
        errors.append("acceptance.md has no criteria (`- **AC-1** ...`)")
    errors += out_of_scope_errors(text)
    refs = scenario_criteria(root, change)
    for i, acs in refs.items():
        if not acs:
            errors.append(f"scenario {i} names no criterion (a line `Criterion: AC-n` under it)")
        errors += [f"scenario {i} names unknown criterion {a}" for a in acs if a not in criteria]
    named = {a for acs in refs.values() for a in acs}
    errors += [f"criterion {c} has no scenario (`Criterion: {c}` under one)"
               for c in criteria if c not in named]
    return errors, f"{len(criteria)} criteria, {len(refs)} scenarios"


def out_of_scope_errors(text):
    """acceptance.md must say what the change leaves out: list items under `## Out of scope`
    (`- none` when nothing is), none of them the template's `<...>` placeholder."""
    if not re.search(r"^##\s+Out of scope\s*$", text, re.M | re.I):
        return ["acceptance.md has no `## Out of scope` (what the change does not do, one line "
                "each, or `- none`)"]
    items = re.findall(r"^\s*[-*]\s+(.+)$", section(text, "Out of scope"), re.M)
    if not items:
        return ["acceptance.md `## Out of scope` is empty: one line per thing left out, or "
                "`- none`"]
    return ["acceptance.md `## Out of scope` still has the template's placeholder"
            for i in items if i.strip().startswith("<")][:1]


# notes/interview.md: `## Round N (<section>)`, then per question `Q:`, `A:`, `Decision:`;
# a round ends with `Open:`. A label may be a list item and bold (`- **Decision:** ...`).
LOG_LABEL = re.compile(r"^\s*(?:[-*]\s+)?(?:\*\*)?(Q|A|Decision|Open)(?:\*\*)?\s*:(?:\*\*)?\s*(.*)$",
                       re.I)
NOT_NEEDED = re.compile(r"\bNot needed\s*:\s*\S", re.I)
OPEN_NONE = re.compile(r"^(?:|none\b.*|n/a|[-—–]+)$", re.I)


def interview_entries(text):
    """[(label, text, line number)] of an interview log; a value runs on over the indented or
    unlabelled lines below it, up to a blank line, a heading or the next label."""
    entries = []
    for n, line in enumerate(uncomment(text).splitlines(), 1):
        m = LOG_LABEL.match(line)
        if m:
            entries.append([m.group(1).capitalize() if m.group(1).lower() != "q" else "Q",
                            m.group(2).strip(), n])
        elif not line.strip() or line.lstrip().startswith("#"):
            if entries:
                entries[-1].append("end")
        elif entries and len(entries[-1]) == 3:
            entries[-1][1] = (entries[-1][1] + " " + line.strip()).strip()
    return [(e[0], e[1], e[2]) for e in entries]


def cmd_interview(root, change):
    if lane_bug(root, change):
        return [], "bug lane: no interview"
    base = change_dir(root, change)
    log = read(os.path.join(base, "notes", "interview.md"))
    if log is None:
        return ["notes/interview.md is missing (the interview's running record, one block "
                "per round)"], "no interview log"
    text = read(os.path.join(base, "acceptance.md"))
    if text is None:
        return ["acceptance.md is missing"], "no criteria"
    criteria, checks, errors = parse_acceptance(text)
    refs = scenario_criteria(root, change)
    caps = {i.split("/", 1)[0] for i in refs}
    entries = interview_entries(log)
    decisions = [(t, n) for label, t, n in entries if label == "Decision"]
    for t, n in decisions:
        acs = [f"AC-{a}" for a in AC_ID.findall(t)]
        cks = [f"AC-{a}.{b}" for a, b in CHECK_ID.findall(t)]
        ids = [i for i in ID_RE.findall(t) if i.split("/", 1)[0] in caps]
        errors += [f"notes/interview.md:{n}: Decision names unknown criterion {a}"
                   for a in acs if a not in criteria]
        errors += [f"notes/interview.md:{n}: Decision names unknown check {c}"
                   for c in cks if c not in checks]
        errors += [f"notes/interview.md:{n}: Decision names unknown scenario {i}"
                   for i in ids if i not in refs]
        if not (acs or cks or ids or NOT_NEEDED.search(t)):
            errors.append(f"notes/interview.md:{n}: Decision names no target: add where it "
                          f"landed (`AC-n`, `AC-n.k`, a scenario ID, or `Not needed: <reason>`)"
                          f" — {t[:60]}")
    opened = [(t, n) for label, t, n in entries if label == "Open"]
    if opened and not OPEN_NONE.match(opened[-1][0]):
        errors.append(f"notes/interview.md:{opened[-1][1]}: the last round leaves open "
                      f"questions ({opened[-1][0][:60]}): ask them, or (the owner said enough "
                      f"questions) decide them and list them under ## {ASSUMED} in acceptance.md")
    assumed = [line for line in section(text, ASSUMED).splitlines()
               if re.match(r"^[-*]\s+\S", line)]
    for line in assumed:
        m = re.match(r"^[-*]\s+(.*?)\s+(?:—|--|Why:)\s*(.*)$", line.strip(), re.I)
        if not m or not m.group(1).strip() or not m.group(2).strip():
            errors.append(f"acceptance.md ## {ASSUMED}: no reason in '{line.strip()[:60]}' "
                          f"(`- <assumption> — <why>`)")
    return errors, (f"{len(decisions)} decisions traced, {len(assumed)} assumed for you")


def cmd_checks(root, change):
    if lane_bug(root, change):
        return [], "bug lane: no acceptance checks"
    base = change_dir(root, change)
    text = read(os.path.join(base, "acceptance.md"))
    if text is None:
        return ["acceptance.md is missing"], "no checks"
    test_plan = read(os.path.join(base, "test-plan.md"))
    if test_plan is None:
        return ["test-plan.md is missing"], "no test plan"
    _, checks, errors = parse_acceptance(text)
    refs = scenario_criteria(root, change)
    rows = section(test_plan, "Tests").splitlines()
    mandatory = [c for c, required in checks.items() if required]
    for check in mandatory:
        crit = check.rsplit(".", 1)[0]
        cited = re.compile(rf"\b{re.escape(check)}(?![.\d])")
        lines = [line for line in rows if cited.search(line)]
        named = [i for line in lines for i in ID_RE.findall(RT_TOKEN.sub(" ", line))
                 if i in refs]
        if not named:
            errors.append(f"mandatory check {check} has no test in test-plan.md (a row of "
                          f"## Tests with {check} and the scenario ID that proves it)")
        elif not any(crit in refs[i] for i in named):
            errors.append(f"mandatory check {check}: no scenario on its test-plan.md row names "
                          f"criterion {crit}")
    cited = {f"AC-{a}.{b}" for line in rows for a, b in CHECK_ID.findall(line)}
    errors += [f"test-plan.md cites unknown check {c}" for c in sorted(cited) if c not in checks]
    return errors, f"{len(mandatory)} mandatory of {len(checks)} checks"


REVIEW = "review.md"
# The plan review document, assembled from the sources (.claude/gh/workflow/stages.md, the plan review document).
REVIEW_SECTIONS = ("Decisions waiting for you", "What and why", "Acceptance criteria",
                   "Test scenarios", "Stack", "How it is built", "Edge cases",
                   "Checks and thresholds", "Tasks and waves", "Decided for you")
# The bug lane's short version: root cause, the fix, the test, tasks.
REVIEW_SECTIONS_BUG = ("Decisions waiting for you", "Root cause", "The fix", "The test",
                       "Checks and thresholds", "Tasks", "Decided for you")
REVIEW_SOURCES = ("proposal.md", "acceptance.md", "design.md", "test-plan.md", "plan.md",
                  "tasks.md")
NOT_IN_REVIEW = ("API contract", "Domain model")


def cmd_review(root, change):
    base = change_dir(root, change)
    path = os.path.join(base, REVIEW)
    text = read(path)
    if text is None:
        return [], "review.md not assembled yet"
    want = REVIEW_SECTIONS_BUG if lane_bug(root, change) else REVIEW_SECTIONS
    headings = [h.strip() for h in re.findall(r"^##\s+(.+?)\s*$", uncomment(text), re.M)]
    errors, last = [], -1
    for name in want:
        found = [i for i, h in enumerate(headings) if h.lower() == name.lower()]
        if not found:
            errors.append(f"review.md has no `## {name}` section")
        elif found[0] < last:
            errors.append(f"review.md: `## {name}` is out of order (expected: "
                          f"{' / '.join(want)})")
        else:
            last = found[0]
    errors += [f"review.md has a `## {h}` section: the API contract and the domain model are "
               f"not in the plan review (they go to the contract and domain review, if chosen)"
               for h in headings if h.lower() in [n.lower() for n in NOT_IN_REVIEW]]
    sources = [os.path.join(base, n) for n in REVIEW_SOURCES]
    for dirpath, _, files in os.walk(os.path.join(base, "specs")):
        sources += [os.path.join(dirpath, f) for f in files if f.endswith(".md")]
    stamp = os.path.getmtime(path)
    newer = sorted(os.path.relpath(p, base) for p in sources
                   if os.path.isfile(p) and os.path.getmtime(p) > stamp)
    if newer:
        errors.append(f"review.md is older than {', '.join(newer)}: assemble it again from the "
                      f"sources (edits go to the sources, never to review.md)")
    return errors, f"{len(headings)} sections"


def plan_tasks(text):
    """Task numbers listed in plan.md -> ## Tasks, in order."""
    out = []
    for line in section(text, "Tasks").splitlines():
        m = PLAN_TASK.match(line)
        if m and m.group(1) not in out:
            out.append(m.group(1))
    return out


def cmd_plan(root, change):
    _, problems, _ = gh_quality.effective(root, change)
    base = change_dir(root, change)
    tasks = read(os.path.join(base, "tasks.md"))
    test_plan = read(os.path.join(base, "test-plan.md"))
    errors = [f"quality: {p}" for p in problems]
    errors += [f"quality: {p}" for p in gh_quality.security_tests(root, change)[1]]
    if test_plan is None:
        errors.append("test-plan.md is missing")
    if tasks is None:
        return errors + ["tasks.md is missing"], "no tasks"
    errors += [f"task {t} has no `Demo:` line (what is observable when it is done)"
               for t in tasks_without_demo(tasks)]
    if not lane_bug(root, change):
        if not legacy_unwired(tasks):
                errors += [f"task {t} is not wired into the program: neither it nor a task blocked by "
                           f"it has a `Wires:` line (the path from the program's entry point to what "
                       f"was built)" for t in unwired_tasks(tasks)]
        work_plan = read(os.path.join(base, "plan.md"))
        if work_plan is None:
            errors.append("plan.md is missing")
        else:
            planned = plan_tasks(work_plan)
            listed = [m.group(1) for m in TASK_RE.finditer(tasks)
                      if not FOLLOW_UP.match(m.group(1))]
            errors += [f"task {t} of tasks.md is not in plan.md" for t in listed
                       if t not in planned]
            errors += [f"task {t} of plan.md is not in tasks.md" for t in planned
                       if t not in listed]
    delta, known, _, caps = scenarios(root, change)
    plan = section(test_plan, "Tests")
    errors += [f"scenario {i} has no row in test-plan.md" for i in delta if i not in plan]
    errors += [f"scenario {i} is not cited by any task in tasks.md" for i in delta
               if i not in tasks]
    errors += [f"test-plan.md cites unknown scenario {i}"
               for i in set(ID_RE.findall(RT_TOKEN.sub(" ", plan)))
               if i.split("/", 1)[0] in caps and i not in known]
    return errors, f"{len(delta)} scenarios checked against test-plan.md and tasks.md"


def required_ids(root):
    """([(pack, RT id)], errors) for every rule pack enabled in .claude/gh/PROJECT.md."""
    out, errors = [], []
    for pack in gh_quality.enabled_packs(root):
        text = read(os.path.join(root, ".claude", "gh", "rules", pack + ".md"))
        if text is None:
            errors.append(f"enabled rule pack .claude/gh/rules/{pack}.md does not exist")
            continue
        ids = RT_RE.findall(section(text, "Required tests"))
        errors += [f".claude/gh/rules/{pack}.md: required test ID RT:{i} is not under RT:{pack}/"
                   for i in ids if not i.startswith(pack + "/")]
        out += [(pack, i) for i in ids]
    return out, errors


def test_refs(line):
    """[(path, test name)] named on a plan line; `a.py::Class::test_x[1]` -> ("a.py", "test_x")."""
    out = []
    for m in TEST_REF.finditer(line):
        path, name = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
        name = re.sub(r"\[.*\]$", "", name.strip().split("::")[-1]).strip()
        if name:
            out.append((path, name))
    return out


def required_rows(root, change):
    """({RT id: [plan lines citing it]}, required ids, errors) for the change's test plan."""
    ids, errors = required_ids(root)
    test_plan = read(os.path.join(change_dir(root, change), "test-plan.md"))
    if test_plan is None:
        return None, ids, errors
    rows = {}
    for _, i in ids:
        cited = re.compile(rf"RT:{re.escape(i)}(?![a-z0-9/_-])")
        rows[i] = [line for line in test_plan.splitlines() if cited.search(line)]
    return rows, ids, errors


def cmd_required(root, change):
    rows, ids, errors = required_rows(root, change)
    if rows is None:
        return errors + ["test-plan.md is missing"], "no test plan"
    _, known, _, caps = scenarios(root, change)
    for _, i in ids:
        lines = rows[i]
        if not lines:
            errors.append(f"RT:{i} is not in test-plan.md (`RT:{i} → <path>::<test name>`, "
                          f"or `RT:{i} — n/a: <reason>`)")
            continue
        if any(NA_RE.search(line) for line in lines):
            if all(re.search(r"\bn/a\b\s*:?\s*$", line) for line in lines):
                errors.append(f"RT:{i} is marked n/a without a reason")
            continue
        named = any(test_refs(line) for line in lines) or any(
            s in known for line in lines for s in ID_RE.findall(RT_TOKEN.sub(" ", line))
            if s.split("/", 1)[0] in caps)
        if not named:
            errors.append(f"RT:{i} names no test in test-plan.md (`<path>::<test name>`, "
                          f"or a scenario ID whose tests prove it)")
    packs = len({p for p, _ in ids})
    return errors, f"{len(ids)} required test IDs from {packs} enabled rule packs"


def missing_required_tests(root, change):
    """Tests the plan names for required tests that do not exist (file, or name in it)."""
    rows, _, _ = required_rows(root, change)
    errors = []
    for i, lines in sorted((rows or {}).items()):
        for path, name in sorted({r for line in lines for r in test_refs(line)}):
            text = read(os.path.join(root, path))
            if text is None:
                errors.append(f"RT:{i}: test file {path} does not exist")
            elif name not in text:
                errors.append(f"RT:{i}: {path} has no test {name}")
    return errors


def plan_rows(test_plan):
    """[(label, line)] of the test rows of test-plan.md -> ## Tests: table rows citing a check
    (`AC-n.k`) or marked `tech`; label = the checks and scenario IDs of the row."""
    out = []
    for line in section(test_plan, "Tests").splitlines():
        if not line.lstrip().startswith("|") or re.match(r"^\s*\|[\s|:-]*$", line):
            continue
        cells = [c.strip().strip("`*").lower() for c in line.strip().strip("|").split("|")]
        checks = [f"AC-{a}.{b}" for a, b in CHECK_ID.findall(line)]
        if not checks and "tech" not in cells:
            continue
        ids = ID_RE.findall(RT_TOKEN.sub(" ", TEST_REF.sub(" ", line)))
        out.append((", ".join(checks or ["tech"]) + (f" ({ids[0]})" if ids else ""), line))
    return out


CI_ONLY = re.compile(r"\bCI only\b", re.I)


def ci_only_tests(root, change):
    """{(path, test name)} of the rows of ## Tests marked `CI only`: tests on the owner's real
    OS resources (keychain, clipboard, windows, sound, permission prompts) that the local
    gates leave out and CI runs."""
    test_plan = read(os.path.join(change_dir(root, change), "test-plan.md")) or ""
    return {ref for _, line in plan_rows(test_plan) if CI_ONLY.search(line)
            for ref in test_refs(line)}


def planned_tests(root, change):
    """[(label, path, test name)] of every test the change's test plan names: the rows of
    ## Tests and the required-test (`RT:`) lines."""
    test_plan = read(os.path.join(change_dir(root, change), "test-plan.md")) or ""
    out = [(label, path, name) for label, line in plan_rows(test_plan)
           for path, name in test_refs(line)]
    rows, _, _ = required_rows(root, change)
    out += [(f"RT:{i}", path, name) for i, lines in sorted((rows or {}).items())
            for path, name in sorted({r for line in lines for r in test_refs(line)})]
    return out


def missing_planned_tests(root, change):
    """Rows of ## Tests that name no test, or a test that does not exist in the code."""
    test_plan = read(os.path.join(change_dir(root, change), "test-plan.md"))
    errors = []
    for label, line in plan_rows(test_plan):
        refs = test_refs(line)
        if not refs:
            errors.append(f"test-plan.md row {label} names no test (`<path>::<test name>` "
                          f"in its Test column)")
        for path, name in refs:
            text = read(os.path.join(root, path))
            if text is None:
                errors.append(f"test-plan.md row {label}: test file {path} does not exist "
                              f"(expected {path}::{name})")
            elif name not in text:
                errors.append(f"test-plan.md row {label}: {path} has no test {name}")
    return errors


def test_groups(root):
    """{group: globs} of the test groups in .claude/gh/paths.ini (defaults when unset)."""
    parser = configparser.ConfigParser(interpolation=None)
    try:
        with open(os.path.join(root, ".claude", "gh", "paths.ini"), encoding="utf-8") as f:
            parser.read_file(f)
    except FileNotFoundError:
        pass
    section = parser["paths"] if parser.has_section("paths") else {}
    return {g: (section.get(g) or "").split() or [f"{g}/*"] for g in TEST_GROUPS}


def group_of(groups, path):
    """The test group whose globs match `path`; `tests` when none does."""
    for g in TEST_GROUPS:
        if any(fnmatch.fnmatch(path, glob) for glob in groups[g]):
            return g
    return "tests"


def cmd_results(root, change, junit, group=None):
    """Every test the plan names (in `group`, when given) ran and passed in the JUnit XML
    reports under `junit` (junit_report.py has the matching rule)."""
    test_plan = read(os.path.join(change_dir(root, change), "test-plan.md"))
    if test_plan is None:
        return ["test-plan.md is missing"], "no test plan", False
    groups = test_groups(root)
    planned = [t for t in planned_tests(root, change)
               if group is None or group_of(groups, t[1]) == group]
    where = f" of group {group}" if group else ""
    if not planned:
        return [], f"no planned test{where}", False
    accepted, reason = junit_report.accepted_none(test_plan)
    if accepted:
        if not reason:
            return ["test-plan.md -> ## Test results says `none` without a reason"], "", False
        return [], (f"{len(planned)} planned tests{where} not checked: the owner accepted at "
                    f"the plan review that the stack writes no test report ({reason})"), True
    cases, files, errors = junit_report.load(junit) if os.path.isdir(junit) else ([], [], [])
    if not files:
        return [f"no JUnit XML report in {junit}: the test target of .claude/gh/commands.mk "
                f"must write one into $(GH_JUNIT_DIR) (.claude/gh/skeleton.md step 3); a stack "
                f"that cannot is the owner's call at the plan review (test-plan.md -> ## Test results: "
                f"`- none: <reason>`)"], "no report", False
    said = {"absent": "is not in the test report (not collected, deselected, filtered out "
                      "or not run)",
            "skipped": "was skipped", "failed": "failed"}
    ci_only = set() if os.environ.get("CI") else ci_only_tests(root, change)
    left_to_ci = set()
    for label, path, name in planned:
        state = junit_report.outcome(cases, path, name)
        if state == "absent" and (path, name) in ci_only:
            left_to_ci.add((path, name))
        elif state != "passed":
            errors.append(f"{label}: planned test {path}::{name} {said[state]}")
    ci_note = (f"; {len(left_to_ci)} marked CI only not run here (CI runs them)"
               if left_to_ci else "")
    return errors, (f"{len(planned)} planned tests{where} against {len(cases)} test cases in "
                    f"{len(files)} reports{ci_note}"), False


def test_globs(root):
    """Test globs from .claude/gh/paths.ini, or the default directories."""
    parser = configparser.ConfigParser(interpolation=None)
    try:
        with open(os.path.join(root, ".claude", "gh", "paths.ini"), encoding="utf-8") as f:
            parser.read_file(f)
    except FileNotFoundError:
        return DEFAULT_TEST_GLOBS
    section = parser["paths"] if parser.has_section("paths") else {}
    globs = [g for group in TEST_GROUPS for g in (section.get(group) or "").split()]
    return globs or DEFAULT_TEST_GLOBS


def test_files(root):
    globs = test_globs(root)
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith("."))
        for name in sorted(filenames):
            path = os.path.join(dirpath, name)
            rel = os.path.relpath(path, root).replace(os.sep, "/")
            if name.endswith(TEXT_EXT) and any(fnmatch.fnmatch(rel, g) for g in globs):
                yield path


def cmd_tests(root, change):
    delta, known, removed, caps = scenarios(root, change)
    found, errors = {}, []
    for path in test_files(root):
        text = read(path) or ""
        rel = os.path.relpath(path, root)
        errors += [f"{rel} carries the required test ID {t}: name the test in test-plan.md "
                   f"instead (`{t} → {rel}::<test name>`)"
                   for t in sorted(set(RT_TOKEN.findall(text)))]
        for i in ID_RE.findall(RT_TOKEN.sub(" ", text)):
            if i.split("/", 1)[0] in caps:
                found.setdefault(i, []).append(rel)
    errors += [f"scenario {i} has no test carrying its ID" for i in delta if i not in found]
    for i, paths in sorted(found.items()):
        if any(i.startswith(r) for r in removed):
            errors.append(f"{paths[0]} tests removed scenario {i}")
        elif i not in known:
            errors.append(f"{paths[0]} carries unknown scenario ID {i}")
    errors += missing_required_tests(root, change)
    errors += missing_planned_tests(root, change)
    return errors, f"{len(delta)} scenarios, {len(found)} IDs found in tests"


BLOCKED_BY = re.compile(r"\bblocked\s+by\s*:\s*([^;\n]*)", re.I)
FILES_LINE = re.compile(r"(?:^|;)\s*(?:[-*]\s+)?(?:\*\*)?files(?:\*\*)?\s*:(?:\*\*)?\s*([^;\n]*)",
                        re.I | re.M)
TASK_ID = re.compile(r"\b(?:\d+(?:\.\d+)+|(?:R|S|FIX)-\d+)\b")
PARALLEL = re.compile(r"\bparallel\s+with\s*:\s*([^;\n]*)", re.I)


def task_blocks(tasks):
    """[(task, block text)] of the planned tasks of tasks.md, in order (follow-ups left out)."""
    starts = list(TASK_RE.finditer(tasks or ""))
    out = []
    for i, m in enumerate(starts):
        end = starts[i + 1].start() if i + 1 < len(starts) else len(tasks)
        block = re.split(r"^\s*#", tasks[m.start():end], maxsplit=1, flags=re.M)[0]
        if not FOLLOW_UP.match(m.group(1)):
            out.append((m.group(1), block))
    return out


def task_graph(tasks):
    """({task: [blockers]}, {task: [file patterns]}) from tasks.md."""
    blockers, files = {}, {}
    for task, block in task_blocks(uncomment(tasks)):
        found = BLOCKED_BY.search(block)
        blockers[task] = TASK_ID.findall(found.group(1)) if found else []
        files[task] = [f.strip("`'\" ") for line in FILES_LINE.findall(block)
                       for f in re.split(r"[,\s]+", line) if f.strip("`'\" ")]
    return blockers, files


def task_parallel(tasks):
    """{task: [tasks it may run beside despite a shared path]} from `Parallel with:` lines."""
    out = {}
    for task, block in task_blocks(uncomment(tasks)):
        found = PARALLEL.search(block)
        out[task] = TASK_ID.findall(found.group(1)) if found else []
    return out


def shared_paths(files, a, b):
    """The patterns of task `a` that overlap a pattern of task `b`."""
    return [p for p in files.get(a, []) if any(gh_wave.overlap(p, q) for q in files.get(b, []))]


def find_cycle(blockers):
    """A dependency cycle as a list of tasks, or None."""
    state = {}

    def visit(task, path):
        state[task] = 1
        for b in blockers.get(task, []):
            if state.get(b) == 1:
                return path[path.index(b):] + [b] if b in path else [task, b]
            if b in blockers and not state.get(b):
                found = visit(b, path + [b])
                if found:
                    return found
        state[task] = 2
        return None

    for task in blockers:
        if not state.get(task):
            found = visit(task, [task])
            if found:
                return found
    return None


def build_waves(blockers, files, parallel=None, width=0):
    """[[tasks]] in build order; None on a cycle. A task without files is alone in its wave;
    tasks that share a path go into different waves unless `parallel` pairs them; a wave holds
    at most `width` tasks (0: no limit)."""
    if find_cycle(blockers):
        return None
    parallel = parallel or {}
    alone = {t for t, fs in files.items() if not fs}

    def fits(t, wave):
        if t in alone or any(o in alone for o in wave) or (width and len(wave) >= width):
            return False
        return all(not shared_paths(files, t, o) or o in parallel.get(t, [])
                   or t in parallel.get(o, []) for o in wave)

    waves, placed, order, done = [], {}, [], set()
    while len(order) < len(blockers):  # topological order, stable in the tasks.md order
        for t in blockers:
            if t not in done and all(b in done or b not in blockers for b in blockers[t]):
                order.append(t)
                done.add(t)
                break
    for t in order:
        n = max([placed[b] + 1 for b in blockers[t] if b in placed] + [0])
        while n < len(waves) and not fits(t, waves[n]):
            n += 1
        if n == len(waves):
            waves.append([])
        waves[n].append(t)
        placed[t] = n
    return waves


def overlaps(wave, files):
    """[(a, b, shared patterns)] of the tasks of one wave that share a path."""
    return [(a, b, shared_paths(files, a, b)) for i, a in enumerate(wave) for b in wave[i + 1:]
            if shared_paths(files, a, b)]


def cmd_waves(root, change):
    """(errors, summary, waves, files)."""
    tasks = read(os.path.join(change_dir(root, change), "tasks.md"))
    if tasks is None:
        return ["tasks.md is missing"], "no tasks", [], {}
    blockers, files = task_graph(tasks)
    errors = [f"task {t} is blocked by unknown task {b}" for t, bs in blockers.items()
              for b in bs if b not in blockers and not FOLLOW_UP.match(b)]
    errors += [f"task {t} is blocked by itself" for t, bs in blockers.items() if t in bs]
    parallel = task_parallel(tasks)
    errors += [f"task {t} names unknown task {p} on its `Parallel with:` line"
               for t, ps in parallel.items() for p in ps if p not in blockers]
    mode = gh_quality.build_mode(root, change)
    if mode == "waves":
        errors += [f"task {t} has no `Files:` line (the code and test paths it writes; build "
                   f"mode waves)" for t, fs in files.items() if not fs]
    blockers = {t: [b for b in bs if b != t] for t, bs in blockers.items()}
    cycle = find_cycle(blockers)
    if cycle:
        errors.append(f"dependency cycle: {' -> '.join(cycle)}")
        return errors, "no waves", [], files
    width = gh_quality.wave_width(root)
    waves = build_waves(blockers, files, parallel, width)
    return errors, (f"{len(blockers)} tasks in {len(waves)} waves of at most {width}; build "
                    f"mode {mode or '?'}"), waves, files


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["criteria", "interview", "checks", "plan", "tests", "required",
                                            "stages", "ids", "done", "waves", "living", "results",
                                            "review"])
    parser.add_argument("--write", type=int, metavar="N")
    parser.add_argument("--clear", action="store_true")
    parser.add_argument("--force", action="store_true", help="waves --clear: unmerged too")
    parser.add_argument("--strict", action="store_true", help="living: fail on any finding")
    parser.add_argument("--change")
    parser.add_argument("--root", default=".")
    parser.add_argument("--junit", help="results: the folder of the JUnit XML reports")
    parser.add_argument("--group", choices=TEST_GROUPS,
                        help="results: only the planned tests of this paths.ini group")
    args = parser.parse_args(argv)
    if args.change is None and args.command != "living":
        parser.error("--change is required")
    if args.change is not None and not re.match(r"^[a-z0-9][a-z0-9-]*$", args.change):
        parser.error("change name must be kebab-case")
    if args.command == "living":
        warnings, summary = cmd_living(args.root, args.change)
        if args.change:
            warnings = bad_names(args.root, args.change) + warnings
        word = "FAIL" if args.strict else "WARN"
        for w in warnings:
            print(f"{word} {w}")
        print(f"trace living: {word if warnings else 'PASS'} ({summary})")
        return 1 if warnings and args.strict else 0
    if args.command == "stages":
        print(" ".join(gh_quality.stages(gh_quality.effective(args.root, args.change)[0],
                                         args.root, args.change)))
        return 0
    if args.command == "done":
        tasks = read(os.path.join(change_dir(args.root, args.change), "tasks.md"))
        if tasks is None:
            print("FAIL tasks.md is missing")
            return 1
        todo = re.findall(r"^\s*- \[ \]\s*(.+)$", tasks, re.M)
        for t in todo:
            print(f"FAIL open task: {t.strip()[:100]}")
        print(f"trace done: {'FAIL' if todo else 'PASS'} ({len(todo)} open)")
        return 1 if todo else 0
    if args.command == "waves":
        if args.clear:
            try:
                gh_wave.clean(args.root, args.force)
            except gh_wave.WaveError as e:
                print(f"FAIL {e}")
                return 1
            gh_wave.clear(args.root)
            print("trace waves: .claude/wave removed")
            return 0
        errors, summary, waves, files = cmd_waves(args.root, args.change)
        errors = bad_names(args.root, args.change) + errors
        waiting = gh_wave.read_waiting(args.root, args.change)
        tasks_text = read(os.path.join(change_dir(args.root, args.change), "tasks.md")) or ""
        hold = gh_wave.held(task_graph(tasks_text)[0], waiting) if waiting else set()
        for i, wave in enumerate(waves, 1):
            notes = [f"{t} alone: no Files: line" for t in wave if not files[t]]
            notes += [f"{t} held: waits for the owner" if t in waiting else
                      f"{t} held: behind a task that waits" for t in wave if t in hold]
            print(f"wave {i}: {', '.join(wave)}" + (f" ({'; '.join(notes)})" if notes else ""))
            for a, b, shared in overlaps(wave, files):
                print(f"  overlap: {a}/{b}: {', '.join(shared)}")
        for e in errors:
            print(f"FAIL {e}")
        if args.write is not None and not errors:
            if not 1 <= args.write <= len(waves):
                errors.append(f"--write {args.write}: there are {len(waves)} waves")
                print(f"FAIL {errors[-1]}")
            elif not [t for t in waves[args.write - 1] if t not in hold]:
                errors.append(f"--write {args.write}: every task of the wave waits for the "
                              "owner or is held behind one that does")
                print(f"FAIL {errors[-1]}")
            else:
                wave = [t for t in waves[args.write - 1] if t not in hold]
                try:
                    trees = gh_wave.start(args.root, args.change, args.write, len(waves),
                                          {t: files[t] for t in wave})
                except gh_wave.WaveError as e:
                    errors.append(str(e))
                    print(f"FAIL {e}")
                else:
                    print(f"wrote wave {args.write} of {len(waves)} to {gh_wave.WAVE_FILE}: "
                          f"{', '.join(wave)}")
                    for task, tree in trees.items():
                        print(f"  worktree {task}: {gh_wave.WORKTREES}/{tree['name']}")
        print(f"trace waves: {'FAIL' if errors else 'PASS'} ({summary})")
        return 1 if errors else 0
    if args.command == "results":
        if not args.junit:
            parser.error("results needs --junit <folder>")
        errors, summary, unchecked = cmd_results(args.root, args.change,
                                                 os.path.join(args.root, args.junit),
                                                 args.group)
        errors = bad_names(args.root, args.change) + errors
        for e in errors:
            print(f"FAIL {e}")
        word = "FAIL" if errors else ("NOT CHECKED" if unchecked else "PASS")
        print(f"trace results: {word} ({summary})")
        return 1 if errors else 0
    if args.command == "ids":
        bad = bad_names(args.root, args.change)
        for b in bad:
            print(f"FAIL {b}", file=sys.stderr)
        print("\n".join(scenarios(args.root, args.change)[0]))
        return 1 if bad else 0
    command = {"criteria": cmd_criteria, "interview": cmd_interview, "checks": cmd_checks, "plan": cmd_plan,
               "tests": cmd_tests, "required": cmd_required, "review": cmd_review}[args.command]
    errors, summary = command(args.root, args.change)
    errors = bad_names(args.root, args.change) + errors
    for e in errors:
        print(f"FAIL {e}")
    print(f"trace {args.command}: {'FAIL' if errors else 'PASS'} ({summary})")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
