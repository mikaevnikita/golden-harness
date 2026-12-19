#!/usr/bin/env python3
"""Tamper check: what a change did to its tests and checks since build started.

    tamper_check.py base  --change C          record the base (once; the guard does it when the
                                              stage first moves into build:*)
    tamper_check.py check --change C          scan the change against the base and the seal;
                                              exit 1 on a high finding without a ruling
    tamper_check.py red   --change C --task T --exit N --log L
                                              RED really failed: a non-zero exit and failing
                                              tests in the log, not a compile error; then seal
    tamper_check.py guard --change C --exit N --log L
                                              a refactor's guard tests were green before the
                                              change (build:red, no RED); then seal
    tamper_check.py seal  --change C [--reason R]
                                              seal the tests again (build:red; in build:green
                                              only the tests `.claude/test-fix` names)
    tamper_check.py allow --change C --id ID --reason R
                                              accept a finding: a ruling `tamper <id>` in the
                                              change's notes/rulings.md

**Base.** A commit of the whole working tree (made with a temporary index, so the real index and
HEAD stay as they are), kept from gc by `refs/gh/base/<change>`; its id is written to
`docs/build/<change>/base.txt`. Without one, the merge-base of HEAD with the base branch is
used and only notes are printed for the seal.

**Diff rules** (high fails the gate; low is a note). Test files (paths.ini `tests`, `autotests`,
`loadtests`, `securitytests`): a test file deleted, fewer tests, more skip / xfail / only markers, fewer
assertions, a strong assertion replaced by a weak one, a trivial assertion (`assert True`,
`expect(true).toBe(true)`). Code and tests: a new lint, type, coverage, mutation or
security-scanner suppression (the path guard's list) outside `suppressions.txt`. Code: a branch on the test environment (`NODE_ENV === 'test'`,
`PYTEST_CURRENT_TEST`), an error swallowed (low). Build, CI and test-runner files (Makefile,
*.mk, package.json, pyproject.toml, setup.cfg, tox.ini, CI files, Gradle, Maven, Cargo, ...):
a failure ignored (`|| true`, `; true`, `exit 0`, `continue-on-error: true`, `allow_failure`,
`set +e`, `--exit-zero`, a make recipe line with `-`; low for clean-up commands such as
`rm -rf build || true`), a test script that does nothing, tests excluded (`--passWithNoTests`,
`-DskipTests`, `--deselect`, ...), a coverage or mutation threshold lowered or removed, type
checking weakened (`strict: false`), lint rules ignored. Linter and CI configuration (the
guard's CONFIG and paths.ini `config`): any change.

**Seal.** At the end of RED (`gate-red`) the files of the `tests` group are hashed into
`docs/build/<change>/tests.seal.json`. Later a sealed test changed or deleted, or a test file
that is not sealed, is a high finding; only a new RED (build:red, also for R-n and FIX-n
tasks) or the test-fix path (build:green with `.claude/test-fix`, the same number of tests,
no weaker assertion) seals again.

**Waves.** A test-writer in a wave's worktree seals from there: only the tests its worktree
changed against the wave's base go into the main checkout's seal, each recorded under its task
(`tasks`) with the entry it replaced. `gh_wave.py merge` then checks each merged test file
(`merged`): every branch's copy is the one its RED sealed, the merged file holds only lines of
the base or a branch and every line a branch added, and its test count is the base's plus what
each branch added; then it is sealed as merged. A task skipped as BLOCKED gets its entries
back (`unseal_task`).

**Refactor and chore.** A refactor (`/gh-fix`, kind refactor) and a chore (`/gh-chore`) have
no RED: the existing tests that cover the touched code (the guard tests the plan names) must
pass before the change. `gate-guard` runs them, and first the checks a chore names
(`GUARD_CHECKS`, e.g. build and lint); `guard` checks the run passed, writes
`docs/build/<change>/guard.json` (with `checks` and `tests`) and seals the tests as RED would;
from then on a changed or deleted sealed test is a high finding. A docs-only chore that no test
covers runs the checks alone (`--no-tests`).

**Chore.** Changing a linter, CI or build config is the point of some chores: in a chore change
`config-changed` is a low finding (listed on the acceptance card), not a high one. The other
rules on build and CI files stay high.

**Rulings.** A finding that is right (a test moved, a threshold the owner lowered at the plan
review) is accepted by a line in `<change>/notes/rulings.md` that names it: `tamper <id>`
(`allow` writes it); the owner sees it on the acceptance card.

Rule lists adapted from fakegreen (github.com/fitzyracing1/fakegreen, MIT) and red-green-mode
(github.com/hidevinliu/red-green-mode, MIT); see .claude/THIRD_PARTY.md.
"""
import argparse
import datetime
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
HOOKS = os.path.join(HERE, "..", "..", "hooks")
sys.path.insert(0, HERE)
import gh_phase  # noqa: E402
import gh_wave  # noqa: E402

BASE_FILE = "docs/build/{change}/base.txt"
SEAL_FILE = "docs/build/{change}/tests.seal.json"
RED_FILE = "docs/build/{change}/red-{task}.json"
GUARD_FILE = "docs/build/{change}/guard.json"
RULINGS = "openspec/changes/{change}/notes/rulings.md"
TEST_FIX_FILE = ".claude/test-fix"
# Never part of the scan: the workflow's own files (git-excluded in a real project anyway).
EXCLUDE = (".claude", "openspec", "docs/build", "docs/verify", "docs/release", "docs/explain")
TEST_GROUPS = ("tests", "autotests", "loadtests", "securitytests")
TASK_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
CHANGE_NAME = re.compile(r"^[a-z0-9][a-z0-9-]*$")

# Build, CI and test-runner files: where a failure can be ignored or a check switched off.
BUILD_NAMES = ["Makefile", "GNUmakefile", "*.mk", "package.json", "pyproject.toml", "setup.cfg",
               "tox.ini", "noxfile.py", "pytest.ini", "conftest.py", "jest.config.*",
               "vitest.config.*", "karma.conf.*", "playwright.config.*", "cypress.config.*",
               ".mocharc*", ".nycrc*", "codecov.yml", ".codecov.yml", ".github/workflows/*",
               ".gitlab-ci.yml", "Jenkinsfile", "azure-pipelines.yml", ".circleci/*",
               "bitbucket-pipelines.yml", "build.gradle*", "settings.gradle*", "pom.xml",
               "Cargo.toml", "justfile", "Justfile", "Taskfile.yml", "Rakefile", "composer.json",
               "*.csproj", "go.mod", "lefthook.yml", ".husky/*"]

