#!/usr/bin/env python3
"""Owner settings and quality decisions: `.claude/gh/defaults.ini` and the change's test plan.

`defaults.ini` has three sections read here (two more, `[models]` and `[windows]`, belong to
`.claude/gh/scripts/gh_models.py`):
- `[owner]` — chat, documents and commits language, owner channel; asked by /gh-setup.
- `[project]` — `kind` (`new`: built from the skeleton; `adopted`: existing code the workflow
  was added to, quality measured on changed code only, `.claude/gh/adopt.md`) and `base` (the
  branch changes are measured against, e.g. `main`); set by the first /gh-shape.
  `ui_autotests` (`on`, the default, or `off`): the owner's switch for UI E2E (below).
- `[quality]` — the project defaults for the quality decisions, recorded from the first
  change's approved test plan (`record`). Empty until then: the built-in values below stand in.
- `[build]` — `wave_width` (`build.wave_width`, a count 1..16, default 4): the most tasks one
  wave of build mode `waves` runs in parallel; `trace_check.py waves` splits wider waves.

Every change decides its quality at the plan review, in the `## Quality decisions` table of its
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
  get KEY [--change C]   the effective value: the change's table, else the project default;
                         `get build.mode`: the change's `## Build mode`, else the start
                         screen's choice (proposal.md ## Setup), else its lane's `build_mode`,
                         else iteratively; `get review.contract`: yes when the change has the
                         separate contract and domain review (## Setup, else its lane's steps)
  env     [--change C]   GH_* variables for make
  show    [--change C]   the effective values, one `key = value` per line
  stages   --change C    the verification stages to run (security autotests load, and
                         securitytests when the change's `## Security tests` says yes)
  table   [--change C]   the Quality decisions rows filled with the project defaults; with C
                         the change's starting values replace them (its lane's, then UI E2E,
                         then the owner's choices on the start screen, proposal.md ## Setup)
  set KEY VALUE          write an [owner], [project], [build] or [quality] key into defaults.ini
  record   --change C    copy the change's table into [quality] (the project defaults)
  branch  C              the branch colleagues see for change C (`project.branch`, a pattern
                         with <name>, e.g. PAY-<name>; default feature/<name>)
  stubs   [--change C] [--verify]
                         the targets of .claude/gh/commands.mk the effective values need that
                         are still stubs (`$(gh-todo)`, empty, a silent `true`, `:`, `exit 0`,
                         or only `echo` without an ADR): build lint types arch test test-fast,
                         contract when api/ holds a contract file, mutate-incr when mutation is on;
                         with --verify also mutate and the approved stages' autotests / loadtests
                         (and securitytests when the change turned them on)

  plugins [--change C]   switch the vendored plugins in the settings file (settings_file): the
                         Trail of Bits security plugins (SECURITY_PLUGINS) on only while the
                         security step can run — the change's stages.security (C, else
                         .claude/change; its table, else its starting values), the recorded
                         project default, or a fintech or crypto pack says yes; the plugins the workflow
                         only reads by path (READ_BY_PATH_PLUGINS) always off. Prints
                         `plugins: security on|off` and, when the file changed, that the owner
                         types /reload-plugins (or starts a new session) before the security step

  contracts              the contract files under api/, one per line (any file there except a
                         README and dot files such as .gitkeep); gate-contract runs `contract`
                         only when there is one

  lane list              every lane (lanes.ini, then the team's own in defaults.ini) with its
                         steps, the owner's stops, rough size, when it fits and its starting
                         values
  lane get [KEY] [--change C]
                         the change's lane (C, else .claude/change; empty = not chosen yet);
                         with KEY one setting of it (steps, approvals, plan_checker, verify,
                         build_mode, size, fits, summary, or a quality key: its starting
                         value); no lane yet = the settings of medium
  lane set NAME [WHY…]   write NAME (and the reason) into the change's proposal.md ## Lane
  lane define NAME [from=bug|small|medium|large|chore] key=value…
                         save the team's own lane as [lane.NAME] in defaults.ini: the lane in
                         `from` (default medium) with these keys changed. Refused when it
                         drops a step of the irremovable minimum (MINIMUM: plan-review,
                         acceptance, red-green, gate-task, review, branch-check; a chore lane:
                         CHORE_MINIMUM, the guard in place of the plan review and RED)

Lane names: bug, small, medium, large, chore. The letters of older changes and team lanes (S, Q, M,
L in proposal.md `## Lane`, `from = Q` in defaults.ini) are read as those lanes, and old step
tokens as the new steps (G2 and G2s = plan-review, G4 = acceptance, C1 = interim-demo, G1
dropped). The retired keys time, shape_rounds, shape_questions and scenario_budget are
ignored.

Start screen: the owner's choices for one change (security check, UI or API autotests, load
tests, mutation, parallel build, the separate contract and domain review) are the table of
proposal.md `## Setup`, in the format of the Quality decisions table (keys of QUALITY plus
`build.mode` and `review.contract`). They become the change's starting values; `check` fails
on an unknown key or value there.

Build mode: the change's test-plan.md `## Build mode` names one of BUILD_MODES — `iteratively`
(one task at a time through RED, GREEN and gate-task), `at-once` (RED all, GREEN all, one
gate-task) or `waves` (tasks in waves from `trace_check.py waves`: in a wave all test-writers
in parallel, then all implementers, one gate-task per wave). `check` fails on another word
there; a lane starts it with its `build_mode` key.

UI E2E: a change that touches a UI component (profile web, mobile or desktop in
`.claude/gh/PROJECT.md` -> `## Components`) starts with `stages.autotests = yes`: E2E tests
through the UI, written by `autotest-writer`, tied to scenario IDs, with step screenshots and
runtime-health checks. The change's components are the names in its proposal.md
`## Components`; without that section every component counts. A lane that sets `autotests`
wins (bug and small start with no, large with yes), and `project.ui_autotests = off` turns the
rule off. A change that touches a UI component and still decides `no` gets a note for the plan
review.

Rule packs: the packs enabled in `.claude/gh/PROJECT.md` -> `## Rule packs` (its `@rules/<pack>.md`
lines, written as code spans, or bare import lines of an install before 3.4) are read by `enabled_packs`. When any
`.claude/gh/rules/domain/fintech/` or `.claude/gh/rules/domain/crypto/` pack is enabled, `stages.security` must be
`yes`: `check` (and `trace_check.py plan`) fails otherwise, for the defaults and for the change.

Security tests: black-box prompt-injection tests in their own folder (paths.ini
`securitytests`), written by `securitytest-writer` in build:e2e. They are offered only when the
`llm` security kit (.claude/gh/PROJECT.md -> `## Security kits`) or an `llm-app/` pack is on,
and are off unless the owner turns them on at the plan review: not a quality key, so no lane and no project
default turns them on. The change's test-plan.md records the owner's answer:

    ## Security tests
    Decision: no — <the owner's words>

`security_tests` reads it; `trace_check.py plan` (gate-plan) fails when the kit or pack is on
and a lane with a design step has no decision, when the decision has no words, and on `yes` while neither
is on. The path guard lets the folder be written only after `yes`.

Standard library only.
"""
import argparse
import configparser
import json
import os
import re
import sys

