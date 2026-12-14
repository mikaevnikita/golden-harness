#!/usr/bin/env python3
"""Traceability checks between OpenSpec scenarios, the test plan, tasks and tests.

Scenario ID = <capability>/<requirement-slug>/<scenario-slug>, slugs are lowercase ASCII words
joined by "-". Names are English by rule; older Cyrillic names are transliterated
("Перевод отклонён" -> "perevod-otklonen") so existing specs keep working; a name that leaves no ASCII slug fails every check.
Tests are found by the globs `tests`, `autotests` and `loadtests` in .claude/gh/paths.ini
(default: the directories of those names). Commands (exit 1 on a failed check):

  plan   --change C   every scenario of the change's delta specs has a row in test-plan.md and
                      is cited in tasks.md; test-plan.md cites no unknown scenario; every task
                      has a `Demo:` line; the Quality decisions table is complete and valid
                      (gh_quality.py)
  tests  --change C   every delta scenario has at least one test carrying its ID; no test
                      carries an unknown or removed ID of a known capability, or a required
                      test ID (`RT:` belongs in the plan, never in test code); every test the
                      plan names for a required test (`<path>::<test name>`) exists (G-trace)
  stages --change C   prints the verification stages to run (security, autotests, load),
                      space-separated, from the plan's Quality decisions table
  required --change C every required test ID (`RT:<pack-path>/<slug>`) of every rule pack
                      enabled in .claude/gh/PROJECT.md appears in test-plan.md: on a line that
                      names its test, `RT:<id> → <path>::<test name>` (or a table row with
                      both; a scenario ID instead of the test when that scenario's tests prove
                      it), or on a line `RT:<id> — n/a: <reason>` (the reason must not be
                      empty). The test code never carries the RT ID. The enabled
                      packs are the `@rules/<pack>.md` import lines of .claude/gh/PROJECT.md -> ## Rule
                      packs (.claude/gh/rules/README.md); the IDs are read from each pack's
                      `## Required tests` section. Run by gate-plan.
  done   --change C   every task in tasks.md is checked off (verify)
  ids    --change C   prints the delta scenario IDs, one per line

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

ID_RE = re.compile(r"\b([a-z0-9]+(?:-[a-z0-9]+)*/[a-z0-9]+(?:-[a-z0-9]+)*/[a-z0-9]+(?:-[a-z0-9]+)*)\b")
TEST_GROUPS = ("tests", "autotests", "loadtests")
DEFAULT_TEST_GLOBS = ["tests/*", "autotests/*", "loadtests/*"]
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


def parse_spec(text, capability, bad=None):
    """Return {section: [scenario IDs]}; section is ADDED/MODIFIED/REMOVED/RENAMED or BASE.

    Names without an ASCII slug are appended to `bad` (if given) and get no ID.
    """
    out = {}
    section, requirement = "BASE", None
    for line in text.splitlines():
        m = re.match(r"^##\s+(ADDED|MODIFIED|REMOVED|RENAMED)\s+Requirements\b", line, re.I)
        if m:
            section, requirement = m.group(1).upper(), None
            continue
        if re.match(r"^##\s", line):
            section, requirement = "BASE", None
            continue
        m = re.match(r"^###\s+Requirement:\s*(.+?)\s*$", line)
        if m:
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
        if m and requirement:
            name = slug(m.group(1))
            if name:
                out.setdefault(section, []).append(f"{capability}/{requirement}/{name}")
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


def change_dir(root, change):
    return os.path.join(root, gh_quality.CHANGES, change)


def cmd_plan(root, change):
    _, problems, _ = gh_quality.effective(root, change)
    base = change_dir(root, change)
    tasks = read(os.path.join(base, "tasks.md"))
    test_plan = read(os.path.join(base, "test-plan.md"))
    errors = [f"quality: {p}" for p in problems]
    if test_plan is None:
        errors.append("test-plan.md is missing")
    if tasks is None:
        return errors + ["tasks.md is missing"], "no tasks"
    errors += [f"task {t} has no `Demo:` line (what is observable when it is done)"
               for t in tasks_without_demo(tasks)]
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
    return errors, f"{len(delta)} scenarios, {len(found)} IDs found in tests"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["plan", "tests", "required", "stages", "ids", "done"])
    parser.add_argument("--change", required=True)
    parser.add_argument("--root", default=".")
    args = parser.parse_args(argv)
    if not re.match(r"^[a-z0-9][a-z0-9-]*$", args.change):
        parser.error("change name must be kebab-case")
    if args.command == "stages":
        print(" ".join(gh_quality.stages(gh_quality.effective(args.root, args.change)[0])))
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
    if args.command == "ids":
        bad = bad_names(args.root, args.change)
        for b in bad:
            print(f"FAIL {b}", file=sys.stderr)
        print("\n".join(scenarios(args.root, args.change)[0]))
        return 1 if bad else 0
    command = {"plan": cmd_plan, "tests": cmd_tests, "required": cmd_required}[args.command]
    errors, summary = command(args.root, args.change)
    errors = bad_names(args.root, args.change) + errors
    for e in errors:
        print(f"FAIL {e}")
    print(f"trace {args.command}: {'FAIL' if errors else 'PASS'} ({summary})")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