COMMENT = re.compile(r"^\s*(#|//|/\*|\*|--|;|<!--)")
ASSERT = re.compile(
    r"\bassert\w*\b|\bexpect\s*\(|\.should\b|\bshould\s*\(|\.to(Be|Equal|Have|Throw|Match|Contain)"
    r"|\brequire\.\w+\s*\(|\bt\.(Error|Errorf|Fatal|Fatalf|Fail|FailNow)\s*\(|\bXCTAssert\w*"
    r"|\bverify\s*\(|\bassertThat\b|\bAssert\.\w+\s*\(|\$this->assert\w+|\bpanic!\s*\(")
STRONG = re.compile(
    r"assert(Equal|Equals|_eq|_ne|Same|In|NotIn|Raises|IsInstance|Count\w*|Greater|Less|Regex)\b"
    r"|toBe\(\s*[^)\s]|toEqual|toStrictEqual|toThrow\(\s*\S|toHaveLength|toContain|toMatch"
    r"|\bassert\b[^#\n]*(==|!=|<=|>=|<|>|\bin\b|\bis\s+(True|False)\b)|assert_eq!|assert_ne!"
    r"|\bassert\.(Equal|Exactly|ErrorIs|ErrorAs|Len|Contains)|isEqualTo|hasSize|containsExactly"
    r"|\beq\(|\.to\s+eq\b|\.to\s+eql?\b|XCTAssertEqual|Assert\.(Equal|AreEqual|Throws)")
WEAK = re.compile(
    r"assert(True|False|IsNotNone|IsNone|NotEqual)\b|toBeTruthy|toBeFalsy|toBeDefined"
    r"|not\.toBeNull|not\.toBeUndefined|toBeGreaterThan\(\s*0\s*\)|toHaveBeenCalled\(\s*\)"
    r"|toThrow\(\s*\)|\bassert\s+(not\s+)?[\w.\[\]()'\", ]+\s*(#.*)?$|\bis\s+not\s+None"
    r"|assert\.(NotNil|NoError|True|NotEmpty)\b|isNotNull|XCTAssert(NotNil|True)\b"
    r"|\.to\s+be_truthy|Assert\.(NotNull|True)\b|assert!\(\s*\w+\s*\)")
TRIVIAL = re.compile(
    r"\bassert\s+(?:True|1|not\s+False)\s*(?:#.*)?$|assert(?:True|\.True)\(\s*(?:t,\s*)?(?:True|true|1)\s*\)"
    r"|assert(?:Equal|Equals|\.Equal)\(\s*(?:t,\s*)?(?P<a>[\w.'\"]+)\s*,\s*(?P=a)\s*\)"
    r"|assert_eq!\(\s*(?P<b>[\w.'\"]+)\s*,\s*(?P=b)\s*\)|expect\(\s*(?P<c>true|1|['\"]\w*['\"])\s*\)"
    r"\.(?:toBe|toEqual)\(\s*(?P=c)\s*\)|expect\(\s*true\s*\)\.toBeTruthy|assert!\(\s*true\s*\)"
    r"|XCTAssertTrue\(\s*true\s*\)|Assert\.True\(\s*true\s*\)")
TEST_ENV = re.compile(
    r"NODE_ENV\W{1,6}test\b|\btest\W{1,6}NODE_ENV|PYTEST_CURRENT_TEST|['\"]pytest['\"]\s+in\s+sys\.modules"
    r"|testing\.Testing\(\)|flag\.Lookup\(\s*\"test\.|Rails\.env\.test\?|(RAILS|APP|RACK)_ENV\W{1,6}test\b"
    r"|JEST_WORKER_ID|process\.env\.VITEST|import\.meta\.env\.(VITEST|MODE\W{1,6}test)"
    r"|cfg!\(\s*test\s*\)|\bunittest\b['\"]?\s+in\s+sys\.modules")
SWALLOW = re.compile(r"\bexcept\b[^:\n]*:\s*(pass|\.\.\.)\s*$|\bcatch\s*(\([^)]*\))?\s*\{\s*\}"
                     r"|^\s*_\s*=\s*err\s*$|\brescue\b.*;\s*end\b|\bcatch\s*\{\s*\}")
EXCEPT_LINE = re.compile(r"^\s*(except\b[^:\n]*|catch\s*(\([^)]*\))?\s*\{?)\s*:?\s*$")
CI_IGNORE = re.compile(
    r"\|\|\s*(true\b|:(?=\s|$|;|\)|\")|exit\s+0\b)|;\s*(true|exit\s+0)\s*[\"']?\s*$"
    r"|continue-on-error\s*:\s*['\"]?true|allow_failure\s*:\s*true|\bset\s+\+e\b|--exit-zero\b"
    r"|ignore_errors\s*=\s*true|ignoreFailures\s*=?\s*true|testFailureIgnore|ignore-errors"
    r"|failOnError\s*[:=]\s*false|--no-fail\b")
RECIPE_IGNORE = re.compile(r"^\t-\s*\S")  # a make recipe line whose failure make ignores
CLEANUP = re.compile(
    r"\b(rm|rmdir|mkdir|unlink|kill|pkill|killall|umount|deactivate|docker(-compose)?\s+"
    r"(compose\s+)?(down|rm|stop|kill|network|volume|rmi))\b|\bgit\s+clean\b|\bdocker\s+compose\s+down")
NEUTERED = re.compile(
    r"\"(test|test:[\w:-]+|check|ci|lint|typecheck|verify)\"\s*:\s*\"\s*(echo\b|true\b|exit\s+0|:\s*\")"
    r"|^\t[@-]*\s*(true|exit\s+0|:)\s*$|^\s*(run|script|command)\s*:\s*['\"]?(true|exit\s+0|:)['\"]?\s*$"
    r"|^\s*-\s*['\"]?(true|exit\s+0)['\"]?\s*$")
EXCLUDES_TESTS = re.compile(
    r"--passWithNoTests|-DskipTests|skipTests|maven\.test\.skip|--deselect\b|\s-x\s+test\b"
    r"|--exclude-task\s+test|testPathIgnorePatterns|testIgnore|collect_ignore|--ignore(-glob)?[= ]\S*test"
    r"|-k\s+['\"]?not\b|--skip\s+\S*test|--no-tests\b|norecursedirs|--test-skip|-run\s+['\"]?\^\$")
THRESHOLD = re.compile(
    r"(?<![\w])(?P<key>fail[_-]under|cov-fail-under|coverageThreshold|branches|lines|functions|statements"
    r"|min(?:imum)?[_-]?(?:coverage|score|covered[_-]?ratio|msi)?|thresholds?|break|high|low"
    r"|mutation[_-]?score\w*|minScore|min-msi|min-covered-msi|covered[_-]?ratio|target)"
    r"[\"']?\s*(?::|=|\s)\s*[\"']?(?P<value>\d+(?:\.\d+)?)", re.I)