DEFAULTS_FILE = ".claude/gh/defaults.ini"
INSTALL_FILE = ".claude/gh/install.ini"  # written by gh_install.py: mode, version, source
CHANGES = "openspec/changes"
PROJECT_FILE = ".claude/gh/PROJECT.md"
# An enabled pack: a `@rules/<path>.md` line in .claude/gh/PROJECT.md -> ## Rule packs, written as a code
# span (not imported into context; the agents read the packs) or, before 3.4, as a bare import line.
PACK_LINE = re.compile(r"^\s*`?@rules/([a-z0-9][a-z0-9/_-]*)\.md\b", re.M)
SECURITY_PACKS = ("domain/fintech/", "domain/crypto/")
KIT_LINE = re.compile(r"^\s*[-*]\s+`([a-z0-9][a-z0-9-]*)`", re.M)
LLM_KIT, LLM_PACKS = "llm", "llm-app/"
SECURITY_TESTS = "Security tests"
DECISION_LINE = re.compile(r"^\s*(?:[-*]\s+)?(?:\*\*)?Decision(?:\*\*)?\s*:\s*(?:\*\*)?\s*"
                           r"(yes|no)\b(?:\*\*)?(.*)$", re.M | re.I)
CHANGE_NAME = re.compile(r"^[a-z0-9][a-z0-9-]*$")
# Enabled plugins put their skill, command and agent descriptions into every session, so the
# security ones are on only while a security step can run (`plugins`); the others are read by
# path from .claude/gh/vendor/ and stay off.
SECURITY_PLUGINS = ("insecure-defaults@trailofbits-vendored", "sharp-edges@trailofbits-vendored",
                    "static-analysis@trailofbits-vendored")
READ_BY_PATH_PLUGINS = ("fp-check@trailofbits-vendored", "mattpocock@mattpocock-vendored")
RELOAD_HINT = ("settings changed: the owner types /reload-plugins (or starts a new session) "
               "before the security step")

OWNER = {"owner.chat": "text", "owner.documents": "text", "owner.commits": "text",
         "owner.channel": ["plannotator", "terminal"]}
PROJECT = {"project.kind": ["new", "adopted"], "project.base": "ref", "project.branch": "branch",
           "project.ui_autotests": ["on", "off"]}
# Build settings: a count is a whole number in COUNT_RANGE.
BUILD = {"build.wave_width": "count"}
BUILD_DEFAULTS = {"build.wave_width": "4"}
COUNT_RANGE = (1, 16)
# Profiles of UI components: a change touching one starts with UI E2E autotests on.
UI_PROFILES = ("web", "mobile", "desktop")
DEFAULT_BRANCH = "feature/<name>"


def pr_branch(values, change):
    """The branch colleagues see for `change`: the team's pattern (`project.branch`), with
    `<name>` replaced by the change name; `feature/<name>` when none is set."""
    return (values.get("project.branch") or DEFAULT_BRANCH).replace("<name>", change)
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
BUILD_MODES = ("iteratively", "at-once", "waves")
BUILD_MODE_KEY = "build.mode"
STAGES = {"security": "stages.security", "autotests": "stages.autotests",
          "load": "stages.load"}
# Keys of defaults.ini are written as `section.key`, but [quality] holds the quality keys
# flat: `tdd_cycle`, `mutation`, `security`, ... map back by their last part.
SHORT = {k.split(".", 1)[1]: k for k in QUALITY}
COMMANDS_FILE = ".claude/gh/commands.mk"
CONTRACT_DIR = "api"  # every contract file lives here (WORKFLOW.md rule 7)
# A recipe line that does nothing: the template's stub, a silent success or a bare echo. An
# echo that names an ADR is a decided "not used" (adopt.md) and counts as real.
STUB_LINE = re.compile(r"^[@+-]*\s*(\$\(gh-todo\)|true|:|exit\s+0|(echo|printf)\b.*)?\s*(;\s*(true|exit\s+0))?\s*$")
# With a fintech or crypto pack, the built-in values are the floor the plan review warns under.
FLOOR_KEYS = ("tests.coverage_domain", "tests.mutation", "tests.integration")


def install_mode(root):
    """`local` (workflow files untracked, settings in settings.local.json) or `shared`
    (committed to the repository); a repository without install.ini is `shared`."""
    m = re.search(r"^mode\s*=\s*(\w+)", read(os.path.join(root, INSTALL_FILE)) or "", re.M)
    return m.group(1) if m else "shared"


