#!/usr/bin/env python3
"""JUnit XML test reports: read them and find in them the tests a test plan names.

JUnit XML is the report format nearly every test runner writes (pytest `--junitxml`, the
vitest and jest junit reporters, Playwright's junit reporter, gotestsum `--junitfile`,
cargo-nextest's junit profile, JunitXml.TestLogger for .NET, phpunit `--log-junit`,
rspec_junit_formatter, Gradle and Maven by default). The test targets of
`.claude/gh/commands.mk` write their reports into the folder gh.mk passes as `GH_JUNIT_DIR`;
`trace_check.py results` reads every `*.xml` under it.

How a planned test `<path>::<name>` is matched to `<testcase>` elements:

1. **Name.** Both names are cut to their words: a trailing parameter part is dropped
   (`[eur]`, `(int)`, `()`, phpunit's ` with data set #0`), letters are lowercased, and
   everything that is not a letter or digit separates words. A testcase matches when the
   words of its name, or of its name without some leading nesting parts, equal the planned
   name's words, so the nesting a runner puts in front counts for nothing (`suite > name`,
   `describe › name`, `Class.Method`, `mod::tests::name`, rspec's `Describe it`). Nesting
   parts are cut at a space, `>`, `›`, `::`, `.` or `/` only, never inside a word:
   `at_the_limit` does not match `test_accepts_at_the_limit`. When some testcases match
   exactly, only those count.
2. **File.** Among the name matches, the ones tied to the planned file win, by the strongest
   evidence the runner wrote:
   - 3: a file path (a `file` attribute, or a classname or suite name ending in a source
     extension, as vitest and Playwright write) that is the planned path or ends with it, or
     the other way round. A path that names another file rules the testcase out.
   - 2: the planned file's stem (`test_limit` of `tests/test_limit.py`, `LimitTest` of
     `LimitTest.java`) is a part of the classname, the suite name or the name's own `::`
     prefix (pytest's `tests.test_limit`, Java's `com.x.LimitTest`, nextest's `app::limit`).
   - 1: the planned file's folder is the last part of the classname or suite name (a Go
     package path from gotestsum).
   A testcase with no evidence at all does not count: the test reads as absent. Configure
   the runner to write the file (jest-junit `addFileAttribute`, pytest
   `-o junit_family=xunit1`) rather than trusting names alone.
3. **Outcome.** No matching testcase: `absent` (not collected, deselected, filtered out, not
   run). Any match with `<failure>` or `<error>`: `failed`. Any match with `<skipped>`:
   `skipped`. Otherwise `passed`. A test the runner reports more than once (two report
   files, Go's parent test beside its subtests) passes only when every report of it passes.

Standard library only (xml.etree; the reports are written by the project's own runners).
"""
import os
import re
import xml.etree.ElementTree as ET

# Source extensions that make a classname or suite name a file path.
SOURCE_EXT = re.compile(r"\.(py|js|jsx|mjs|cjs|ts|tsx|mts|cts|vue|svelte|go|java|kt|kts|scala|"
                        r"groovy|rb|cs|fs|php|swift|dart|rs|ex|exs|erl|lua|sol|feature|robot)$",
                        re.I)
PARAMS = re.compile(r"(\s*\[[^\[\]]*\]|\s*\([^()]*\)|\s+with data set\s+.*)$", re.I)
SEGMENTS = re.compile(r"[/\\.:\s>›]+")
NESTING = re.compile(r"[/\\.\s>›]+|::")
NONE_LINE = re.compile(r"^\s*[-*]\s*none\b\s*[:—–-]?\s*(.*)$", re.I)


def _strip_params(name):
    name, prev = (name or "").strip(), None
    while prev != name:
        prev, name = name, PARAMS.sub("", name).strip()
    return name


def words(name):
    """The words of a test name without its trailing parameters, lowercased."""
    return re.findall(r"[a-z0-9]+", _strip_params(name).lower())


def _tag(el):
    return el.tag.rsplit("}", 1)[-1]


def _status(case):
    tags = {_tag(c) for c in case}
    if tags & {"failure", "error"}:
        return "failed"
    if "skipped" in tags:
        return "skipped"
    return "passed"


def _walk(el, suite, out, source):
    if _tag(el) == "testsuite":
        suite = el
    for child in el:
        if _tag(child) == "testcase":
            out.append({"name": child.get("name", ""), "classname": child.get("classname", ""),
                        "file": child.get("file", ""),
                        "suite": suite.get("name", "") if suite is not None else "",
                        "suite_file": suite.get("file", "") if suite is not None else "",
                        "status": _status(child), "report": source})
        else:
            _walk(child, suite, out, source)