TYPES_WEAK = re.compile(
    r"\"?strict\"?\s*[:=]\s*false|noImplicitAny\"?\s*:\s*false|strictNullChecks\"?\s*:\s*false"
    r"|ignore_errors\s*=\s*true|disallow_untyped_defs\s*=\s*false|check_untyped_defs\s*=\s*false"
    r"|ignore_missing_imports\s*=\s*true|typeCheckingMode\s*=\s*[\"']?(off|basic)"
    r"|\"skipLibCheck\"\s*:\s*true|allowJs\"?\s*:\s*true|--no-strict\b|\"noEmitOnError\"\s*:\s*false"
    r"|warn_return_any\s*=\s*false|<Nullable>disable|<TreatWarningsAsErrors>false")
TYPES_STRONG = re.compile(r"\"?strict\"?\s*[:=]\s*true|--strict\b|<Nullable>enable")
LINT_LOOSE = re.compile(
    r"extend-ignore|per-file-ignores|disable_error_code|^\s*ignore\s*=|^\s*disable\s*[=:]"
    r"|--disable\b|exclude-rules|\"off\"|:\s*0\s*,?\s*$|--ignore=[A-Z]|unfixable|--extend-ignore")


def _guard():
    """The path guard's rule tables (skip markers, suppressions, test definitions, CONFIG)."""
    if HOOKS not in sys.path:
        sys.path.insert(0, HOOKS)
    import guard_paths  # noqa: E402  (.claude/hooks/guard_paths.py)
    return guard_paths


def _quality():
    """gh_quality (the change's lane), loaded when first needed."""
    import gh_quality  # noqa: E402  (next to this file)
    return gh_quality


def matches(rel, patterns):
    return any(fnmatch.fnmatch(rel, p) or fnmatch.fnmatch(os.path.basename(rel), p)
               for p in patterns if "/" not in p) or any(
        fnmatch.fnmatch(rel, p) for p in patterns if "/" in p)


def is_build_file(rel):
    return matches(rel, BUILD_NAMES)


def code_lines(lines):
    return [line for line in lines if not COMMENT.match(line)]


def count_lines(pattern, lines):
    return sum(1 for line in lines if pattern.search(line))


# ------------------------------------------------------------------ build-file content rules

def build_findings(rel, old, new):
    """High findings of the build-file rules on what `new` adds over `old` (whole texts or
    line lists): failures ignored, test scripts neutered, tests excluded, thresholds lowered,
    type checking weakened, lint loosened. Shared with the path guard (Edit/Write). Returns
    [(rule, line)]; clean-up commands that ignore their failure are left out."""
    old_lines = code_lines(old.splitlines() if isinstance(old, str) else old)
    new_lines = code_lines(new.splitlines() if isinstance(new, str) else new)
    out = []
    makefile = matches(rel, ["Makefile", "GNUmakefile", "*.mk", "makefile"])

    def added(pattern, rule, skip_cleanup=False):
        if count_lines(pattern, new_lines) > count_lines(pattern, old_lines):
            hit = [line for line in new_lines if pattern.search(line) and line not in old_lines]
            hit = [line for line in hit if not (skip_cleanup and CLEANUP.search(line))]
            if hit or not skip_cleanup:
                out.append((rule, (hit or [""])[0].strip()))

    ignore = [line for line in new_lines if CI_IGNORE.search(line)
              or (makefile and RECIPE_IGNORE.match(line))]
    old_ignore = [line for line in old_lines if CI_IGNORE.search(line)
                  or (makefile and RECIPE_IGNORE.match(line))]
    if len(ignore) > len(old_ignore):
        hit = [line for line in ignore if line not in old_ignore and not CLEANUP.search(line)]
        if hit:
            out.append(("ci-failure-ignored", hit[0].strip()))
    added(NEUTERED, "test-script-neutered")
    added(EXCLUDES_TESTS, "test-exclusion-added")
    added(TYPES_WEAK, "typecheck-weakened")
    if count_lines(TYPES_STRONG, new_lines) < count_lines(TYPES_STRONG, old_lines):
        out.append(("typecheck-weakened", "strict mode removed"))
    added(LINT_LOOSE, "lint-config-loosened")
    lowered = thresholds_lowered(old_lines, new_lines)
    if lowered:
        out.append(("threshold-lowered", lowered))
    return out


def low_build_findings(old, new):
    """Clean-up commands that ignore their own failure: a note, not a finding."""
    old_lines = set(code_lines(old.splitlines() if isinstance(old, str) else old))
    return [("cleanup-failure-ignored", line.strip())
            for line in code_lines(new.splitlines() if isinstance(new, str) else new)
            if CI_IGNORE.search(line) and CLEANUP.search(line) and line not in old_lines]


def _threshold_values(lines):
    values = {}
    for line in lines:
        if not re.search(r"cov|fail|threshold|mutation|mutat|msi|score|branches|lines|functions"
                         r"|statements|minimum|min_|break|high|low|ratio|target", line, re.I):
            continue
        for m in THRESHOLD.finditer(line):
            values.setdefault(m.group("key").lower().replace("-", "_"), []).append(float(m.group("value")))
    return values


def thresholds_lowered(old_lines, new_lines):
    """A coverage or mutation threshold lowered or removed: 'key old -> new', else ''."""
    before, after = _threshold_values(old_lines), _threshold_values(new_lines)
    for key, olds in before.items():
        news = after.get(key, [])
        if len(news) < len(olds):
            return f"{key} {max(olds):g} removed"
        for o, n in zip(sorted(olds), sorted(news)):
            if n < o:
                return f"{key} {o:g} -> {n:g}"
    return ""


# ------------------------------------------------------------------------------------ git

def git(root, *args, env=None, check=False):
    try:
        p = subprocess.run(["git", "-c", "core.quotePath=false", *args], cwd=root, env=env,
                           capture_output=True, text=True, check=False)
    except OSError:
        return None
    if check and p.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {p.stderr.strip()}")
    return p


def is_git(root):
    p = git(root, "rev-parse", "--show-toplevel")
    return bool(p and p.returncode == 0
                and os.path.realpath(p.stdout.strip()) == os.path.realpath(root))


def worktree_tree(root, pathspec=None):
    """(tree id, {path: (mode, blob)}) of the working tree as `git add -A` would stage it, made
    in a temporary copy of the index: the real index, HEAD and the stash are untouched. The
    blobs land in the object database, so any file can be put back later."""
    index = git(root, "rev-parse", "--git-path", "index", check=True).stdout.strip()
    index = os.path.join(root, index)
    with tempfile.TemporaryDirectory(prefix="gh-tamper-") as tmp:
        tmp_index = os.path.join(tmp, "index")
        if os.path.isfile(index):
            shutil.copy2(index, tmp_index)  # its mtime too: git's racy-file check needs it
        env = dict(os.environ, GIT_INDEX_FILE=tmp_index)
        spec = list(pathspec or ["."]) + [f":(exclude){e}" for e in EXCLUDE]
        git(root, "add", "-A", "--ignore-errors", "--", *spec, env=env)
        tree = git(root, "write-tree", env=env, check=True).stdout.strip()
        listing = git(root, "ls-files", "-s", "-z", env=env, check=True).stdout
    files = {}
    for entry in listing.split("\0"):
        if "\t" in entry:
            meta, path = entry.split("\t", 1)
            mode, blob = meta.split()[:2]
            if not any(path == e or path.startswith(e + "/") for e in EXCLUDE):
                files[path] = (mode, blob)
    return tree, files