def settings_file(root):
    """The Claude Code settings file the workflow writes its hooks and the main window into."""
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
    kind = {**OWNER, **PROJECT, **BUILD, **QUALITY}.get(key, "unknown")
    if kind == "unknown":
        return f"unknown key {key}"
    if kind == "text":
        return None
    if kind == "count":
        low, high = COUNT_RANGE
        if not value.isdigit() or not low <= int(value) <= high:
            return f"{key} = {value!r}: a whole number {low}..{high} expected"
        return None
    if kind == "branch":
        if "<name>" not in value:
            return f"{key} = {value!r}: a branch pattern with <name> expected, e.g. feature/<name>"
        value = value.replace("<name>", "x")
        kind = "ref"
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
    values, problems, recorded = {**BUILT_IN, **BUILD_DEFAULTS}, [], False
    for section in parser.sections():
        if section in ("models", "windows"):  # per step: .claude/gh/scripts/gh_models.py
            continue
        if section.startswith("lane."):  # the team's own lanes: `lane define`
            continue
        for key, value in parser[section].items():
            value = " ".join(value.split())
            if not value:
                continue
            full = f"{section}.{key}" if section in ("owner", "project", "build") else \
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


def table(text, heading="Quality decisions"):
    """[(key, value, why)] rows of the `## Quality decisions` table (or another one)."""
    rows = []
    for line in section(text, heading).splitlines():
        cells = [c.strip().strip("`") for c in line.strip().strip("|").split("|")]
        if len(cells) < 2 or not cells[0] or cells[0].lower() == "key" or set(cells[0]) <= set("-: "):
            continue
        rows.append((cells[0], cells[1], cells[2] if len(cells) > 2 else ""))
    return rows


def plan_text(root, change):
    return read(os.path.join(root, CHANGES, change, "test-plan.md")) or ""


def build_mode_problem(text):
    """A problem when the test plan's `## Build mode` has text but no known mode."""
    body = section(text, "Build mode").strip()
    if body and not re.search(r"\b(" + "|".join(BUILD_MODES) + r")\b", body):
        return f"Build mode: one of {', '.join(BUILD_MODES)} expected, not {body.split()[0]!r}"
    return None


def wave_width(root):
    """`build.wave_width`: the most tasks one wave runs in parallel (the default on a bad
    value; `check` reports it)."""
    try:
        return int(load(root)[0].get("build.wave_width") or BUILD_DEFAULTS["build.wave_width"])
    except (configparser.Error, ValueError):
        return int(BUILD_DEFAULTS["build.wave_width"])


def build_mode(root, change):
    """The change's build mode from test-plan.md `## Build mode`; None when not written."""
    found = re.search(r"\b(" + "|".join(BUILD_MODES) + r")\b",
                      section(plan_text(root, change), "Build mode"))
    return found.group(1) if found else None


def enabled_packs(root):
    """Pack paths under .claude/gh/rules/ without `.md` (e.g. `domain/fintech/payments`), sorted."""
    text = section(read(os.path.join(root, PROJECT_FILE)), "Rule packs")
    return sorted(set(PACK_LINE.findall(text)))


def enabled_kits(root):
    """The security kit IDs listed in .claude/gh/PROJECT.md -> ## Security kits, sorted."""
    text = section(read(os.path.join(root, PROJECT_FILE)), "Security kits")
    return sorted(set(KIT_LINE.findall(text)))


def llm_on(root):
    """What makes security tests possible: the `llm` kit and the enabled `llm-app/` packs."""
    why = [f"kit {LLM_KIT}"] if LLM_KIT in enabled_kits(root) else []
    return why + [p for p in enabled_packs(root) if p.startswith(LLM_PACKS)]


def security_tests(root, change):
    """(decision, problems) of the change's test-plan.md `## Security tests`: decision True
    (yes), False (no) or None (not written; it counts as no)."""
    text = plan_text(root, change)
    body = section(text, SECURITY_TESTS).strip()
    found = DECISION_LINE.search(body)
    decision = found.group(1).lower() == "yes" if found else None
    problems, why = [], llm_on(root)
    if body and not found:
        problems.append(f"{SECURITY_TESTS}: a line `Decision: yes|no — <the owner's words>` "
                        "expected")
    if found and not found.group(2).strip(" *—–-:."):
        problems.append(f"{SECURITY_TESTS}: the decision gives no owner's words")
    if decision and not why:
        problems.append(f"{SECURITY_TESTS}: yes, but neither the `{LLM_KIT}` security kit "
                        f"nor an `{LLM_PACKS}` pack is on")
    known = lanes(root)[0]
    lane = known.get(change_lane(root, change, known) or DEFAULT_LANE, {})
    if why and found is None and text and "design" in lane.get("steps", "").split():
        problems.append(f"{SECURITY_TESTS} is missing: {', '.join(why)} is on, so the owner "
                        "decides at the plan review whether prompt-injection security tests are written "
                        "(`Decision: no — <their words>` when not)")
    return decision, problems


def security_tests_on(root, change):
    """True when the change turned security tests on and they are still possible."""
    return bool(change) and security_tests(root, change)[0] is True and bool(llm_on(root))


def security_required_by(root):
    """The enabled packs that make `stages.security = yes` mandatory."""
    return [p for p in enabled_packs(root) if p.startswith(SECURITY_PACKS)]


def security_problem(root, values, where):
    packs = security_required_by(root)
    if packs and values.get("stages.security") != "yes":
        return (f"{where}: stages.security must be yes while a fintech or crypto rule pack "
                f"is enabled ({', '.join(packs)})")
    return None


def security_on(root, change=None):
    """(on, why): whether a security step can run — a fintech or crypto pack, the project
    default, or the change's stages.security (its table, else its starting values)."""
    packs = security_required_by(root)
    if packs:
        return True, f"pack {', '.join(packs)}"
    defaults, _, recorded = load(root)
    if recorded and defaults["stages.security"] == "yes":
        return True, "project default stages.security = yes"
    change = change or active_change(root)
    if not change or not os.path.isdir(os.path.join(root, CHANGES, change)):
        return False, "no change with stages.security = yes"
    rows = {k: v for k, v, _ in table(plan_text(root, change))}
    value = rows.get("stages.security")
    if value is None:
        value = change_starts(root, change, lanes(root)[0], defaults)[0].get("stages.security")
    if value == "yes":
        return True, f"change {change}: stages.security = yes"
    return False, f"change {change}: stages.security = {value or 'no'}"


