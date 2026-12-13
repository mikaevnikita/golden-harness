#!/usr/bin/env python3
"""Owner settings and quality decisions: `.claude/gh/defaults.ini` and the change's test plan.

`defaults.ini` has three sections read here (a fourth, `[models]`, belongs to
`.claude/gh/scripts/gh_models.py`):
- `[owner]` — chat, documents and commits language, owner channel; asked on the first /gh-shape.
- `[project]` — `kind` (`new`: built from the skeleton; `adopted`: existing code the workflow
  was added to, quality measured on changed code only, `.claude/gh/adopt.md`) and `base` (the
  branch changes are measured against, e.g. `main`); set by the first /gh-shape.
- `[quality]` — the project defaults for the quality decisions, recorded from the first
  change's approved test plan (`record`). Empty until then: the built-in values below stand in.

Every change decides its quality at G2b, in the `## Quality decisions` table of its
`test-plan.md`, one row per key of QUALITY:

    | Key | Value | Why |
    |---|---|---|
    | tests.mutation | 60 | money rules in the domain |

The design stage proposes the project defaults (`table` prints them as rows) and changes a
value only with a reason; a value looser than the default is shown to the owner as such
(`check` prints it as a note).

Commands (paths relative to --root, default the current directory):

  check   [--change C]   defaults.ini parses and its values are allowed; with C also the
                         change's table: every key present once, every value allowed
  get KEY [--change C]   the effective value: the change's table, else the project default
  env     [--change C]   GH_* variables for make
  show    [--change C]   the effective values, one `key = value` per line
  stages   --change C    the verification stages to run (security autotests load)
  table                  the Quality decisions rows filled with the project defaults
  set KEY VALUE          write an [owner], [project] or [quality] key into defaults.ini
  record   --change C    copy the change's table into [quality] (the project defaults)

Rule packs: the packs enabled in `.claude/gh/PROJECT.md` -> `## Rule packs` (its `@rules/<pack>.md`
import lines, also inside a code span) are read by `enabled_packs`. When any
`.claude/gh/rules/domain/fintech/` or `.claude/gh/rules/domain/crypto/` pack is enabled, `stages.security` must be
`yes`: `check` (and `trace_check.py plan`) fails otherwise, for the defaults and for the change.

Standard library only.
"""
import argparse
import configparser
import os
import re
import sys

DEFAULTS_FILE = ".claude/gh/defaults.ini"
INSTALL_FILE = ".claude/gh/install.ini"  # written by gh_install.py: mode, version, source
CHANGES = "openspec/changes"
PROJECT_FILE = ".claude/gh/PROJECT.md"
# An enabled pack: an `@rules/<path>.md` import line in .claude/gh/PROJECT.md -> ## Rule packs, or the
# same inside a code span (a pack loaded path-scoped from .claude/rules/, .claude/gh/rules/README.md).
PACK_LINE = re.compile(r"^\s*`?@rules/([a-z0-9][a-z0-9/_-]*)\.md\b", re.M)
SECURITY_PACKS = ("domain/fintech/", "domain/crypto/")
CHANGE_NAME = re.compile(r"^[a-z0-9][a-z0-9-]*$")

OWNER = {"owner.chat": "text", "owner.documents": "text", "owner.commits": "text",
         "owner.channel": ["plannotator", "terminal"]}
PROJECT = {"project.kind": ["new", "adopted"], "project.base": "ref"}
# Allowed values from the loosest to the strictest; None = a whole percentage 0..100.
QUALITY = {
    "process.tdd_cycle": ["task", "test"],
    "tests.scope": ["domain", "all"],
    "tests.coverage_domain": None,
    "tests.coverage_other": None,
    "tests.mutation": None,
    "tests.integration": ["no", "yes"],
    "stages.security": ["no", "yes"],
    "stages.autotests": ["no", "yes"],
    "stages.load": ["no", "yes"],
}
BUILT_IN = {
    "process.tdd_cycle": "task",
    "tests.scope": "domain",
    "tests.coverage_domain": "100",
    "tests.coverage_other": "0",
    "tests.mutation": "60",
    "tests.integration": "yes",
    "stages.security": "yes",
    "stages.autotests": "yes",
    "stages.load": "no",
}
STAGES = {"security": "stages.security", "autotests": "stages.autotests",
          "load": "stages.load"}
# Keys of defaults.ini are written as `section.key`, but [quality] holds the quality keys
# flat: `tdd_cycle`, `mutation`, `security`, ... map back by their last part.
SHORT = {k.split(".", 1)[1]: k for k in QUALITY}