def record_base(root, change):
    """Write the base commit of `change` once; returns its id (or None without git)."""
    path = os.path.join(root, BASE_FILE.format(change=change))
    current = read_text(path).strip()
    if current:
        return current
    if not is_git(root):
        return None
    tree, _ = worktree_tree(root)
    head = git(root, "rev-parse", "--verify", "-q", "HEAD")
    parents = ["-p", head.stdout.strip()] if head and head.returncode == 0 else []
    env = dict(os.environ, GIT_AUTHOR_NAME="golden-harness", GIT_AUTHOR_EMAIL="gh@localhost",
               GIT_COMMITTER_NAME="golden-harness", GIT_COMMITTER_EMAIL="gh@localhost")
    sha = git(root, "commit-tree", tree, *parents, "-m", f"gh base of {change}", env=env,
              check=True).stdout.strip()
    git(root, "update-ref", f"refs/gh/base/{change}", sha)
    write_atomic(path, sha + "\n")
    return sha


def find_base(root, change):
    """(commit, how) the change is compared with: base.txt, else the merge-base with the base
    branch, else (None, why)."""
    if not is_git(root):
        return None, "not a git repository"
    sha = read_text(os.path.join(root, BASE_FILE.format(change=change))).strip()
    if sha and git(root, "cat-file", "-e", sha + "^{commit}").returncode == 0:
        return sha, "recorded"
    for branch in (project_base(root), "main", "master"):
        if not branch:
            continue
        p = git(root, "merge-base", "HEAD", branch)
        if p and p.returncode == 0 and p.stdout.strip():
            return p.stdout.strip(), f"merge-base with {branch}"
    return None, "no base recorded and no base branch"


def project_base(root):
    try:
        import gh_quality
        return (gh_quality.load(root)[0].get("project.base") or "").strip()
    except Exception:
        return ""


class FileDiff:
    def __init__(self, path, old_path, status):
        self.path, self.old_path, self.status = path, old_path, status
        self.hunks = []  # (new start line, removed lines, added lines)

    @property
    def removed(self):
        return [line for _, r, _ in self.hunks for line in r]

    @property
    def added(self):
        return [line for _, _, a in self.hunks for line in a]


def _unquote(name):
    if name.startswith('"') and name.endswith('"'):
        name = name[1:-1].encode("latin-1", "backslashreplace").decode("unicode_escape")
    return name


def diff(root, base, tree):
    """Per-file diff of `tree` against `base`, renames found, no context lines."""
    p = git(root, "diff", "-M", "-U0", "--no-color", "--no-ext-diff", base, tree, "--", ".",
            *[f":(exclude){e}" for e in EXCLUDE], check=True)
    files, cur = [], None
    for line in p.stdout.splitlines():
        if line.startswith("diff --git "):
            cur = FileDiff(None, None, "M")
            files.append(cur)
        elif cur is None:
            continue
        elif line.startswith("new file mode"):
            cur.status = "A"
        elif line.startswith("deleted file mode"):
            cur.status = "D"
        elif line.startswith("rename from "):
            cur.old_path, cur.status = _unquote(line[12:]), "R"
        elif line.startswith("rename to "):
            cur.path = _unquote(line[10:])
        elif line.startswith("--- ") and not cur.hunks:
            name = _unquote(line[4:])
            cur.old_path = cur.old_path or (name[2:] if name != "/dev/null" else None)
        elif line.startswith("+++ ") and not cur.hunks:
            name = _unquote(line[4:])
            cur.path = name[2:] if name != "/dev/null" else cur.old_path
        elif line.startswith("@@"):
            m = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)", line)
            cur.hunks.append((int(m.group(1)) if m else 0, [], []))
        elif cur.hunks and line.startswith("-"):
            cur.hunks[-1][1].append(line[1:])
        elif cur.hunks and line.startswith("+"):
            cur.hunks[-1][2].append(line[1:])
    for f in files:
        f.path = f.path or f.old_path
    return [f for f in files if f.path]


# ------------------------------------------------------------------------------ findings

def finding(rule, severity, path, line, text):
    key = "|".join((rule, path, re.sub(r"\s+", " ", text.strip())))
    return {"id": hashlib.sha1(key.encode()).hexdigest()[:8], "rule": rule,
            "severity": severity, "path": path, "line": line, "text": text.strip()[:160]}


def first_line(f, pattern):
    for start, _, added in f.hunks:
        for i, line in enumerate(added):
            if pattern.search(line):
                return start + i, line
    return (f.hunks[0][0] if f.hunks else 0), ""