def sync_plugins(root, change=None):
    """(on, why, changed): write the managed plugin switches into the settings file."""
    on, why = security_on(root, change)
    path = os.path.join(root, settings_file(root))
    text = read(path)
    data = json.loads(text) if text and text.strip() else {}
    plugins = data.setdefault("enabledPlugins", {})
    before = dict(plugins)
    plugins.update({name: on for name in SECURITY_PLUGINS})
    plugins.update({name: False for name in READ_BY_PATH_PLUGINS})
    changed = plugins != before
    if changed:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    return on, why, changed


def project_components(root):
    """[(name, profile)] per filled row of .claude/gh/PROJECT.md -> ## Components."""
    out = []
    for line in section(read(os.path.join(root, PROJECT_FILE)), "Components").splitlines():
        if not line.strip().startswith("|") or "<" in line:
            continue
        cells = [c.strip().strip("`") for c in line.strip().strip("|").split("|")]
        if (len(cells) < 3 or not cells[0] or cells[0].lower() == "name"
                or set(cells[0]) <= set("-: ")):
            continue
        out.append((cells[0], cells[2].lower()))
    return out


def change_components(root, change):
    """The components the change touches: the known names in its proposal.md `## Components`;
    every component of the project when the section names none."""
    known = project_components(root)
    text = section(read(os.path.join(root, CHANGES, change, "proposal.md")), "Components")
    words = set(re.findall(r"[A-Za-z0-9][A-Za-z0-9_.-]*", text))
    named = [(n, p) for n, p in known if n in words]
    return named or known


def ui_components(root, change):
    """Names of the UI components (UI_PROFILES) the change touches."""
    return [n for n, p in change_components(root, change) if p in UI_PROFILES]


SETUP = "Setup"
SETUP_KEYS = {BUILD_MODE_KEY: list(BUILD_MODES), "review.contract": ["no", "yes"]}


def setup_rows(root, change):
    """([(key, value, why)], problems): the owner's choices on the start screen, the table
    of proposal.md `## Setup` (quality keys, build.mode, review.contract)."""
    rows, problems = [], []
    text = read(os.path.join(root, CHANGES, change, "proposal.md")) if change else None
    for key, value, why in table(text, SETUP):
        if key in QUALITY:
            problem = validate(key, value)
        elif key in SETUP_KEYS:
            problem = (None if value in SETUP_KEYS[key] else
                       f"{key} = {value!r}: one of {', '.join(SETUP_KEYS[key])} expected")
        else:
            problem = f"{key} is not a setup key ({', '.join([*QUALITY, *SETUP_KEYS])})"
        if problem:
            problems.append(f"proposal.md ## {SETUP}: {problem}")
        else:
            rows.append((key, value, why))
    return rows, problems


def setup_value(root, change, key):
    """The owner's start-screen value of `key` for the change, or None."""
    found = [v for k, v, _ in setup_rows(root, change)[0] if k == key]
    return found[-1] if found else None


def contract_review(root, change, known=None):
    """yes when the change has the separate contract and domain review: the owner's choice on
    the start screen, else its lane's steps."""
    chosen = setup_value(root, change, "review.contract") if change else None
    if chosen:
        return chosen
    known = known if known is not None else lanes(root)[0]
    lane = known.get((change_lane(root, change, known) if change else None) or DEFAULT_LANE, {})
    return "yes" if "contract-review" in lane.get("steps", "").split() else "no"


def change_starts(root, change, known, defaults):
    """({key: value}, {key: why}): the starting values of the change's Quality decisions —
    its lane's, then UI E2E (`stages.autotests = yes` when it touches a UI component, unless
    the lane sets autotests or `project.ui_autotests` is off), then the owner's choices on
    the start screen (proposal.md `## Setup`)."""
    lane_name = change_lane(root, change, known) if change else None
    starts = lane_starts(root, known[lane_name]) if lane_name in known else {}
    why = {k: f"lane {lane_name} starting value" for k in starts}
    ui = ui_components(root, change) if change else []
    if (ui and "stages.autotests" not in starts
            and defaults.get("project.ui_autotests", "on") != "off"):
        starts["stages.autotests"] = "yes"
        why["stages.autotests"] = f"UI E2E: the change touches {', '.join(ui)}"
    for key, value, reason in (setup_rows(root, change)[0] if change else []):
        if key in QUALITY:
            starts[key] = value
            why[key] = f"chosen at the start{': ' + reason if reason else ''}"
    if security_required_by(root) and "stages.security" in starts:
        starts["stages.security"] = "yes"
    return starts, why


def ui_autotests_note(root, change, values, defaults, why):
    """A note when the change touches a UI component and still decides autotests = no."""
    ui = ui_components(root, change)
    if (not ui or values["stages.autotests"] != "no"
            or defaults.get("project.ui_autotests", "on") == "off"):
        return None
    lane_name = change_lane(root, change)
    if lane_name and lanes(root)[0].get(lane_name, {}).get("autotests") == "no":
        return None
    return (f"stages.autotests = no while the change touches UI component(s) "
            f"{', '.join(ui)} (UI E2E starts on): {why or 'no reason given'}")


def effective(root, change=None):
    """(values, problems, notes): defaults with the change's decisions applied.

    Problems fail `check`; notes are values looser than the project default, which the plan
    review must name.
    """
    defaults, problems, recorded = load(root)
    values, notes = dict(defaults), []
    if recorded:
        problem = security_problem(root, defaults, DEFAULTS_FILE)
        problems += [problem] if problem else []
    known, lane_issues = lanes(root)
    problems += lane_issues
    if not change:
        return values, problems, notes
    lane_name = change_lane(root, change, known)
    problem = lane_unknown(root, change, known)
    problems += [problem] if problem else []
    problems += setup_rows(root, change)[1]
    starts = change_starts(root, change, known, defaults)[0]
    rows = table(plan_text(root, change))
    seen, reasons = set(), {}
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
        reasons[key] = why
        if recorded and rank(key, value) < rank(key, defaults[key]):
            hint = f" (lane {lane_name} starts here)" if starts.get(key) == value else ""
            notes.append(f"{key} = {value} is looser than the project default "
                         f"({defaults[key]}): {why or 'no reason given'}{hint}")
    if rows or plan_text(root, change):
        problems += [f"Quality decisions: {k} is missing" for k in QUALITY if k not in seen]
        problem = build_mode_problem(plan_text(root, change))
        problems += [problem] if problem else []
        if not problems:
            notes += floor_notes(root, values)
            note = ui_autotests_note(root, change, values, defaults,
                                     reasons.get("stages.autotests", ""))
            if note and not any(n.startswith("stages.autotests = no") for n in notes):
                notes.append(note)
        if "stages.security" in seen:
            problem = security_problem(root, values, "Quality decisions")
            problems += [problem] if problem else []
    return values, problems, notes