def load(folder):
    """(testcases, report files, errors) of every `*.xml` under `folder`."""
    cases, files, errors = [], [], []
    for dirpath, dirnames, names in os.walk(folder):
        dirnames.sort()
        for n in sorted(names):
            if not n.lower().endswith(".xml"):
                continue
            path = os.path.join(dirpath, n)
            files.append(path)
            try:
                root = ET.parse(path).getroot()
            except (ET.ParseError, OSError) as e:
                errors.append(f"{path}: not a readable JUnit XML report ({e})")
                continue
            if _tag(root) not in ("testsuites", "testsuite"):
                errors.append(f"{path}: not a JUnit XML report (root <{_tag(root)}>)")
                continue
            _walk(root, root if _tag(root) == "testsuite" else None, cases, path)
    return cases, files, errors


def _norm_path(p):
    p = (p or "").replace("\\", "/").lower()
    while p.startswith("./"):
        p = p[2:]
    return p


def _same_file(a, b):
    a, b = _norm_path(a), _norm_path(b)
    return bool(a and b) and (a == b or a.endswith("/" + b) or b.endswith("/" + a))


def _evidence(case, path):
    """3, 2, 1 or 0 (see the module doc); -1 when the testcase names another file."""
    paths = [case["file"], case["suite_file"]] + [
        s for s in (case["classname"], case["suite"]) if SOURCE_EXT.search(s or "")]
    paths = [p for p in paths if p]
    if paths:
        return 3 if any(_same_file(p, path) for p in paths) else -1
    base = os.path.basename(path)
    stem = base.split(".", 1)[0].lower()
    folder = os.path.basename(os.path.dirname(path)).lower()
    split = lambda s: [x for x in SEGMENTS.split((s or "").lower()) if x]  # noqa: E731
    places = [split(case["classname"]), split(case["suite"])]
    segs = {x for parts in places + [split(p) for p in case["name"].split("::")[:-1]]
            for x in parts}
    lasts = {parts[-1] for parts in places if parts}
    if stem and stem in segs:
        return 2
    if folder and folder in lasts:
        return 1
    return 0


def _name_start(name, want):
    """Index of the first nesting part of `name` from which its words equal `want`, or None.
    Parts are split at nesting separators only (space, `>`, `›`, `::`, `.`, `/`), never inside
    a word such as `test_accepts_at_the_limit`."""
    parts = [p for p in NESTING.split(_strip_params(name)) if p]
    for i in range(len(parts)):
        if words(" ".join(parts[i:])) == want:
            return i
    return None


def find(cases, path, name):
    """The testcases that report the planned test `path::name` (rule in the module doc)."""
    want = words(name)
    if not want:
        return []
    named, exact = [], []
    for c in cases:
        start = _name_start(c["name"], want)
        if start is not None:
            (exact if start == 0 else named).append(c)
    named = exact or named
    scored = [(c, _evidence(c, path)) for c in named]
    best = max([s for _, s in scored] + [0])
    return [c for c, s in scored if s == best and s > 0]


def outcome(cases, path, name):
    """`passed`, `failed`, `skipped` or `absent` of the planned test in the reports."""
    found = find(cases, path, name)
    if not found:
        return "absent"
    states = {c["status"] for c in found}
    for state in ("failed", "skipped"):
        if state in states:
            return state
    return "passed"


def accepted_none(test_plan):
    """(accepted, reason) from the test plan's `## Test results` section: the owner accepted
    at the plan review that the stack writes no test report (`- none: <reason>`). The reason may be empty
    (the caller refuses that)."""
    m = re.search(r"^##\s+Test results\s*$(.*?)(?=^##\s|\Z)", test_plan or "", re.M | re.S | re.I)
    body = re.sub(r"<!--.*?-->", "", m.group(1), flags=re.S) if m else ""
    for line in body.splitlines():
        n = NONE_LINE.match(line)
        if n:
            return True, n.group(1).strip()
    return False, ""


def clear(folder, root="."):
    """Empty the report folder before a run (only its `*.xml` files, only under docs/build/
    of `root`), creating it when missing; a report left from an earlier run never counts."""
    base = os.path.realpath(os.path.join(root, "docs", "build"))
    path = os.path.realpath(os.path.join(root, folder))
    if not path.startswith(base + os.sep):
        raise SystemExit(f"junit_report: refusing to clear {folder}: not under docs/build/")
    os.makedirs(path, exist_ok=True)
    for dirpath, _, names in os.walk(path):
        for n in names:
            if n.lower().endswith(".xml"):
                os.remove(os.path.join(dirpath, n))


def main(argv=None):
    """`junit_report.py clear <folder>`: empty a report folder before a test run (gh.mk)."""
    import sys
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2 or args[0] != "clear":
        print("usage: junit_report.py clear <folder under docs/build/>")
        return 2
    clear(args[1])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