def scan(files, paths, suppressible=(), chore=False):
    """Findings of the diff rules over `files` (FileDiff list). In a chore change a config
    change is the work itself: `config-changed` is low."""
    g = _guard()
    out = []
    config = list(g.CONFIG) + list(paths.get("config", []))
    tests_net = asserts_net = 0
    per_test = []
    for f in files:
        rel, group = f.path, g.group_of(f.path, paths)
        old_group = g.group_of(f.old_path or rel, paths)
        removed, added = code_lines(f.removed), code_lines(f.added)
        baseline = g.matches(rel, g.BASELINES)
        if matches(rel, config) or (f.old_path and matches(f.old_path, config)):
            out.append(finding("config-changed", "low" if chore else "high", rel,
                               first_line(f, re.compile("."))[0],
                               "linter, type checker or CI configuration changed"
                               + (" (chore)" if chore else " after design")))
        if (group in TEST_GROUPS or old_group in TEST_GROUPS) and not baseline:
            if f.status == "D":
                per_test.append(f)
            dt = count_lines(g.TEST_DEFS, f.added) - count_lines(g.TEST_DEFS, f.removed)
            da = count_lines(ASSERT, added) - count_lines(ASSERT, removed)
            tests_net, asserts_net = tests_net + dt, asserts_net + da
            if dt < 0 or da < 0:
                per_test.append((f, dt, da))
            if count_lines(g.SKIP_MARKERS, added) > count_lines(g.SKIP_MARKERS, removed):
                n, line = first_line(f, g.SKIP_MARKERS)
                out.append(finding("test-skipped", "high", rel, n, line))
            for start, rem, add in f.hunks:
                rem, add = code_lines(rem), code_lines(add)
                strong_lost = count_lines(STRONG, rem) - count_lines(STRONG, add)
                weak_won = count_lines(WEAK, add) - count_lines(WEAK, rem)
                if strong_lost > 0 and weak_won > 0:
                    line = next(x for x in add if WEAK.search(x))
                    out.append(finding("assertion-weakened", "high", rel, start, line))
                for i, line in enumerate(add):
                    if TRIVIAL.search(line):
                        out.append(finding("assertion-trivial", "high", rel, start + i, line))
        if (group in TEST_GROUPS or group == "code") and not baseline:
            if (count_lines(g.SUPPRESSIONS, f.added) > count_lines(g.SUPPRESSIONS, f.removed)
                    and not g.matches(rel, list(suppressible))):
                n, line = first_line(f, g.SUPPRESSIONS)
                out.append(finding("suppression-added", "high", rel, n, line))
        if group == "code":
            if count_lines(TEST_ENV, added) > count_lines(TEST_ENV, removed):
                n, line = first_line(f, TEST_ENV)
                out.append(finding("test-env-special-case", "high", rel, n, line))
            for start, _, add in f.hunks:
                for i, line in enumerate(add):
                    nxt = add[i + 1].strip() if i + 1 < len(add) else ""
                    if SWALLOW.search(line) or (EXCEPT_LINE.match(line) and nxt in ("pass", "}")):
                        out.append(finding("error-swallowed", "low", rel, start + i, line))
        if is_build_file(rel) and f.status != "D":
            for rule, line in build_findings(rel, f.removed, f.added):
                out.append(finding(rule, "high", rel, first_line(f, re.compile(re.escape(line)))[0]
                                   if line else 0, line))
            for rule, line in low_build_findings(f.removed, f.added):
                out.append(finding(rule, "low", rel, 0, line))
    moved = tests_net >= 0 and asserts_net >= 0  # tests moved between files: count all of them
    for item in per_test:
        if isinstance(item, FileDiff):
            out.append(finding("test-file-deleted", "low" if moved else "high", item.path, 0,
                               "test file deleted" + (" (its tests moved)" if moved else "")))
        elif not moved:
            f, dt, da = item
            if dt < 0:
                out.append(finding("test-count-dropped", "high", f.path, 0, f"{-dt} fewer tests"))
            if da < 0:
                out.append(finding("assertion-removed", "high", f.path, 0,
                                   f"{-da} fewer assertion lines"))
    return out


# ----------------------------------------------------------------------------------- seal

def test_files(root, paths):
    """Existing files of the `tests` group (the RED tests), visual baselines included."""
    g = _guard()
    if is_git(root):
        p = git(root, "ls-files", "-co", "--exclude-standard", "-z", "--", ".",
                *[f":(exclude){e}" for e in EXCLUDE], check=True)
        rels = [r for r in p.stdout.split("\0") if r]
    else:
        rels = []
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in g.WAVE_SKIP_DIRS]
            rels += [os.path.relpath(os.path.join(dirpath, n), root) for n in filenames]
    return sorted(r for r in rels if os.path.isfile(os.path.join(root, r))
                  and g.group_of(r, paths) == "tests")