def recipes(text):
    """{target: [recipe lines]} of a makefile: the lines starting with a tab after `target:`."""
    out, current = {}, None
    for line in (text or "").splitlines():
        m = re.match(r"^([A-Za-z0-9_.-]+(?:\s+[A-Za-z0-9_.-]+)*)\s*:(?!=)", line)
        if m and not line.startswith("\t"):
            current = m.group(1).split()
            for t in current:
                out.setdefault(t, [])
        elif line.startswith("\t") and current:
            for t in current:
                out[t].append(line[1:].strip())
        elif line.strip() and not line.startswith("#"):
            current = None
    return out


ADR_REF = re.compile(r"ADR-\d+|\bADR\b")


def is_stub(lines):
    real = [l for l in lines if l and not l.startswith("#")]
    if not real:
        return True
    return all(STUB_LINE.match(l) and not ADR_REF.search(l) for l in real)


def declared_unused(lines):
    """The ADR a target's recipe cites when it only says the target is not used
    (`echo "arch: not used, ADR-0003"`), else None. Such a target counts as configured
    for the needed-targets check, but it has nothing to run."""
    real = [l for l in lines if l and not l.startswith("#")]
    if not real or not all(STUB_LINE.match(l) for l in real):
        return None
    refs = [m.group(0) for m in map(ADR_REF.search, real) if m]
    return refs[0] if refs else None


def contract_files(root):
    """Every contract file under api/ (OpenAPI, AsyncAPI, message schemas, .proto, ABI), as
    sorted relative paths: any file there except a README and dot files such as .gitkeep."""
    out = []
    for dirpath, dirs, files in os.walk(os.path.join(root, CONTRACT_DIR)):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for name in files:
            if not name.startswith(".") and not name.upper().startswith("README"):
                out.append(os.path.relpath(os.path.join(dirpath, name), root).replace(os.sep, "/"))
    return sorted(out)


def needed_targets(root, values, verify=False, change=None):
    need = ["build", "lint", "types", "arch", "test", "test-fast"]
    if contract_files(root):
        need.append("contract")
    if values["tests.mutation"] != "0":
        need += ["mutate-incr"] + (["mutate"] if verify else [])
    if verify and values["stages.autotests"] == "yes":
        need.append("autotests")
    if verify and values["stages.load"] == "yes":
        need.append("loadtests")
    if verify and security_tests_on(root, change):
        need.append("securitytests")
    return need


def stubs(root, values, verify=False, change=None):
    have = recipes(read(os.path.join(root, COMMANDS_FILE)))
    return [t for t in needed_targets(root, values, verify, change)
            if is_stub(have.get(t, []))]


def env_vars(values):
    """{GH_* name: value}: the quality decisions in force as make sees them (`env`)."""
    out = {"GH_TDD_CYCLE": values["process.tdd_cycle"],
           "GH_COVERAGE_DOMAIN": values["tests.coverage_domain"],
           "GH_COVERAGE_OTHER": values["tests.coverage_other"],
           "GH_MUTATION": values["tests.mutation"],
           "GH_TEST_SCOPE": values["tests.scope"],
           "GH_INTEGRATION": values["tests.integration"],
           "GH_PROJECT_KIND": values.get("project.kind") or "new"}
    if values.get("project.base"):
        out["GH_BASE_BRANCH"] = values["project.base"]
    return out


def floor_notes(root, values):
    """With a fintech or crypto pack: values below the built-in defaults, for the plan review."""
    if not security_required_by(root):
        return []
    return [f"{k} = {values[k]} is below the built-in default ({BUILT_IN[k]}) while a "
            f"fintech or crypto pack is enabled" for k in FLOOR_KEYS
            if rank(k, values[k]) < rank(k, BUILT_IN[k])]


def stages(values, root=None, change=None):
    found = [s for s, key in STAGES.items() if values[key] == "yes"]
    return found + (["securitytests"] if root and security_tests_on(root, change) else [])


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


# --- Lanes -----------------------------------------------------------------------------------
# How much ceremony a change gets: .claude/gh/lanes.ini (built in, shipped with the workflow)
# and the team's own lanes in defaults.ini [lane.<name>] (`lane define`). The change's lane is
# the first lane name in its proposal.md `## Lane` section; a `skip_specs: true` change is bug.
LANES_FILE = ".claude/gh/lanes.ini"
BUILT_IN_LANES = ("bug", "small", "medium", "large", "chore")
# The letters lanes had before 3.4, still read in proposal.md `## Lane` and team lanes' `from`.
LANE_ALIASES = {"S": "bug", "Q": "small", "M": "medium", "L": "large"}
DEFAULT_LANE = "medium"  # the settings used while a change has no lane yet
STEPS = ("shape", "design", "plan-review", "contract-review", "scaffold", "guard", "red-green",
         "gate-task", "build:merge", "interim-demo", "review", "verify", "acceptance",
         "branch-check")
# Step tokens before 3.4: read as the new ones (None = dropped: there is no such stop now).
STEP_ALIASES = {"G1": None, "G2": "plan-review", "G2s": "plan-review", "G3": None,
                "G4": "acceptance", "C1": "interim-demo"}