def install_mode(root):
    """`local` (workflow files untracked, settings in settings.local.json) or `shared`
    (committed on gh/* branches); a repository without install.ini is `shared`."""
    m = re.search(r"^mode\s*=\s*(\w+)", read(os.path.join(root, INSTALL_FILE)) or "", re.M)
    return m.group(1) if m else "shared"


def settings_file(root):
    """The Claude Code settings file the workflow writes its hooks and models into."""
    return (".claude/settings.local.json" if install_mode(root) == "local"
            else ".claude/settings.json")


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return None


def parse_ini(text):
    parser = configparser.ConfigParser(interpolation=None, inline_comment_prefixes=(";", "#"))
    if text:
        parser.read_string(text)
    return parser


def validate(key, value):
    """None if `value` is allowed for `key`, else the problem."""
    kind = {**OWNER, **PROJECT, **QUALITY}.get(key, "unknown")
    if kind == "unknown":
        return f"unknown key {key}"
    if kind == "text":
        return None
    if kind == "ref":
        if not re.match(r"^[A-Za-z0-9][A-Za-z0-9._/-]*$", value) or ".." in value:
            return f"{key} = {value!r}: a branch name expected"
        return None
    if kind is None:
        if not value.isdigit() or int(value) > 100:
            return f"{key} = {value!r}: a whole percentage 0..100 expected"
        return None
    if value not in kind:
        return f"{key} = {value!r}: one of {', '.join(kind)} expected"
    return None


def rank(key, value):
    kind = QUALITY[key]
    return int(value) if kind is None else kind.index(value)


def load(root):
    """({key: value}, problems, recorded): owner settings and the project defaults.

    `recorded` is False while [quality] is empty (no change has been planned yet); the
    built-in values stand in.
    """
    parser = parse_ini(read(os.path.join(root, DEFAULTS_FILE)))
    values, problems, recorded = dict(BUILT_IN), [], False
    for section in parser.sections():
        if section == "models":  # models per step: .claude/gh/scripts/gh_models.py
            continue
        for key, value in parser[section].items():
            value = " ".join(value.split())
            if not value:
                continue
            full = f"{section}.{key}" if section in ("owner", "project") else \
                SHORT.get(key, f"{section}.{key}")
            problem = validate(full, value)
            if problem:
                problems.append(f"{DEFAULTS_FILE}: {problem}")
                continue
            values[full] = value
            recorded = recorded or full in QUALITY
    return values, problems, recorded


def section(text, heading):
    m = re.search(rf"^##\s+{heading}\s*$(.*?)(?=^##\s|\Z)", text or "", re.M | re.S | re.I)
    return re.sub(r"<!--.*?-->", "", m.group(1), flags=re.S) if m else ""


def table(text):
    """[(key, value, why)] rows of the `## Quality decisions` table."""
    rows = []
    for line in section(text, "Quality decisions").splitlines():
        cells = [c.strip().strip("`") for c in line.strip().strip("|").split("|")]
        if len(cells) < 2 or not cells[0] or cells[0].lower() == "key" or set(cells[0]) <= set("-: "):
            continue
        rows.append((cells[0], cells[1], cells[2] if len(cells) > 2 else ""))
    return rows


def plan_text(root, change):
    return read(os.path.join(root, CHANGES, change, "test-plan.md")) or ""


def enabled_packs(root):
    """Pack paths under .claude/gh/rules/ without `.md` (e.g. `domain/fintech/payments`), sorted."""
    text = section(read(os.path.join(root, PROJECT_FILE)), "Rule packs")
    return sorted(set(PACK_LINE.findall(text)))


def security_required_by(root):
    """The enabled packs that make `stages.security = yes` mandatory."""
    return [p for p in enabled_packs(root) if p.startswith(SECURITY_PACKS)]


def security_problem(root, values, where):
    packs = security_required_by(root)
    if packs and values.get("stages.security") != "yes":
        return (f"{where}: stages.security must be yes while a fintech or crypto rule pack "
                f"is enabled ({', '.join(packs)})")
    return None