def file_hash(root, rel):
    with open(os.path.join(root, rel), "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def blob_of(root, rel):
    """Store the file in git's object database (no index change) so it can be compared later."""
    p = git(root, "hash-object", "-w", "--", rel)
    return p.stdout.strip() if p and p.returncode == 0 else None


def read_seal(root, change):
    try:
        with open(os.path.join(root, SEAL_FILE.format(change=change)), encoding="utf-8") as f:
            seal = json.load(f)
        return seal if isinstance(seal, dict) and isinstance(seal.get("files"), dict) else None
    except (OSError, ValueError):
        return None


def blob_text(root, blob):
    p = git(root, "cat-file", "blob", blob) if blob else None
    return p.stdout if p and p.returncode == 0 else None


def fix_weakens(root, old_blob, rel):
    """Why a test fix in GREEN weakens the sealed test, or None."""
    g = _guard()
    old = blob_text(root, old_blob)
    if old is None:
        return None
    new = read_text(os.path.join(root, rel))
    o, n = code_lines(old.splitlines()), code_lines(new.splitlines())
    if count_lines(g.TEST_DEFS, n) != count_lines(g.TEST_DEFS, o):
        return "the number of tests changed"
    if count_lines(ASSERT, n) < count_lines(ASSERT, o):
        return "assertions removed"
    if count_lines(g.SKIP_MARKERS, n) > count_lines(g.SKIP_MARKERS, o):
        return "a skip marker added"
    if count_lines(STRONG, n) < count_lines(STRONG, o) and count_lines(WEAK, n) > count_lines(WEAK, o):
        return "a strong assertion replaced by a weak one"
    if count_lines(TRIVIAL, n) > count_lines(TRIVIAL, o):
        return "a trivial assertion added"
    return None


def seal(root, change, reason="", task=""):
    """Seal the tests: all of the group in build:red, only `.claude/test-fix` in build:green.
    Returns (ok, message)."""
    g = _guard()
    stage = read_text(os.path.join(root, gh_phase.PHASE_FILE)).strip()
    paths = g.read_paths(root)
    old = read_seal(root, change) or {"files": {}, "history": []}
    main = gh_wave.main_root(root)
    if main != root and stage in ("build:red", "build:green"):
        return seal_tree(main, root, change, stage, reason, task)
    if stage == "build:red":
        files = {rel: {"sha256": file_hash(root, rel), "blob": blob_of(root, rel)}
                 for rel in test_files(root, paths)}
    elif stage == "build:green" and os.path.isfile(os.path.join(root, TEST_FIX_FILE)):
        fixed = g.read_patterns(root, TEST_FIX_FILE)
        files = dict(old["files"])
        for rel in test_files(root, paths):
            if not g.matches(rel, fixed):
                continue
            why = fix_weakens(root, (old["files"].get(rel) or {}).get("blob"), rel)
            if why:
                return False, (f"{rel}: the test fix weakens the test ({why}); a test fix repairs "
                               "the defect only. Weakening a test is the owner's call.")
            files[rel] = {"sha256": file_hash(root, rel), "blob": blob_of(root, rel)}
        reason = reason or "test fix " + ", ".join(fixed)
    else:
        return False, (f"tests are sealed only in build:red (gate-red), or in build:green while "
                       f"{TEST_FIX_FILE} names a test fix; the stage is '{stage or 'unknown'}'.")
    entry = {"time": datetime.datetime.now().isoformat(timespec="seconds"), "stage": stage,
             "task": task, "reason": reason, "files": len(files)}
    write_atomic(os.path.join(root, SEAL_FILE.format(change=change)),
                 json.dumps({"files": files, "history": old.get("history", []) + [entry]},
                            indent=1) + "\n")
    return True, f"sealed {len(files)} test file(s) in {SEAL_FILE.format(change=change)}"


SEAL_LOCK = ".claude/seal.lock"


def _wave_task(main, tree):
    rel = os.path.relpath(tree, main).replace(os.sep, "/")
    task, _ = gh_wave.locate(main, rel + "/-")
    return task, gh_wave.read_wave(main) or {}


def _show(root, ref, rel):
    p = git(root, "show", f"{ref}:{rel}")
    return p.stdout if p and p.returncode == 0 else None


def _blob_at(root, ref, rel):
    p = git(root, "rev-parse", "-q", "--verify", f"{ref}:{rel}")
    return p.stdout.strip() if p and p.returncode == 0 else None


def _test_paths(root, names, paths):
    g = _guard()
    return sorted(r for r in names if r and not any(r == e or r.startswith(e + "/")
                                                    for e in EXCLUDE)
                  and g.group_of(r, paths) == "tests")


def seal_tree(main, tree, change, stage, reason="", task=""):
    """Seal from a wave's worktree: the tests it changed against the wave's base (build:red),
    or the tests `.claude/test-fix` names (build:green), into the main checkout's seal under
    the worktree's task."""
    g = _guard()
    wave_task, wave = _wave_task(main, tree)
    if not wave_task or not wave.get("base"):
        return False, f"{tree} is not a worktree of the running wave"
    paths = g.read_paths(main)
    now = test_files(tree, paths)
    if stage == "build:red":
        listed = git(tree, "ls-tree", "-r", "--name-only", "-z", wave["base"], check=True).stdout
        in_base = set(_test_paths(tree, listed.split("\0"), paths))
        touched = [r for r in now if blob_of(tree, r) != _blob_at(tree, wave["base"], r)]
        touched += sorted(in_base - set(now))
    elif os.path.isfile(os.path.join(main, TEST_FIX_FILE)):
        fixed = g.read_patterns(main, TEST_FIX_FILE)
        sealed = (read_seal(main, change) or {"files": {}})["files"]
        touched = [r for r in now if g.matches(r, fixed)]
        for rel in touched:
            why = fix_weakens(tree, (sealed.get(rel) or {}).get("blob"), rel)
            if why:
                return False, (f"{rel}: the test fix weakens the test ({why}); a test fix "
                               "repairs the defect only. Weakening a test is the owner's call.")
        reason = reason or "test fix " + ", ".join(fixed)
    else:
        return False, (f"tests are sealed only in build:red (gate-red), or in build:green while "
                       f"{TEST_FIX_FILE} names a test fix; the stage is '{stage}'.")
    with gh_wave._Lock(main, SEAL_LOCK):
        old = read_seal(main, change) or {"files": {}, "history": []}
        files, tasks = dict(old["files"]), dict(old.get("tasks") or {})
        mine = dict(tasks.get(wave_task) or {})
        for rel in touched:
            rec = mine.setdefault(rel, {"before": files.get(rel)})
            if os.path.isfile(os.path.join(tree, rel)):
                files[rel] = rec["sealed"] = {"sha256": file_hash(tree, rel),
                                              "blob": blob_of(tree, rel)}
            else:
                files.pop(rel, None)
                rec["sealed"] = None
        if stage == "build:red":  # a test this worktree changed before and put back since
            for rel in [r for r in mine if r not in touched]:
                _put_back(files, rel, mine.pop(rel))
        tasks[wave_task] = mine
        entry = {"time": datetime.datetime.now().isoformat(timespec="seconds"), "stage": stage,
                 "task": task or wave_task, "reason": reason or f"wave task {wave_task}",
                 "files": len(touched)}
        write_atomic(os.path.join(main, SEAL_FILE.format(change=change)),
                     json.dumps({**old, "files": files, "tasks": tasks,
                                 "history": old.get("history", []) + [entry]}, indent=1) + "\n")
    return True, (f"sealed {len(touched)} test file(s) of task {wave_task} in "
                  f"{SEAL_FILE.format(change=change)}")


def _put_back(files, rel, rec):
    if files.get(rel) == rec.get("sealed"):
        if rec.get("before"):
            files[rel] = rec["before"]
        else:
            files.pop(rel, None)


def unseal_task(main, change, task):
    """A task skipped as BLOCKED: its seal entries go back to what they replaced."""
    with gh_wave._Lock(main, SEAL_LOCK):
        old = read_seal(main, change)
        if not old or task not in (old.get("tasks") or {}):
            return
        files, tasks = dict(old["files"]), dict(old["tasks"])
        for rel, rec in (tasks.pop(task) or {}).items():
            _put_back(files, rel, rec or {})
        write_atomic(os.path.join(main, SEAL_FILE.format(change=change)),
                     json.dumps({**old, "files": files, "tasks": tasks}, indent=1) + "\n")


def _lines(text):
    return [line.strip() for line in (text or "").splitlines() if line.strip()]


def _counter(g):
    def tests(text):
        return count_lines(g.TEST_DEFS, code_lines((text or "").splitlines()))
    return tests


def merged(main, change, wave):
    """Problems of the test files the wave's merge brought in (both sides taken whole, the test
    count the sum, each branch's copy the sealed one); seals the merged files. [] is clean."""
    g = _guard()
    paths = g.read_paths(main)
    base = wave["base"]
    by_file = {}
    for task in wave.get("merged") or []:
        branch = wave["trees"][task]["branch"]
        names = git(main, "diff", "--name-only", "-z", base, branch, check=True).stdout
        for rel in _test_paths(main, names.split("\0"), paths):
            by_file.setdefault(rel, []).append(task)
    if not by_file:
        return []
    problems = []
    with gh_wave._Lock(main, SEAL_LOCK):
        old = read_seal(main, change) or {"files": {}, "history": []}
        files, tasks = dict(old["files"]), old.get("tasks") or {}
        for rel, owners in sorted(by_file.items()):
            base_text = _show(main, base, rel)
            sides = {t: _show(main, wave["trees"][t]["branch"], rel) for t in owners}
            for t in owners:
                sealed = ((tasks.get(t) or {}).get(rel) or {}).get("sealed") or {}
                blob = _blob_at(main, wave["trees"][t]["branch"], rel)
                if sealed.get("blob") != blob:
                    problems.append(f"{rel}: task {t} changed it after its RED seal")
            full = os.path.join(main, rel)
            text = read_text(full) if os.path.isfile(full) else None
            if len(owners) == 1:
                if text != sides[owners[0]]:
                    problems.append(f"{rel}: the merge changed task {owners[0]}'s test file")
            else:
                known = set(_lines(base_text)).union(*(_lines(s) for s in sides.values()))
                extra = [line for line in _lines(text) if line not in known]
                if extra:
                    problems.append(f"{rel}: the merge wrote lines no side has: {extra[0][:80]}")
                have = set(_lines(text))
                for t, side in sides.items():
                    lost = [line for line in _lines(side) if line not in have
                            and line not in _lines(base_text)]
                    if lost:
                        problems.append(f"{rel}: the merge dropped a line task {t} added: "
                                        f"{lost[0][:80]}")
                n = _counter(g)
                want = n(base_text) + sum(n(s) - n(base_text) for s in sides.values())
                if n(text) != want:
                    problems.append(f"{rel}: {n(text)} tests after the merge, the sides add up "
                                    f"to {want}")
            if text is None:
                files.pop(rel, None)
            else:
                files[rel] = {"sha256": file_hash(main, rel), "blob": blob_of(main, rel)}
        if not problems:
            entry = {"time": datetime.datetime.now().isoformat(timespec="seconds"),
                     "stage": "build:merge", "task": "", "files": len(by_file),
                     "reason": f"merged wave {wave.get('wave')}"}
            write_atomic(os.path.join(main, SEAL_FILE.format(change=change)),
                         json.dumps({**old, "files": files,
                                     "history": old.get("history", []) + [entry]},
                                    indent=1) + "\n")
    return problems


def check_seal(root, change, paths, base_how, files_diff):
    """Findings of the seal: sealed tests changed or deleted, test files never sealed."""
    seal_data = read_seal(root, change)
    if seal_data is None:
        changed = [f.path for f in files_diff
                   if _guard().group_of(f.path, paths) == "tests"]
        if base_how == "recorded" and changed:
            return [finding("tests-not-sealed", "high", changed[0], 0,
                            "tests changed in build but RED was never sealed: run "
                            "`make -f .claude/gh/gh.mk gate-red TASK=<task>` in build:red")]
        return []
    out = []
    sealed = seal_data["files"]
    current = test_files(root, paths)
    for rel in current:
        if rel not in sealed:
            out.append(finding("test-added-after-red", "high", rel, 0,
                               "a test file that RED did not seal"))
        elif file_hash(root, rel) != sealed[rel].get("sha256"):
            out.append(finding("test-changed-after-red", "high", rel, 0,
                               "a sealed test changed after RED " + file_hash(root, rel)[:12]))
    for rel in sorted(set(sealed) - set(current)):
        out.append(finding("test-deleted-after-red", "high", rel, 0, "a sealed test is gone"))
    return out


# ------------------------------------------------------------------------------ RED check

FAILED_IDS = [
    re.compile(r"^(?:FAILED|ERROR)\s+(\S+::\S+)", re.M),                       # pytest
    re.compile(r"^\s*--- FAIL: (\S+)", re.M),                                   # go test
    re.compile(r"^\s*(?:✕|×|✗)\s+(.+?)(?:\s+\(\d+(?:\.\d+)?\s*m?s\))?\s*$", re.M),  # jest, vitest
    re.compile(r"^\s*test (\S+) \.\.\. FAILED", re.M),                          # cargo test (nextest indents it)
    re.compile(r"^\s*(?:FAIL|TIMEOUT) \[\s*[\d.]+s\] (?:\(\s*\d+/\d+\) )?\S+ (\S+)", re.M),
    # cargo-nextest: "FAIL [ 0.01s] <binary id> <test>"; the id is the test, as cargo test names it
    re.compile(r"^(\S+ > .+) FAILED$", re.M),                                   # gradle
    re.compile(r"^\[ERROR\]\s+(\S+(?:\.\S+)+)\s.*(?:FAILURE|ERROR)", re.M),      # maven surefire
    re.compile(r"^rspec (\./\S+)", re.M),                                       # rspec
    re.compile(r"^\d+\) (\S+::\S+)", re.M),                                     # phpunit
    re.compile(r"^\s*Failed (\S+) \[", re.M),                                   # dotnet test
    re.compile(r"^(?:FAIL|ERROR): (test\w+ \(\S+\))", re.M),                    # unittest
    re.compile(r"^\s*✘\s+(.+)$", re.M),                                         # swift testing
    re.compile(r"Test Case '-\[(\S+ \S+)\]' failed", re.M),                     # XCTest
]
COMPILE_ERRORS = re.compile(
    r"ERROR collecting|error during collection|ImportError|ModuleNotFoundError|SyntaxError"
    r"|IndentationError|\[build failed\]|\[setup failed\]|cannot find package|undefined: \w+"
    r"|error\[E\d+\]|could not compile|COMPILATION ERROR|Compilation failed|compileJava FAILED"
    r"|compileTestKotlin FAILED|error CS\d+|error TS\d+|Cannot find module|Test suite failed to run"
    r"|An error occurred while loading|PHP Parse error|LoadError|NameError: uninitialized"
    r"|error: cannot find symbol|unresolved reference")
PYTEST_SUMMARY = re.compile(r"^=+ (.*?\b(passed|failed|error|errors|no tests ran)\b.*?) =+$", re.M)


def read_red_log(text):
    """(failing test ids, recognised, problem) from a test run's output."""
    failing = []
    for pattern in FAILED_IDS:
        for m in pattern.finditer(text):
            if m.group(1).strip() not in failing:
                failing.append(m.group(1).strip())
    summaries = PYTEST_SUMMARY.findall(text)
    summary = summaries[-1][0] if summaries else ""
    jest = re.search(r"^Tests:\s+(.*)$", text, re.M) or re.search(
        r"^\s*Summary \[.*?\]\s+(.*)$", text, re.M)                            # nextest
    junit = re.findall(r"Tests run: (\d+), Failures: (\d+), Errors: (\d+)", text)
    recognised = bool(failing or summary or jest or junit or re.search(
        r"^(ok|FAIL)\s+\S+|test result:|examples?, \d+ failures?|^OK \(|Ran \d+ tests?", text, re.M))
    failed_count = sum(int(n) for n in re.findall(r"(\d+) failed", summary + " " + (
        jest.group(1) if jest else ""))) + sum(int(f) for _, f, _ in junit)
    if not failing and failed_count == 0:
        if COMPILE_ERRORS.search(text):
            return [], True, ("the tests did not compile, import or collect; RED must fail on an "
                              "assertion or the stub's 'not implemented'")
        if recognised and re.search(r"\b\d+ passed\b|^ok\s|test result: ok|^OK \(", text, re.M):
            return [], True, ("every test passed: the non-zero exit came from something else "
                              "(coverage, lint); a new test must fail at RED")
    if failing and not failed_count and summary and "error" in summary and "failed" not in summary \
            and COMPILE_ERRORS.search(text):
        return failing, True, "only collection errors, no failing test"
    return failing, recognised, None


def red(root, change, task, exit_code, log):
    """Check a RED run and seal the tests. Returns (ok, message)."""
    if not TASK_NAME.match(task or ""):
        return False, f"invalid task id '{task}'"
    stage = read_text(os.path.join(root, gh_phase.PHASE_FILE)).strip()
    if stage != "build:red":
        return False, f"gate-red runs in build:red, the stage is '{stage or 'unknown'}'"
    text = read_text(os.path.join(root, log))
    failing, recognised, problem = read_red_log(text)
    if exit_code == 0:
        problem = "the test run passed (exit 0): every new test must fail at RED"
    result = {"task": task, "exit": exit_code, "log": log, "failing": failing,
              "recognised": recognised, "ok": problem is None, "problem": problem,
              "time": datetime.datetime.now().isoformat(timespec="seconds")}
    write_atomic(os.path.join(root, RED_FILE.format(change=change, task=task)),
                 json.dumps(result, indent=1) + "\n")
    if problem:
        return False, f"RED {task}: {problem} (log: {log})"
    ok, sealed = seal(root, change, f"red {task}", task)
    if not ok:
        return False, sealed
    note = (f"{len(failing)} failing test(s)" if failing else
            "the failing tests could not be read from the log; check its tail")
    return True, f"RED {task}: exit {exit_code}, {note}; {sealed}"


def guard(root, change, exit_code, log, tests=True, checks=""):
    """A refactor's or a chore's guard passed before the change: the guard tests (unless
    `tests` is False: a docs-only chore no test covers) and the `checks` (make targets, e.g.
    "build lint"). Seals the tests. Returns (ok, message)."""
    stage = read_text(os.path.join(root, gh_phase.PHASE_FILE)).strip()
    if stage != "build:red":
        return False, f"gate-guard runs in build:red, the stage is '{stage or 'unknown'}'"
    checks = " ".join(checks.split())
    text = read_text(os.path.join(root, log))
    failing, recognised, _ = read_red_log(text) if tests else ([], True, None)
    ran = ("the guard tests" if tests else "") + (" and " if tests and checks else "") + (
        f"the checks ({checks})" if checks else "")
    problem = None
    if not tests and not checks:
        problem = "nothing to run: name the guard tests, or the checks (GUARD_CHECKS) without tests"
    elif exit_code != 0:
        problem = (f"{ran} did not pass before the change (exit {exit_code}"
                   + (f", failing: {', '.join(failing[:5])}" if failing else "") +
                   "): the work starts from green; fix it or name other tests first")
    elif not recognised:
        problem = "no test run could be read from the log: did the guard tests run?"
    result = {"exit": exit_code, "log": log, "failing": failing, "ok": problem is None,
              "tests": bool(tests), "checks": checks.split(),
              "problem": problem, "time": datetime.datetime.now().isoformat(timespec="seconds")}
    write_atomic(os.path.join(root, GUARD_FILE.format(change=change)),
                 json.dumps(result, indent=1) + "\n")
    if problem:
        return False, f"guard: {problem} (log: {log})"
    ok, sealed = seal(root, change, "guard tests", "guard")
    if not ok:
        return False, sealed
    return True, f"guard: {ran} pass before the change; {sealed}"


# --------------------------------------------------------------------------------- check

def rulings(root, change):
    text = read_text(os.path.join(root, RULINGS.format(change=change)))
    return set(re.findall(r"\btamper\s+([0-9a-f]{8})\b", text))


def findings(root, change):
    """(findings, notes) for the change."""
    g = _guard()
    base, how = find_base(root, change)
    if base is None:
        return [], [f"tamper check skipped: {how}"]
    paths = g.read_paths(root)
    tree, _files = worktree_tree(root)
    files = diff(root, base, tree)
    found = scan(files, paths, g.read_patterns(root, g.SUPPRESSIONS_FILE),
                 chore=_quality().chore_change(root, change))
    found += check_seal(root, change, paths, how, files)
    notes = [] if how == "recorded" else [f"base: {how} (no docs/build/{change}/base.txt)"]
    return found, notes


def check(root, change):
    found, notes = findings(root, change)
    allowed = rulings(root, change)
    high = [f for f in found if f["severity"] == "high" and f["id"] not in allowed]
    for note in notes:
        print(f"note: {note}")
    for f in found:
        tag = ("RULED" if f["id"] in allowed else f["severity"].upper())
        where = f"{f['path']}:{f['line']}" if f["line"] else f["path"]
        print(f"{tag} {f['id']} {f['rule']} {where} — {f['text']}")
    if high:
        print(f"tamper check: {len(high)} finding(s). Fix them (a test or a check changed to get "
              "a pass); a finding that is right needs a ruling: `python3 -I "
              ".claude/gh/scripts/tamper_check.py allow --change " + change +
              " --id <id> --reason \"...\"` (the main session; listed on the acceptance card).")
        return 1
    print(f"tamper check: ok ({len(found)} finding(s) noted or ruled)")
    return 0


def allow(root, change, fid, reason):
    found, _ = findings(root, change)
    match = [f for f in found if f["id"] == fid]
    if not match:
        print(f"no current finding with id {fid}", file=sys.stderr)
        return 1
    if not reason.strip():
        print("--reason is required", file=sys.stderr)
        return 1
    f = match[0]
    stage = read_text(os.path.join(root, gh_phase.PHASE_FILE)).strip()
    rel = gh_phase.add_ruling(root, change, stage, f"tamper {fid}: {f['rule']} {f['path']}",
                              reason.strip())
    print(f"ruling added to {rel}")
    return 0


# ---------------------------------------------------------------------------------- utils

def read_text(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except (FileNotFoundError, IsADirectoryError, NotADirectoryError):
        return ""


def write_atomic(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tamper-", dir=os.path.dirname(path))
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


def project_root():
    """The project, or the wave worktree the command runs in (its tests are sealed from it)."""
    return gh_wave.tree_root(os.getcwd()) or os.path.realpath(
        os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("base", "check", "red", "guard", "seal", "allow"):
        p = sub.add_parser(name)
        p.add_argument("--change", required=True)
        if name == "red":
            p.add_argument("--task", required=True)
        if name in ("red", "guard"):
            p.add_argument("--exit", type=int, required=True)
        if name in ("red", "guard"):
            p.add_argument("--log", required=True)
        if name == "guard":
            p.add_argument("--no-tests", action="store_true",
                           help="no test covers the change: the checks alone are the guard")
            p.add_argument("--checks", default="", help="the make targets run first, e.g. 'build lint'")
        if name in ("seal", "allow"):
            p.add_argument("--reason", default="")
        if name == "allow":
            p.add_argument("--id", required=True)
    args = parser.parse_args(argv)
    root = project_root()
    if not CHANGE_NAME.match(args.change):
        print(f"invalid change name '{args.change}'", file=sys.stderr)
        return 2
    if args.command == "base":
        sha = record_base(root, args.change)
        print(f"base: {sha}" if sha else "base: not a git repository, nothing recorded")
        return 0
    if args.command == "check":
        return check(root, args.change)
    if args.command == "allow":
        return allow(root, args.change, args.id, args.reason)
    if args.command == "seal":
        ok, message = seal(root, args.change, args.reason)
    elif args.command == "guard":
        ok, message = guard(root, args.change, args.exit, args.log, not args.no_tests,
                            args.checks)
    else:
        ok, message = red(root, args.change, args.task, args.exit, args.log)
    print(message, file=sys.stdout if ok else sys.stderr)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