APPROVALS = ("plan-review", "contract-review", "acceptance")
# The irremovable minimum: no lane, built in or the team's own, runs without these steps.
# step -> (the steps that satisfy it, why it stays)
MINIMUM = {
    "plan-review": (("plan-review",), "the owner reviews the plan before the build"),
    "acceptance": (("acceptance",), "the owner accepts the result and reviews the code"),
    "red-green": (("red-green",), "every test fails first, then passes (a refactor keeps its "
                                  "guard tests green instead)"),
    "gate-task": (("gate-task",), "the machine gate of every task"),
    "review": (("review",), "one review pass"),
    "branch-check": (("branch-check",), "the branch is checked before the PR"),
}
# The chore lane (no user-facing behaviour: a dependency, CI, a linter, docs) and team lanes
# built from it: no plan review and no RED; the existing tests, lint and build pass before the
# change and the tests are sealed (`gate-guard`), so they stay green and unchanged.
CHORE = "chore"
CHORE_MINIMUM = {
    "acceptance": MINIMUM["acceptance"],
    "guard": (("guard",), "the existing tests, lint and build pass before the change and the "
                          "tests stay unchanged"),
    "gate-task": MINIMUM["gate-task"],
    "review": MINIMUM["review"],
    "branch-check": MINIMUM["branch-check"],
}
LANE_KEYS = {"summary": "text", "fits": "text", "size": "text", "steps": "steps",
             "plan_checker": ["on", "off"], "verify": ["full", "trace", "off"],
             "build_mode": list(BUILD_MODES), "from": "lane"}
# Keys lanes had before 3.4: a team lane may still set them; they are ignored.
RETIRED_LANE_KEYS = ("time", "shape_rounds", "shape_questions", "scenario_budget")
LANE_NAME = re.compile(r"^[a-z][a-z0-9-]*$")


def lane_name(word):
    """A lane name as written (old letters too) -> the lane's name now."""
    return LANE_ALIASES.get(word, word)


def reserved_lane(name):
    """True when `name` is a built-in lane or one of their old letters (any case)."""
    return name in BUILT_IN_LANES or name.upper() in LANE_ALIASES


def normal_steps(steps):
    """The steps of a lane with old tokens (G2, G4, C1, ...) read as the new ones."""
    out = []
    for step in steps.split():
        step = STEP_ALIASES.get(step, step)
        if step and step not in out:
            out.append(step)
    return " ".join(out)


def lanes_text(root):
    """lanes.ini of the project, else the one shipped beside this script."""
    text = read(os.path.join(root, LANES_FILE))
    if text is None:
        here = os.path.dirname(os.path.abspath(__file__))
        text = read(os.path.join(here, "..", "lanes.ini"))
    return text or ""


def lane_problems(name, lane):
    """The problems of one resolved lane: unknown keys and values, and the minimum."""
    problems = []
    for key, value in lane.items():
        kind = LANE_KEYS.get(key)
        if key in SHORT:
            problem = validate(SHORT[key], value)
            problems += [f"lane {name}: {problem}"] if problem else []
        elif kind is None:
            problems.append(f"lane {name}: unknown key {key} (known: "
                            f"{', '.join(list(LANE_KEYS) + list(SHORT))})")
        elif kind == "count" and not value.isdigit():
            problems.append(f"lane {name}: {key} = {value!r}: a whole number expected")
        elif isinstance(kind, list) and value not in kind:
            problems.append(f"lane {name}: {key} = {value!r}: one of {', '.join(kind)} expected")
    steps = lane.get("steps", "").split()
    unknown = [s for s in steps if s not in STEPS]
    if unknown:
        problems.append(f"lane {name}: unknown step(s) {', '.join(unknown)} "
                        f"(known: {' '.join(STEPS)})")
    minimum = lane_minimum(name, lane)
    for step, (any_of, why) in minimum.items():
        if not any(s in steps for s in any_of):
            problems.append(f"lane {name} drops {step} ({why}): refused. Every lane keeps the "
                            f"irremovable minimum: {', '.join(minimum)}")
    return problems


def is_chore(name, lane):
    """True for the chore lane and a team lane built from it."""
    return name == CHORE or (lane or {}).get("from") == CHORE


def lane_minimum(name, lane):
    """The irremovable minimum of a lane: CHORE_MINIMUM for a chore lane, else MINIMUM."""
    return CHORE_MINIMUM if is_chore(name, lane) else MINIMUM


def chore_change(root, change):
    """True when the change's lane is chore (or a team lane from it); False on any doubt."""
    try:
        known = lanes(root)[0]
        name = change_lane(root, change, known) if change else None
    except Exception:  # a broken lanes file is reported by gate-quality
        return False
    return bool(name) and is_chore(name, known.get(name))


def lanes(root):
    """({name: {key: value}} resolved, problems): the built-in lanes, then the team's own."""
    problems, raw, order = [], {}, []
    try:
        built = parse_ini(lanes_text(root))
    except configparser.Error as e:
        return {}, [f"{LANES_FILE} does not parse: {e}"]
    for name in built.sections():
        raw[name] = {k: " ".join(v.split()) for k, v in built[name].items()
                     if k not in RETIRED_LANE_KEYS}
        order.append(name)
    custom = parse_ini(read(os.path.join(root, DEFAULTS_FILE)))
    for section_name in custom.sections():
        if not section_name.startswith("lane."):
            continue
        name = section_name[5:]
        if not LANE_NAME.match(name) or reserved_lane(name):
            problems.append(f"{DEFAULTS_FILE}: [lane.{name}]: a lane name is lower-case "
                            f"kebab-case and not a built-in lane ({', '.join(BUILT_IN_LANES)})")
            continue
        values = {k: " ".join(v.split()) for k, v in custom[section_name].items()
                  if k not in RETIRED_LANE_KEYS}
        if values.get("from"):
            values["from"] = lane_name(values["from"])
        if values.get("steps"):
            values["steps"] = normal_steps(values["steps"])
        raw[name] = {k: v for k, v in values.items() if v}
        order.append(name)
    out = {}
    for name in order:
        base = raw[name].get("from")
        lane = {}
        if base is not None and name not in BUILT_IN_LANES:
            if base not in raw or base == name or raw[base].get("from"):
                problems.append(f"lane {name}: from = {base!r}: a built-in lane expected")
            else:
                lane.update(raw[base])
        elif name not in BUILT_IN_LANES:
            lane.update(raw.get(DEFAULT_LANE, {}))
        lane.update(raw[name])
        out[name] = lane
        problems += [f"{DEFAULTS_FILE if name not in BUILT_IN_LANES else LANES_FILE}: {p}"
                     for p in lane_problems(name, lane)]
    return out, problems