def effective(root, change=None):
    """(values, problems, notes): defaults with the change's decisions applied.

    Problems fail `check`; notes are values looser than the project default, which the G2b
    card must name.
    """
    defaults, problems, recorded = load(root)
    values, notes = dict(defaults), []
    if recorded:
        problem = security_problem(root, defaults, DEFAULTS_FILE)
        problems += [problem] if problem else []
    if not change:
        return values, problems, notes
    rows = table(plan_text(root, change))
    seen = set()
    for key, value, why in rows:
        problem = validate(key, value)
        if key not in QUALITY:
            problems.append(f"Quality decisions: {key} is not a quality key")
            continue
        if problem:
            problems.append(f"Quality decisions: {problem}")
            continue
        if key in seen:
            problems.append(f"Quality decisions: {key} appears twice")
        seen.add(key)
        values[key] = value
        if recorded and rank(key, value) < rank(key, defaults[key]):
            notes.append(f"{key} = {value} is looser than the project default "
                         f"({defaults[key]}): {why or 'no reason given'}")
    if rows or plan_text(root, change):
        problems += [f"Quality decisions: {k} is missing" for k in QUALITY if k not in seen]
        if "stages.security" in seen:
            problem = security_problem(root, values, "Quality decisions")
            problems += [problem] if problem else []
    return values, problems, notes


def stages(values):
    return [s for s, key in STAGES.items() if values[key] == "yes"]


def set_key(root, key, value):
    """Write `key = value` into its section of defaults.ini, keeping comments."""
    problem = validate(key, value)
    if problem:
        return problem
    section_name, short = key.split(".", 1)
    if key in QUALITY:
        section_name = "quality"
    path = os.path.join(root, DEFAULTS_FILE)
    lines = (read(path) or "").splitlines()
    current, done, out = None, False, []
    for line in lines:
        m = re.match(r"^\[(\w+)\]\s*$", line)
        if m:
            if current == section_name and not done:
                out.append(f"{short} = {value}")
                done = True
            current = m.group(1)
        elif current == section_name and re.match(rf"^{short}\s*=", line):
            comment = re.search(r"\s;.*$", line)
            line = f"{short} = {value}" + (f"  {comment.group(0).strip()}" if comment else "")
            done = True
        out.append(line)
    if not done:
        if current != section_name:
            out += ["", f"[{section_name}]"]
        out.append(f"{short} = {value}")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    return None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("command",
                        choices=["check", "get", "env", "show", "stages", "table", "set", "record"])
    parser.add_argument("args", nargs="*")
    parser.add_argument("--change")
    parser.add_argument("--root", default=".")
    a = parser.parse_args(argv)
    if a.change and not CHANGE_NAME.match(a.change):
        parser.error(f"invalid change name {a.change!r}")
    if a.command in ("stages", "record") and not a.change:
        parser.error("--change is required")
    try:
        values, problems, notes = effective(a.root, a.change)
    except configparser.Error as e:
        print(f"gh-quality: {DEFAULTS_FILE} does not parse: {e}")
        return 1
    if a.command == "check":
        for p in problems:
            print(f"gh-quality: {p}")
        for n in notes:
            print(f"gh-quality: note: {n}")
        return 1 if problems else 0
    if a.command == "get":
        if len(a.args) != 1 or a.args[0] not in {**OWNER, **PROJECT, **QUALITY}:
            parser.error("get takes one known key")
        print(values.get(a.args[0], ""))
    elif a.command == "env":
        print(f"GH_TDD_CYCLE={values['process.tdd_cycle']}")
        print(f"GH_COVERAGE_DOMAIN={values['tests.coverage_domain']}")
        print(f"GH_COVERAGE_OTHER={values['tests.coverage_other']}")
        print(f"GH_MUTATION={values['tests.mutation']}")
        print(f"GH_TEST_SCOPE={values['tests.scope']}")
        print(f"GH_INTEGRATION={values['tests.integration']}")
        print(f"GH_PROJECT_KIND={values.get('project.kind') or 'new'}")
        if values.get("project.base"):
            print(f"GH_BASE_BRANCH={values['project.base']}")
    elif a.command == "show":
        for key in [*OWNER, *PROJECT, *QUALITY]:
            print(f"{key} = {values.get(key, '')}")
    elif a.command == "stages":
        print(" ".join(stages(values)))
    elif a.command == "table":
        defaults, _, recorded = load(a.root)
        print("| Key | Value | Why |\n|---|---|---|")
        for key in QUALITY:
            print(f"| {key} | {defaults[key]} | "
                  f"{'project default' if recorded else 'built-in default'} |")
    elif a.command == "set":
        if len(a.args) != 2:
            parser.error("set takes KEY VALUE")
        problem = set_key(a.root, *a.args)
        if problem:
            print(f"gh-quality: {problem}")
            return 1
    elif a.command == "record":
        if problems:
            for p in problems:
                print(f"gh-quality: {p}")
            return 1
        for key in QUALITY:
            set_key(a.root, key, values[key])
        print(f"recorded the quality decisions of {a.change} as the project defaults")
    return 1 if problems and a.command not in ("show", "table", "set") else 0


if __name__ == "__main__":
    sys.exit(main())