def lane_section_body(text):
    m = re.search(r"^##\s+Lane\s*$(.*?)(?=^##\s|\Z)", text or "", re.M | re.S | re.I)
    return m


def change_lane(root, change, known=None):
    """The change's lane: the first known lane name (or old letter) in proposal.md `## Lane`;
    bug for a `skip_specs: true` change; None when not chosen yet."""
    known = known if known is not None else lanes(root)[0]
    base = os.path.join(root, CHANGES, change)
    m = lane_section_body(read(os.path.join(base, "proposal.md")))
    if m:
        body = re.sub(r"<!--.*?-->", "", m.group(1), flags=re.S)
        for word in re.findall(r"[A-Za-z][A-Za-z0-9-]*", body):
            if lane_name(word) in known:
                return lane_name(word)
    if re.search(r"^skip_specs:\s*true", read(os.path.join(base, ".openspec.yaml")) or "", re.M):
        return "bug"
    return None


def lane_unknown(root, change, known):
    """A problem when proposal.md has a `## Lane` text but names no known lane."""
    m = lane_section_body(read(os.path.join(root, CHANGES, change, "proposal.md")))
    body = re.sub(r"<!--.*?-->", "", m.group(1), flags=re.S).strip() if m else ""
    if body and change_lane(root, change, known) is None:
        return (f"proposal.md ## Lane names no known lane ({', '.join(known)}): "
                f"`gh_quality.py lane set <name>`")
    return None


def lane_starts(root, lane):
    """{quality key: value} the lane starts the change's Quality decisions with; a fintech or
    crypto pack keeps stages.security = yes."""
    out = {SHORT[k]: v for k, v in lane.items() if k in SHORT}
    if security_required_by(root) and "stages.security" in out:
        out["stages.security"] = "yes"
    return out


def lane_value(lane, key, defaults):
    """One setting of a resolved lane; quality keys fall back to the project defaults."""
    if key == "approvals":
        steps = lane.get("steps", "").split()
        return " ".join(s for s in steps if s in APPROVALS)
    full = SHORT.get(key, key)
    if full in QUALITY:
        return lane.get(full.split(".", 1)[1], defaults[full])
    return lane.get(key, "")


def lane_summary(root, name, lane, defaults):
    steps = lane.get("steps", "").split()
    stops = [s.replace("-", " ") for s in lane_value(lane, "approvals", defaults).split()]
    starts = lane_starts(root, lane)
    lines = [f"{name} — {lane.get('summary', '')}",
             f"  fits: {lane.get('fits', '')}",
             f"  size: {lane.get('size', '')}; owner stops: {', '.join(stops)}; "
             f"steps: {' '.join(steps)}",
             f"  plan-checker: {lane.get('plan_checker', 'on')}; verify: "
             f"{lane.get('verify', 'full')}; build mode: {lane.get('build_mode', 'iteratively')}"]
    if starts:
        lines.append("  starts with: " + ", ".join(f"{k} = {v}" for k, v in starts.items()))
    if name not in BUILT_IN_LANES:
        lines[0] += " (own lane, defaults.ini)"
    return "\n".join(lines)


def set_change_lane(root, change, name, why=""):
    """Write `name` as the lane of `change` into proposal.md `## Lane`."""
    path = os.path.join(root, CHANGES, change, "proposal.md")
    text = read(path)
    if text is None:
        return f"{CHANGES}/{change}/proposal.md does not exist yet"
    known = lanes(root)[0]
    line = f"{name} — {why}" if why else name
    m = lane_section_body(text)
    if m:
        body = m.group(1)
        parts = re.split(r"(<!--.*?-->)", body, flags=re.S)
        done = False
        for i, part in enumerate(parts):
            if done or part.startswith("<!--"):
                continue
            for word in re.finditer(r"[A-Za-z][A-Za-z0-9-]*", part):
                if lane_name(word.group(0)) in known:
                    if why:
                        end = part.find("\n", word.start())
                        end = len(part) if end < 0 else end
                        parts[i] = part[:word.start()] + line + part[end:]
                    else:
                        parts[i] = part[:word.start()] + name + part[word.end():]
                    done = True
                    break
        body = "".join(parts)
        if not done:
            body = body.rstrip("\n") + f"\n\n{line}\n\n"
        text = text[:m.start(1)] + body + text[m.end(1):]
    else:
        text = text.rstrip("\n") + f"\n\n## Lane\n\n{line}\n"
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return None


def define_lane(root, name, pairs):
    """Save the team's own lane as [lane.<name>] in defaults.ini (replacing an older one)."""
    if not LANE_NAME.match(name) or reserved_lane(name):
        return (f"lane name {name!r}: lower-case kebab-case, not a built-in lane "
                f"({', '.join(BUILT_IN_LANES)})")
    values = {}
    for pair in pairs:
        if "=" not in pair:
            return f"{pair!r}: key=value expected"
        key, value = pair.split("=", 1)
        if key.strip() in RETIRED_LANE_KEYS:
            continue
        values[key.strip()] = " ".join(value.split())
    values.setdefault("from", DEFAULT_LANE)
    values["from"] = lane_name(values["from"])
    if values.get("steps"):
        values["steps"] = normal_steps(values["steps"])
    known = lanes(root)[0]
    if values["from"] not in BUILT_IN_LANES or values["from"] not in known:
        return f"from = {values['from']!r}: a built-in lane expected ({', '.join(BUILT_IN_LANES)})"
    lane = dict(known[values["from"]])
    lane.update(values)
    problems = lane_problems(name, lane)
    if problems:
        return "\n".join(problems)
    path = os.path.join(root, DEFAULTS_FILE)
    out, skip = [], False
    for line in (read(path) or "").splitlines():
        m = re.match(r"^\[([^\]]+)\]\s*$", line)
        if m:
            skip = m.group(1) == f"lane.{name}"
        if not skip:
            out.append(line)
    while out and not out[-1].strip():
        out.pop()
    out += ([""] if out else []) + [f"[lane.{name}]"] + [f"{k} = {v}" for k, v in values.items()]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    return None


def active_change(root):
    return (read(os.path.join(root, ".claude/change")) or "").strip() or None


def lane_command(root, args, change):
    """`lane list | get [KEY] | set NAME [WHY…] | define NAME key=value…`."""
    known, problems = lanes(root)
    defaults = load(root)[0]
    sub, rest = (args[0], args[1:]) if args else ("list", [])
    if sub == "list":
        for p in problems:
            print(f"gh-quality: {p}")
        print("\n".join(lane_summary(root, n, l, defaults) for n, l in known.items()))
        return 1 if problems else 0
    if sub == "define":
        if not rest:
            print("gh-quality: lane define NAME [from=bug|small|medium|large|chore] key=value…")
            return 2
        problem = define_lane(root, rest[0], rest[1:])
        if problem:
            print(f"gh-quality: {problem}")
            return 1
        print(lane_summary(root, rest[0], lanes(root)[0][rest[0]], defaults))
        return 0
    change = change or active_change(root)
    if sub == "set":
        if not rest or not change:
            print("gh-quality: lane set NAME [WHY…] needs an active change (.claude/change or --change)")
            return 2
        name = lane_name(rest[0])
        if name not in known:
            print(f"gh-quality: unknown lane {rest[0]} (known: {', '.join(known)})")
            return 1
        problem = set_change_lane(root, change, name, " ".join(rest[1:]))
        if problem:
            print(f"gh-quality: {problem}")
            return 1
        return 0
    if sub == "get":
        name = change_lane(root, change, known) if change else None
        if not rest:
            print(name or "")
            return 0
        key = rest[0]
        if key not in LANE_KEYS and key != "approvals" and SHORT.get(key, key) not in QUALITY:
            print(f"gh-quality: unknown lane key {key}")
            return 2
        lane = known.get(name or DEFAULT_LANE, {})
        if SHORT.get(key, key) in QUALITY:
            print(lane_starts(root, lane).get(SHORT.get(key, key), defaults[SHORT.get(key, key)]))
        else:
            print(lane_value(lane, key, defaults) or {"plan_checker": "on", "verify": "full",
                                                      "build_mode": "iteratively"}.get(key, ""))
        return 0
    print(f"gh-quality: lane {sub}: one of list, get, set, define expected")
    return 2


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("command",
                        choices=["check", "get", "env", "show", "stages", "table", "set", "record",
                                 "stubs", "branch", "lane", "contracts", "plugins"])
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("args", nargs="*")
    parser.add_argument("--change")
    parser.add_argument("--root", default=".")
    a = parser.parse_args(argv)
    if a.change and not CHANGE_NAME.match(a.change):
        parser.error(f"invalid change name {a.change!r}")
    if a.command in ("stages", "record") and not a.change:
        parser.error("--change is required")
    if a.command == "contracts":
        for path in contract_files(a.root):
            print(path)
        return 0
    if a.command == "plugins":
        try:
            on, why, changed = sync_plugins(a.root, a.change)
        except (configparser.Error, ValueError) as e:
            print(f"gh-quality: cannot switch the plugins: {e}")
            return 1
        print(f"plugins: security {'on' if on else 'off'} ({why})")
        if changed:
            print(f"plugins: {RELOAD_HINT}")
        return 0
    if a.command == "lane":
        try:
            return lane_command(a.root, a.args, a.change)
        except configparser.Error as e:
            print(f"gh-quality: {DEFAULTS_FILE} does not parse: {e}")
            return 1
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
        if a.args == [BUILD_MODE_KEY]:
            mode = build_mode(a.root, a.change) if a.change else None
            mode = mode or (setup_value(a.root, a.change, BUILD_MODE_KEY) if a.change else None)
            if not mode:
                known = lanes(a.root)[0]
                lane_name = change_lane(a.root, a.change, known) if a.change else None
                mode = known.get(lane_name or DEFAULT_LANE, {}).get("build_mode")
            print(mode or "iteratively")
            return 0
        if a.args == ["review.contract"]:
            print(contract_review(a.root, a.change))
            return 0
        if len(a.args) != 1 or a.args[0] not in {**OWNER, **PROJECT, **BUILD, **QUALITY}:
            parser.error("get takes one known key")
        print(values.get(a.args[0], ""))
    elif a.command == "env":
        for name, value in env_vars(values).items():
            print(f"{name}={value}")
    elif a.command == "branch":
        if len(a.args) != 1:
            parser.error("branch takes the change name")
        print(pr_branch(values, a.args[0]))
    elif a.command == "show":
        for key in [*OWNER, *PROJECT, *BUILD, *QUALITY]:
            print(f"{key} = {values.get(key, '')}")
    elif a.command == "stages":
        print(" ".join(stages(values, a.root, a.change)))
    elif a.command == "stubs":
        found = stubs(a.root, values, a.verify, a.change)
        for t in found:
            print(f"gh-quality: make {t} is still a stub in {COMMANDS_FILE}; the approved "
                  "quality decisions need it (fill it with the approved command, or an echo "
                  "naming the ADR that drops it)")
        return 1 if found or problems else 0
    elif a.command == "table":
        defaults, _, recorded = load(a.root)
        starts, why = change_starts(a.root, a.change, lanes(a.root)[0], defaults)
        print("| Key | Value | Why |\n|---|---|---|")
        for key in QUALITY:
            if key in starts:
                print(f"| {key} | {starts[key]} | {why[key]} |")
                continue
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
        starts, why = change_starts(a.root, a.change, lanes(a.root)[0], load(a.root)[0])
        kept = [k for k in QUALITY if k in starts and values[k] == starts[k]]
        for key in QUALITY:
            if key not in kept:
                set_key(a.root, key, values[key])
        print(f"recorded the quality decisions of {a.change} as the project defaults")
        if kept:
            print("left out (the change's starting values, not project defaults): "
                  + "; ".join(f"{k} ({why[k]})" for k in kept))
    return 1 if problems and a.command not in ("show", "table", "set") else 0


if __name__ == "__main__":
    sys.exit(main())
