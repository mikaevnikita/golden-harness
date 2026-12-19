#!/usr/bin/env python3
"""Install, update, check and remove the golden-harness workflow in a git repository.

Run it from the template (a checkout of golden-harness, `template/` inside it) against the
target repository; `/gh-setup` (the global skill) does exactly that:

  plan      --target DIR [--for apply|update]   what apply / update would do (the setup card)
  apply     --target DIR                        first install
  update    --target DIR                        newer engine over an installed one
  doctor    --target DIR                        is the installation complete and wired up
  uninstall --target DIR [--purge] [--force]    take the workflow out again

Common options: --source DIR (the template; default: the one this script lives in), --json,
--allow-dirty (apply / update on a working tree with uncommitted changes).

Every file of the template is in one of three classes:
- engine  — the workflow itself (.claude/gh/ but the project files, agents, hooks, skills,
            the output style, the rules entry, the OpenSpec schema). Installed and replaced on
            update. A file the target already has with other content and that this installer
            did not write is a conflict: nothing is installed until the owner resolves it. An
            engine file changed locally since the last install is saved to
            .claude/gh/backup/<old version>/ before update replaces it.
- project — written once, then owned by the project: PROJECT.md, defaults.ini, paths.ini,
            commands.mk, suppressions.txt, the gate canaries (.claude/gh/canaries/, written
            with the skeleton), the stage file, the protected / read-only lists, the glossary
            and the ADR index. Never replaced, never removed without --purge.
- merge   — combined with what the target has: the Claude Code settings in
            .claude/settings.local.json (hooks, the vendored marketplaces and plugins) and
            .git/info/exclude (one marked block).

Everything stays on this machine: nothing of the workflow is committed. The engine and project
files and WORK_FILES (the stage files, the change documents, the reports) are listed in
.git/info/exclude; only code, tests and the lasting documents (living specs, ADRs,
architecture, glossary) go to git. The project's .gitignore is never touched.

`update` needs an install of 2.0 or newer: an older one (the `.claude/wf/` folder before 1.0,
the `shared` mode before 2.0) is updated with a 2.x installer first. Workflow files that git
tracks are listed with the `git rm -r --cached` command that untracks them; the installer never
runs it.
Update also removes `"model"` and `"effortLevel"` from .claude/settings.local.json when they
hold what 2.x wrote there for the main session (3.0 leaves the main session's model to the
owner); other values are the owner's and stay.
Update also brings a 3.3 PROJECT.md to 3.4: its fill-in paragraphs (matched exactly; now in
project-guide.md) are replaced and bare `@rules/...` lines become code spans. A 3.3 profile
edited locally is backed up like any engine file; the card names, per edited section, the
`profiles/<kind>/<section>.md` file the edit belongs in now.

The root CLAUDE.md, the project's build files and CI are never touched: Claude Code loads the
workflow from .claude/rules/golden-harness.md. Records: .claude/gh/install.ini (mode = local,
version, source, dates) and .claude/gh/installed.txt (sha256 of every engine file written;
agents hashed without their model, effort and window lines, which gh_models.py rewrites).
Standard library only.
"""
import argparse
import configparser
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

TEMPLATE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
INSTALL_FILE = ".claude/gh/install.ini"
INSTALLED_FILE = ".claude/gh/installed.txt"
VERSION_FILE = ".claude/gh/VERSION"
BACKUP_DIR = ".claude/gh/backup"
PROJECT_FILES = {
    ".claude/gh/PROJECT.md", ".claude/gh/defaults.ini", ".claude/gh/paths.ini",
    ".claude/gh/commands.mk", ".claude/gh/suppressions.txt", ".claude/phase",
    ".claude/protected-interfaces.txt", ".claude/readonly-files.txt",
}
PROJECT_DIRS = (".claude/gh/canaries",)  # written by the project, removed only by --purge
SETTINGS_SOURCE = ".claude/settings.json"
OUR_ATTRIBUTION = {"commit": "", "pr": "", "sessionUrl": False}
SETTINGS_FILE = ".claude/settings.local.json"
WRITES = (".claude", "openspec")  # every path apply/update may change
NOT_SHIPPED = (INSTALL_FILE, INSTALLED_FILE, BACKUP_DIR + "/", ".gitignore")
STATE_FILES = [".claude/phase", ".claude/change", ".claude/fix-round", ".claude/test-fix",
               ".claude/amend", ".claude/phase-log", ".claude/timing.json",
               ".claude/wave", ".claude/wave-agents.json", ".claude/wave-agents.lock",
               ".claude/wave.lock", ".claude/seal.lock",
               ".claude/done-gate.json", ".claude/done-gate.lock",
               ".claude/waiting.json", ".claude/waiting.lock",
               ".claude/guard-unlock.json", ".claude/guard-log"]
UNLOCK_FILE = ".claude/guard-unlock.json"  # gh_guard.py: the owner's unlock, and the deny rules it lifted
# The static second lock (permissions.deny of the template's settings.json, kept equal to
# gh_guard.DENY_RULES by a test): merged into the target's settings beside the user's own rules.
OUR_DENY = ("Edit(/.claude/hooks/**)", "Edit(/.claude/gh/vendor/**)", "Edit(/.claude/gh/scripts/**)",
            "Edit(/.claude/settings.json)", "Edit(/.claude/settings.local.json)")
HOOK_FIELDS = ("timeout", "onFailure")  # updated on our hooks already in the settings
OPENSPEC_CONFIG = "openspec/config.yaml"
# What `openspec init --tools claude` (2.3) writes besides openspec/: its skills, one shared
# copy in .agents/skills/ (with the list of tools set up) and links to it in .claude/skills/.
# init has no flag that skips the shared folder.
OPENSPEC_SKILLS = [".agents/skills/openspec*", ".agents/skills/.openspec-target",
                   ".claude/skills/openspec*"]
# Left out of the exclude block and of the untrack list when the team already tracks
# openspec/config.yaml (it runs OpenSpec itself and may commit these).
OPENSPEC_INIT = [OPENSPEC_CONFIG] + OPENSPEC_SKILLS
# Everything of the workflow besides its engine and project files: listed in
# .git/info/exclude, never committed. A test checks each one against the default *Release
# exclusions* of PROJECT.md.
WORK_FILES = STATE_FILES + [SETTINGS_FILE, "openspec/changes/", "openspec/schemas/tdd-clean/",
                            OPENSPEC_CONFIG, "docs/build/", "docs/verify/", "docs/release/",
                            "docs/explain/", ".scratch/"] + OPENSPEC_SKILLS
LEGACY_DIR = ".claude/wf"  # the engine's folder before 1.0: refused, update with 2.x first
OLDEST_UPDATE = (2, 0)  # update needs an install of this version or newer
BLOCK_START = "# >>> golden-harness (managed by gh_install.py; do not edit inside)"
BLOCK_END = "# <<< golden-harness"
REQUIRED_HOOKS = (".claude/hooks/guard_paths.py", ".claude/hooks/session_start.py")
OUR_HOOKS = REQUIRED_HOOKS + (".claude/gh/scripts/gh_timing.py",  # timing, done gate: optional for doctor
                              ".claude/hooks/done_gate.py")
OUR_MARKETPLACES = ("trailofbits-vendored", "mattpocock-vendored")
DEFAULTS_FILE = ".claude/gh/defaults.ini"
# 2.x wrote the main session's model into the settings as "model" and "effortLevel", from
# `main` in [models] of defaults.ini or, when empty, from the preset (custom or none: balanced).
# No record of it was kept, so update removes the two keys only when they hold these values.
OLD_MAIN_MODEL = {"balanced": "opus/high", "max": "fable/high", "economy": "sonnet/high"}
MANIFESTS = {  # build files that tell the stack, for the setup card
    "package.json": "Node", "pyproject.toml": "Python", "requirements.txt": "Python",
    "setup.py": "Python", "go.mod": "Go", "Cargo.toml": "Rust", "pom.xml": "Java (Maven)",
    "build.gradle": "JVM (Gradle)", "build.gradle.kts": "JVM (Gradle)",
    "Package.swift": "Swift", "pubspec.yaml": "Dart / Flutter", "Gemfile": "Ruby",
    "composer.json": "PHP", "foundry.toml": "Solidity (Foundry)",
    "hardhat.config.ts": "Solidity (Hardhat)", "hardhat.config.js": "Solidity (Hardhat)",
    "mix.exs": "Elixir", "CMakeLists.txt": "C / C++ (CMake)",
}


class Refused(Exception):
    """A precondition failed: nothing was written."""


# ---------------------------------------------------------------------------- small helpers

def git(target, *args, check=True):
    r = subprocess.run(["git", *args], cwd=target, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise Refused(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout


def read_text(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return None


def write_text(path, text):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def file_hash(rel, path):
    """sha256 of a file; an agent is hashed without its `model:` / `effort:` /
    `autoCompactWindow:` lines."""
    with open(path, "rb") as f:
        data = f.read()
    if rel.startswith(".claude/agents/") and rel.endswith(".md"):
        data = re.sub(rb"(?m)^(model|effort|autoCompactWindow):.*\n", b"", data)
    return hashlib.sha256(data).hexdigest()


def classify(rel):
    if rel in PROJECT_FILES:
        return "project"
    if rel == SETTINGS_SOURCE:
        return "merge"
    return "engine"


def source_files(source):
    """Relative paths of the template's files, without caches and install records."""
    out = []
    for dirpath, dirnames, filenames in os.walk(source):
        dirnames[:] = sorted(d for d in dirnames if d not in ("__pycache__", ".git"))
        for name in sorted(filenames):
            if name == ".DS_Store" or name.endswith(".pyc"):
                continue
            rel = os.path.relpath(os.path.join(dirpath, name), source).replace(os.sep, "/")
            if rel in NOT_SHIPPED or rel.startswith(BACKUP_DIR + "/"):
                continue
            out.append(rel)
    return out


def version_of(root):
    return (read_text(os.path.join(root, VERSION_FILE)) or "unknown").strip()


def load_install(target):
    cfg = configparser.ConfigParser()
    text = read_text(os.path.join(target, INSTALL_FILE))
    if text is None:
        return None
    cfg.read_string(text)
    return dict(cfg["install"]) if cfg.has_section("install") else {}


def load_installed(target):
    out = {}
    for line in (read_text(os.path.join(target, INSTALLED_FILE)) or "").splitlines():
        if line.strip() and not line.startswith("#"):
            digest, rel = line.split(None, 1)
            out[rel.strip()] = digest
    return out


def exclude_file(target):
    path = git(target, "rev-parse", "--git-path", "info/exclude").strip()
    return path if os.path.isabs(path) else os.path.join(target, path)


def tracked(target, prefix):
    return [p for p in git(target, "ls-files", "-z", "--", prefix).split("\0") if p]


# ------------------------------------------------------------------------------- merges

def merge_settings(current, ours, lifted=()):
    """`current` with our hooks, marketplaces, plugins and deny rules added (the user's own
    entries kept; our hooks already there get our `timeout` and `onFailure`); deny rules in
    `lifted` (taken out by an open unlock of the guard) stay out until it closes.
    (new dict, what was added)."""
    new = json.loads(json.dumps(current))
    added = []
    have = {h.get("command") for groups in new.get("hooks", {}).values()
            for g in groups for h in g.get("hooks", [])}
    fields = {h.get("command"): {k: h[k] for k in HOOK_FIELDS if k in h}
              for groups in ours.get("hooks", {}).values() for g in groups
              for h in g.get("hooks", [])}
    for groups in new.get("hooks", {}).values():
        for g in groups:
            for h in g.get("hooks", []):
                want = fields.get(h.get("command")) or {}
                if any(h.get(k) != v for k, v in want.items()):
                    h.update(want)
                    if "hook timeouts and failure mode" not in added:
                        added.append("hook timeouts and failure mode")
    for event, groups in ours.get("hooks", {}).items():
        for group in groups:
            if all(h.get("command") in have for h in group.get("hooks", [])):
                continue
            new.setdefault("hooks", {}).setdefault(event, []).append(group)
            added.append(f"hook {event}" + (f" ({group['matcher']})" if group.get("matcher") else ""))
    for key in ("extraKnownMarketplaces", "enabledPlugins"):
        for name, value in ours.get(key, {}).items():
            if name not in new.get(key, {}):
                new.setdefault(key, {})[name] = value
                added.append(f"{'marketplace' if key == 'extraKnownMarketplaces' else 'plugin'} {name}")
    rules = [r for r in (ours.get("permissions") or {}).get("deny") or [] if r not in lifted]
    deny = new.get("permissions", {}).get("deny") if isinstance(new.get("permissions"), dict) else None
    missing = [r for r in rules if r not in (deny or [])]
    if missing and isinstance(new.setdefault("permissions", {}), dict):
        new["permissions"].setdefault("deny", []).extend(missing)
        added.append(f"deny rules ({len(missing)}): edits of the guard, the engine's scripts and "
                     "the settings")
    if "attribution" in ours and "attribution" not in new:
        new["attribution"] = ours["attribution"]
        added.append("attribution off (no Claude lines in commits and PRs)")
    return new, added


def old_main_model(target, settings):
    """{"model": ..., "effortLevel": ...} when `settings` hold exactly what 2.x wrote for the
    main session from defaults.ini, else {}."""
    cfg = configparser.ConfigParser(interpolation=None, inline_comment_prefixes=(";", "#"))
    try:
        cfg.read_string(read_text(os.path.join(target, DEFAULTS_FILE)) or "")
    except configparser.Error:
        return {}
    models = cfg["models"] if cfg.has_section("models") else {}
    value = " ".join(models.get("main", "").split()) or OLD_MAIN_MODEL.get(
        " ".join(models.get("preset", "").split()), OLD_MAIN_MODEL["balanced"])
    model, _, effort = value.partition("/")
    old = {"model": model, "effortLevel": effort}
    return old if all(settings.get(k) == v for k, v in old.items()) else {}


def ours_hook(group):
    return any(any(p in (h.get("command") or "") for p in OUR_HOOKS) for h in group.get("hooks", []))


def unmerge_settings(current):
    """`current` without our hooks, marketplaces and plugins."""
    new = json.loads(json.dumps(current))
    hooks = new.get("hooks", {})
    for event in list(hooks):
        hooks[event] = [g for g in hooks[event] if not ours_hook(g)]
        if not hooks[event]:
            del hooks[event]
    if "hooks" in new and not hooks:
        del new["hooks"]
    for name in OUR_MARKETPLACES:
        new.get("extraKnownMarketplaces", {}).pop(name, None)
    for name in list(new.get("enabledPlugins", {})):
        if name.split("@")[-1] in OUR_MARKETPLACES:
            del new["enabledPlugins"][name]
    for key in ("extraKnownMarketplaces", "enabledPlugins"):
        if key in new and not new[key]:
            del new[key]
    if new.get("attribution") == OUR_ATTRIBUTION:
        del new["attribution"]
    perms = new.get("permissions")
    if isinstance(perms, dict) and isinstance(perms.get("deny"), list):
        perms["deny"] = [r for r in perms["deny"] if r not in OUR_DENY]
        if not perms["deny"]:
            del perms["deny"]
        if not perms:
            del new["permissions"]
    return new


def lifted_rules(target, rel):
    """The deny rules an open unlock of the guard took out of `rel` in the target."""
    try:
        data = json.loads(read_text(os.path.join(target, UNLOCK_FILE)) or "{}")
        return tuple((data.get("lifted") or {}).get(rel) or ())
    except (ValueError, AttributeError):
        return ()


def with_block(text, lines):
    """`text` with our marked block replaced by `lines` (removed when `lines` is empty)."""
    text = text or ""
    text = re.sub(rf"\n?{re.escape(BLOCK_START)}\n.*?{re.escape(BLOCK_END)}\n?", "\n", text,
                  flags=re.S).rstrip("\n")
    if lines:
        text = (text + "\n\n" if text else "") + "\n".join([BLOCK_START, *lines, BLOCK_END])
    return text + "\n" if text else ""


def team_claude_files(target, ours):
    """Files of .claude/ that git tracks and that are not the workflow's (the team's own)."""
    ours = set(ours) | set(STATE_FILES) | {SETTINGS_FILE, INSTALL_FILE, INSTALLED_FILE}
    return [p for p in tracked(target, ".claude")
            if p not in ours and not p.startswith(".claude/gh/")]


def ignore_lines(ours, team_claude, config_ours):
    """What the exclude block lists: `.claude/` as one line when the team has nothing of its
    own there, else each of our files (folders that are wholly ours as one line); then the rest
    of WORK_FILES. Living specs, ADRs, architecture.md and the glossary stay visible."""
    lines = []
    if team_claude:
        for rel in sorted(ours + [w for w in WORK_FILES if w.startswith(".claude/")]):
            if not rel.startswith(".claude/"):
                continue
            parts = rel.split("/")
            if rel.startswith(".claude/gh/"):
                line = "/.claude/gh/"
            elif rel.startswith(".claude/skills/"):  # a skill folder; OpenSpec's are links
                line = "/" + "/".join(parts[:3]) + ("/" if len(parts) > 3 else "")
            else:
                line = "/" + rel
            if line not in lines:
                lines.append(line)
        lines.append("/.claude/**/__pycache__/")
    else:
        lines.append("/.claude/")
    for rel in WORK_FILES:
        if rel.startswith(".claude/") or (rel in OPENSPEC_INIT and not config_ours):
            continue
        lines.append("/" + rel)
    for rel in sorted(ours):  # other files of the template, outside .claude/ and our schema
        if not rel.startswith((".claude/", "openspec/schemas/tdd-clean/")):
            lines.append("/" + rel)
    return lines


def tracked_work(target, ours, config_ours):
    """Workflow files git tracks (committed by mistake): what `git rm -r --cached` takes out
    of the index."""
    paths = list(ours)
    paths += [w for w in WORK_FILES if w not in OPENSPEC_INIT or config_ours]
    paths += [".claude/gh/"]
    out = set()
    for p in paths:
        out.update(tracked(target, p.rstrip("/")))
    return sorted(out)


def untrack_command(files):
    """The command that takes `files` out of git (the files stay on disk)."""
    return "git rm -r -q --cached -- " + " ".join(files) if files else ""


def version_tuple(text):
    try:
        return tuple(int(x) for x in str(text).split(".")[:2])
    except ValueError:
        return (0, 0)


# --------------------------------------------------------------------------------- detect

def detect(target):
    """What the repository already has, for the setup card (bootstrap does the real work)."""
    files = [p for p in git(target, "ls-files", "-z").split("\0") if p]
    stacks, manifests = [], []
    for p in files:
        name = p.rsplit("/", 1)[-1]
        if name in MANIFESTS and p.count("/") <= 2:
            manifests.append(p)
            if MANIFESTS[name] not in stacks:
                stacks.append(MANIFESTS[name])
    make_targets = []
    makefile = read_text(os.path.join(target, "Makefile"))
    if makefile:
        make_targets = sorted(set(re.findall(r"^([a-zA-Z][\w.-]*)\s*:(?!=)", makefile, re.M)))
    npm_scripts = []
    pkg = read_text(os.path.join(target, "package.json"))
    if pkg:
        try:
            npm_scripts = sorted(json.loads(pkg).get("scripts", {}))
        except (ValueError, AttributeError):
            pass
    ci = [p for p in files if p.startswith(".github/workflows/") or p in (
        ".gitlab-ci.yml", "Jenkinsfile", ".circleci/config.yml", "azure-pipelines.yml",
        "bitbucket-pipelines.yml")]
    code = [p for p in files if not p.startswith((".", "docs/"))]
    return {
        "files": len(files), "has_code": bool(code), "stacks": stacks, "manifests": manifests,
        "make_targets": make_targets, "npm_scripts": npm_scripts, "ci": ci,
        "claude_md": "CLAUDE.md" in files or os.path.exists(os.path.join(target, "CLAUDE.md")),
        "claude_dir_tracked": bool(tracked(target, ".claude")),
        "openspec": bool(tracked(target, "openspec")),
    }


# ------------------------------------------------------------------------- rule pack lines

# Before 3.4 PROJECT.md enabled rule packs with bare `@rules/<pack>.md` lines, which Claude Code
# imported into every session and subagent. Since 3.4 the line is a code span (not imported):
# the agents read the packs they need. gh_quality still reads both forms.
BARE_PACK_LINE = re.compile(r"^[ \t]*(@rules/[a-z0-9][a-z0-9/_-]*\.md)[ \t]*$", re.M)
PROJECT_MD = ".claude/gh/PROJECT.md"


def migrate_pack_lines(text):
    """(new text, count): bare `@rules/x.md` lines of `## Rule packs` written as code spans."""
    m = re.search(r"^##\s+Rule packs\s*$(.*?)(?=^##\s|\Z)", text, re.M | re.S)
    if not m:
        return text, 0
    body, count = BARE_PACK_LINE.subn(r"`\1`", m.group(1))
    return text[:m.start(1)] + body + text[m.end(1):], count


def bare_pack_lines(target):
    """How many bare (imported) rule pack lines the project's PROJECT.md still has."""
    return migrate_pack_lines(read_text(os.path.join(target, PROJECT_MD)) or "")[1]


# ---------------------------------------------------------------- 3.3 prose and profiles

def short_hash(text):
    """sha256 (12 hex digits) of a text with its lines right-stripped and its ends trimmed."""
    norm = "\n".join(line.rstrip() for line in text.strip().split("\n"))
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:12]


# 3.3.x PROJECT.md held fill-in prose that every session loaded (some of it false since 3.4,
# e.g. "enable the packs by keeping their import line"); 3.4 moved it to project-guide.md.
# The paragraphs of 3.3.0-3.3.2 by short_hash, each with what 3.4 has in its place ("" = none).
# A paragraph the project changed has another hash and stays.
PROJECT_POINTER = ("The project's data; what goes in each section and who writes it: "
                   "`.claude/gh/project-guide.md`.")
OLD_PROJECT_PROSE = {
    "20be747d484d": "## Task\n<Where the task lives (read-only), its text copy `.claude/gh/task.md` "
                    "for a PDF, a 2\u20133 line summary.>",
    "9771f9104ccf": "",  # Components: one row per part, the profile file, fullstack
    "1defa59f33d0": "Owner settings and quality defaults: `.claude/gh/defaults.ini` (printed at "
                    "session start;\nchanged only through `gh_quality.py set` and `gh_models.py`).",
    "9ef41185c966": "",  # specs in another language
    "7df0ebaec27d": "Enabled packs, read by the agents for the components they touch (not loaded "
                    "into context):",
    "ead8fd08716a": "",  # other packs are added the same way
    "8ace07e2b846": "",  # Security kits: what they are
    "526e9bcad9e5": "",  # Security kits: the example line
    "300ad1f09bec": "",  # Commands: when they are filled
    "2997780a4932": "",  # writable paths in paths.ini
    "a12ca534dea3": "## Autotests\n<Filled when a change first turns autotests on.>",
    "6bb667e41229": "## Load tests\n<Filled when a change first turns load tests on.>",
    "ed68cdf99679": "## Security tests\n<Filled when a change first turns security tests on.>",
    "a798f7f148f7": "",  # Release exclusions: what release_clean checks (3.3.2)
    "a64a58cd1d12": "",  # the same, 3.3.0 and 3.3.1
}


def migrate_project_prose(text):
    """(new text, count): the 3.3 fill-in paragraphs of PROJECT.md replaced by what 3.4 has,
    and the pointer to project-guide.md added under the title once. The project's data stays."""
    lines, out, i, count = text.split("\n"), [], 0, 0
    while i < len(lines):
        if not lines[i].strip():
            out.append(lines[i])
            i += 1
            continue
        j = i
        while j < len(lines) and lines[j].strip():
            j += 1
        new = OLD_PROJECT_PROSE.get(short_hash("\n".join(lines[i:j])))
        if new is None:
            out += lines[i:j]
        else:
            count += 1
            if new:
                out += new.split("\n")
            elif j + 1 < len(lines) and not lines[j].strip():
                j += 1  # the blank line after a dropped paragraph goes with it
        i = j
    if count and "project-guide.md" not in "\n".join(out):
        title = next((k for k, line in enumerate(out) if line.startswith("# ")), None)
        if title is not None:
            out[title + 1:title + 1] = ["", PROJECT_POINTER]
    return "\n".join(out), count


def old_project_prose(target):
    """How many 3.3 fill-in paragraphs the project's PROJECT.md still has."""
    return migrate_project_prose(read_text(os.path.join(target, PROJECT_MD)) or "")[1]


# 3.3.x kept a profile in one file, `profiles/<kind>.md`; 3.4 made that file an index of
# `profiles/<kind>/<section>.md`. The `## ` sections of 3.3.0-3.3.2 by short_hash (the top part
# before the first heading included): a section of an edited old profile whose hash is not
# here is the owner's edit, and the update card names the file it now belongs in.
OLD_PROFILE_SECTIONS = frozenset((
    "01b544a72664", "03770e4f6e50", "06be28f79475", "0762132ad875", "09ad5559070c", "10895cd46521",
    "115fc9d8798c", "188e5184a876", "1b2017887a17", "1cdd974d915a", "1d2d6fbb405c", "221c3c0adfab",
    "23bafbefb9d7", "251ae0d45afb", "27d36a82d1c6", "2943bb0054b1", "299c55b5d557", "2b120c63a2cd",
    "317891806608", "3330adfb97ab", "33aae0621d7f", "33c346dc67f7", "345632dde9ff", "38eff59386f6",
    "3c17442e22c2", "3cb792c5384d", "418046721590", "4f60c124f4b1", "50ddff73ca00", "51a3f4c3654b",
    "52855064c7df", "5a03e2e6d8fa", "5b7a04697b06", "5e8966b79a67", "5f2a9b648673", "6032625f4099",
    "62fc74ed1578", "64a967631ab1", "65a1cc1d456a", "6cd81d9b4dc8", "6f0ccd62014e", "6f20367aabd0",
    "73aa41f44202", "755883fff078", "76aad6c19285", "7728c0431c59", "77d9f0de6970", "788033ca2cf4",
    "7f0ccdc751c4", "8047a6985cbe", "81cf581ba1d3", "83cc0aa12c1d", "8514f24b02f7", "8a4a739504e2",
    "8b5a32a0bda9", "8ed5c2c8d903", "8f0dadf3e182", "8f47178037a7", "96071826cf3f", "9637c9c45f71",
    "97705e52485c", "980ba783ba94", "9c17255939cf", "9d7aae47a744", "a3936b9db63d", "a63b0a8bdc81",
    "a945074aa7b3", "ab1b868dc1f4", "ac0d2e234ba6", "ba607a940e89", "bc98d55ca3d7", "c578e6bd9593",
    "c586872b9ffd", "cfae6b42216e", "cfe13c5be9e9", "d1c80af1f119", "d2527073c669", "d6a6c7094db6",
    "d7bd3330239d", "da518195dc56", "deea61bab9dc", "e09fa2fa1df8", "e35d8f82229a", "e577fe90a6b1",
    "e608a2b48097", "e6cf6776d432", "e9d0848c1b98", "ea58b6452f2b", "ee5c8937b7da", "eff7f51604af",
    "f05bd31419ee", "f2f9bffc5b3f", "f521526027f6", "f535f1a1a03f", "f625ddfe20ac", "f70172dca3ea",
    "fa2f4c37a17e", "fa812b092873", "fe6f87658268", "fea575488f92",
))
PROFILE_INDEX = re.compile(r"^\.claude/gh/profiles/([a-z0-9-]+)\.md$")
SECTION_ROW = re.compile(r"^\|\s*([^|`]+?)\s*\|\s*`([^`]+)`\s*\|[ \t]*$", re.M)


def edited_profile_sections(rel, old_text, index_text):
    """[(section, file)] for each section of a 3.3 one-file profile the owner edited, with the
    file of the 3.4 index (`## Sections`) it belongs in; the index itself for the rest."""
    if not re.search(r"^## Architecture\s*$", old_text, re.M):
        return []  # not a 3.3 one-file profile
    files = dict(SECTION_ROW.findall(index_text or ""))
    out = []
    for part in re.split(r"(?m)^(?=## )", old_text):
        if not part.strip() or short_hash(part) in OLD_PROFILE_SECTIONS:
            continue
        head = part.split("\n", 1)[0][3:].strip() if part.startswith("## ") else ""
        out.append((f"## {head}" if head else "the top", files.get(head, rel)))
    return out


def profile_notes(target, source, rels):
    """Card notes: where the edits of each locally changed 3.3 profile belong now."""
    notes = []
    for rel in rels:
        if not PROFILE_INDEX.match(rel):
            continue
        moved = edited_profile_sections(rel, read_text(os.path.join(target, rel)) or "",
                                        read_text(os.path.join(source, rel)))
        if moved:
            notes.append(f"{rel}: your edits are saved to {BACKUP_DIR}/; carry them over to "
                         + "; ".join(f"{head} -> {path}" for head, path in moved))
    return notes


# ----------------------------------------------------------------------------------- plan

def make_plan(target, source, action="apply", allow_dirty=False):
    target, source = os.path.abspath(target), os.path.abspath(source)
    problems, notes = [], []
    if not os.path.isdir(os.path.join(source, ".claude", "gh")):
        raise Refused(f"{source} is not a golden-harness template (no .claude/gh/)")
    if git(target, "rev-parse", "--is-inside-work-tree", check=False).strip() != "true":
        raise Refused(f"{target} is not a git repository (run `git init` first)")
    top = os.path.realpath(git(target, "rev-parse", "--show-toplevel").strip())
    if top != os.path.realpath(target):
        raise Refused(f"run it on the repository root ({top}), not a sub-folder")
    record = load_install(target)
    if os.path.isfile(os.path.join(target, LEGACY_DIR, "install.ini")):
        problems.append("an install from before 1.0 (.claude/wf/): update it with golden-harness "
                        "2.x first, then with this one")
    elif record is not None and (record.get("mode", "shared") != "local"
                                 or version_tuple(record.get("version")) < OLDEST_UPDATE):
        problems.append(f"an install of {record.get('version') or 'an old version'} "
                        f"({record.get('mode', 'shared')} mode): update it with golden-harness "
                        "2.x first, then with this one")
    if action == "apply" and record is not None:
        problems.append("the workflow is already installed: use update")
    if action == "update" and record is None:
        problems.append("the workflow is not installed: use apply")
    found = detect(target)
    # only what the installer writes must be clean: other uncommitted work is never touched
    dirty = git(target, "status", "--porcelain", "--", *WRITES).splitlines()
    if dirty and not allow_dirty:
        problems.append(f"{len(dirty)} uncommitted change(s) in the paths the workflow writes "
                        f"({', '.join(WRITES)}): commit or stash them first (or --allow-dirty)")
    branch = git(target, "branch", "--show-current", check=False).strip()
    has_commits = git(target, "rev-parse", "--verify", "--quiet", "HEAD", check=False).strip() != ""
    installed = load_installed(target)
    engine = {"new": [], "same": [], "update": [], "modified": [], "conflict": [], "remove": [],
              "keep_modified": []}
    project = {"create": [], "keep": []}
    shipped_engine, shipped_project = [], []
    for rel in source_files(source):
        kind = classify(rel)
        src, dst = os.path.join(source, rel), os.path.join(target, rel)
        if kind == "project":
            shipped_project.append(rel)
            project["keep" if os.path.lexists(dst) else "create"].append(rel)
            continue
        if kind != "engine":
            continue
        shipped_engine.append(rel)
        if not os.path.lexists(dst):
            engine["new"].append(rel)
            continue
        have = file_hash(rel, dst)
        if rel not in installed:
            engine["same" if have == file_hash(rel, src) else "conflict"].append(rel)
        elif have != installed[rel]:
            engine["modified"].append(rel)
        elif have != file_hash(rel, src):
            engine["update"].append(rel)
        else:
            engine["same"].append(rel)
    for rel in sorted(set(installed) - set(shipped_engine)):
        dst = os.path.join(target, rel)
        if not os.path.lexists(dst):
            continue
        same = file_hash(rel, dst) == installed[rel]
        engine["remove" if same else "keep_modified"].append(rel)
    if engine["conflict"]:
        problems.append(f"{len(engine['conflict'])} file(s) of the workflow already exist with "
                        "other content (the team's own?): " + ", ".join(engine["conflict"][:8]))
    ours = json.loads(read_text(os.path.join(source, SETTINGS_SOURCE)) or "{}")
    settings_rel = SETTINGS_FILE
    current_text = read_text(os.path.join(target, settings_rel))
    try:
        current = json.loads(current_text) if current_text else {}
    except ValueError:
        current = {}
        problems.append(f"{settings_rel} is not valid JSON: fix it first")
    added = merge_settings(current, ours, lifted_rules(target, settings_rel))[1]
    removed = old_main_model(target, current) if action == "update" else {}
    if action == "update" and not removed and ("model" in current or "effortLevel" in current):
        notes.append(f'{settings_rel}: "model" / "effortLevel" kept: not what 2.x wrote, '
                     "so they are yours")
    ours = shipped_engine + shipped_project
    team_claude = team_claude_files(target, ours)
    # OpenSpec's config is ours unless the team tracks it
    config_ours = not tracked(target, OPENSPEC_CONFIG)
    tracked_files = tracked_work(target, ours, config_ours)
    lines = ignore_lines(ours, bool(team_claude), config_ours)
    if tracked_files:
        notes.append(f"{len(tracked_files)} workflow file(s) are tracked by git; untrack them "
                     f"in one commit of their own: {untrack_command(tracked_files)}")
    if team_claude:
        notes.append(".claude/ already has committed files of the team: they stay as they are")
    prose = old_project_prose(target)
    if prose:
        notes.append(f"{PROJECT_MD}: {prose} fill-in paragraph(s) of 3.3 replaced (what goes in "
                     "each section is now in `.claude/gh/project-guide.md`; your data is untouched)")
    notes += profile_notes(target, source, engine["modified"])
    bare = bare_pack_lines(target)
    if bare:
        notes.append(f"{PROJECT_MD}: {bare} rule pack line(s) rewritten as `@rules/...` code "
                     "spans (the packs stay enabled; agents read them instead of every context "
                     "importing them)")
    return {
        "action": action, "target": target, "source": source, "mode": "local",
        "version": version_of(source),
        "installed_version": (record or {}).get("version"), "branch": branch,
        "has_commits": has_commits, "branches": team_branches(target),
        "engine": engine, "project": project,
        "settings": {"file": settings_rel, "add": added, "remove": removed},
        "ignore": {"file": os.path.relpath(exclude_file(target), target), "lines": lines},
        "tracked_workflow_files": tracked_files,
        "untrack_command": untrack_command(tracked_files),
        "detect": found, "problems": problems, "notes": notes,
        "shipped_engine": shipped_engine,
    }


def card(plan):
    """The plan as a short text card."""
    e, p, d = plan["engine"], plan["project"], plan["detect"]
    head = {"apply": "Install", "update": "Update"}.get(plan["action"], plan["action"])
    ver = plan["version"] if plan["action"] != "update" else \
        f"{plan['installed_version']} -> {plan['version']}"
    out = [f"{head} golden-harness {ver} into {plan['target']} (everything stays on this "
           "machine; only code, tests and lasting docs go to git)"]
    stack = ", ".join(d["stacks"]) or "no build files found"
    out.append(f"Repository: {d['files']} tracked files; stack: {stack}; "
               f"CI: {', '.join(d['ci']) or 'none'}; CLAUDE.md: "
               f"{'yes, kept as is' if d['claude_md'] else 'none'}")
    if d["make_targets"] or d["npm_scripts"]:
        out.append("Commands found: " + ", ".join(
            [f"make {t}" for t in d["make_targets"][:8]] +
            [f"npm run {t}" for t in d["npm_scripts"][:8]]))
    out.append(f"Engine: {len(e['new'])} new, {len(e['update'])} updated, {len(e['same'])} "
               f"unchanged, {len(e['remove'])} removed")
    if e["modified"]:
        out.append(f"  changed locally, saved to {BACKUP_DIR}/ and replaced: " + ", ".join(e["modified"]))
    if e["keep_modified"]:
        out.append("  no longer shipped but changed locally, kept: " + ", ".join(e["keep_modified"]))
    if e["conflict"]:
        out.append("  CONFLICT (exists, not ours): " + ", ".join(e["conflict"]))
    out.append(f"Project files: {len(p['create'])} created, {len(p['keep'])} kept")
    s = plan["settings"]
    out.append(f"Settings: {s['file']}: " + (", ".join(s["add"]) if s["add"] else "nothing to add"))
    if s.get("remove"):
        out.append(f"  removed the main session's model written by 2.x ("
                   + ", ".join(f'"{k}": "{v}"' for k, v in s["remove"].items())
                   + "): the session now runs on your own model (/model)")
    out.append(f"Ignore: {plan['ignore']['file']}: one marked block of "
               f"{len(plan['ignore']['lines'])} line(s)")
    out.append("Not touched: CLAUDE.md, .gitignore, the project's build files, CI, existing code")
    out += [f"Note: {n}" for n in plan["notes"]]
    out += [f"STOP: {x}" for x in plan["problems"]]
    return "\n".join(out)


# ---------------------------------------------------------------------------------- apply

def copy(source, target, rel):
    dst = os.path.join(target, rel)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.lexists(dst):
        os.remove(dst)
    shutil.copy2(os.path.join(source, rel), dst)


def remove_empty_dirs(target, rels):
    dirs = sorted({os.path.dirname(r) for r in rels if os.path.dirname(r)},
                  key=lambda d: -d.count("/"))
    for d in dirs:
        while d:
            full = os.path.join(target, d)
            if os.path.isdir(full) and not os.listdir(full):
                os.rmdir(full)
            else:
                break
            d = os.path.dirname(d)


def write_settings(target, rel, data):
    path = os.path.join(target, rel)
    if data:
        write_text(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    elif os.path.exists(path):
        os.remove(path)


def take_out(target, settings_rel, ignore_path):
    """Remove our settings and our ignore block."""
    text = read_text(os.path.join(target, settings_rel))
    if text:
        data = json.loads(text)
        new = unmerge_settings(data)
        if new != data:
            write_settings(target, settings_rel, new)
    text = read_text(ignore_path)
    if text is not None and BLOCK_START in text:
        new = with_block(text, [])
        if new or ignore_path.endswith("exclude"):
            write_text(ignore_path, new)
        else:
            os.remove(ignore_path)


def run_apply(plan):
    if plan["problems"]:
        raise Refused("; ".join(plan["problems"]))
    target, source, e = plan["target"], plan["source"], plan["engine"]
    if e["modified"]:
        backup = os.path.join(target, BACKUP_DIR, plan["installed_version"] or "unknown")
        for rel in e["modified"]:
            dst = os.path.join(backup, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(os.path.join(target, rel), dst)
    for rel in e["new"] + e["update"] + e["modified"]:
        copy(source, target, rel)
    for rel in e["remove"]:
        os.remove(os.path.join(target, rel))
    remove_empty_dirs(target, e["remove"])
    for rel in plan["project"]["create"]:
        copy(source, target, rel)
    project_md = os.path.join(target, PROJECT_MD)
    text = read_text(project_md)
    if text is not None:
        new = migrate_pack_lines(migrate_project_prose(text)[0])[0]
        if new != text:
            write_text(project_md, new)
    ours = json.loads(read_text(os.path.join(source, SETTINGS_SOURCE)) or "{}")
    rel = SETTINGS_FILE
    current = json.loads(read_text(os.path.join(target, rel)) or "{}")
    merged = merge_settings(current, ours, lifted_rules(target, rel))[0]
    for key in plan["settings"].get("remove", {}):
        merged.pop(key, None)
    write_settings(target, rel, merged)
    path = os.path.join(target, plan["ignore"]["file"])
    write_text(path, with_block(read_text(path), plan["ignore"]["lines"]))
    now = datetime.date.today().isoformat()
    record = load_install(target) or {}
    cfg = configparser.ConfigParser()
    cfg["install"] = {"mode": "local", "version": plan["version"],
                      "source": plan["source"], "installed": record.get("installed", now),
                      "updated": now}
    os.makedirs(os.path.join(target, ".claude", "gh"), exist_ok=True)
    with open(os.path.join(target, INSTALL_FILE), "w", encoding="utf-8") as f:
        f.write("# Written by gh_install.py. mode is always local.\n")
        cfg.write(f)
    out = []
    # gh_models.py writes the agents' models; `gh_quality.py plugins` switches the vendored
    # plugins (security ones only while a security step can run, the read-by-path ones off).
    for script, args in (("gh_models.py", ["apply"]), ("gh_quality.py", ["plugins"])):
        path = os.path.join(target, ".claude", "gh", "scripts", script)
        if os.path.exists(path):
            r = subprocess.run([sys.executable, "-I", path, *args, "--root", target],
                               capture_output=True, text=True)
            out.append((r.stdout + r.stderr).strip())
    out = "\n".join(o for o in out if o)
    lines = ["# sha256 of every engine file gh_install.py wrote (agents without model/effort/window)."]
    lines += [f"{file_hash(rel, os.path.join(target, rel))}  {rel}"
              for rel in plan["shipped_engine"] if os.path.exists(os.path.join(target, rel))]
    write_text(os.path.join(target, INSTALLED_FILE), "\n".join(lines) + "\n")
    return out


def team_branches(target, limit=40):
    """Names of the repository's branches (local and remote), newest first: /gh-setup reads
    the team's naming from them (feature/..., PAY-123-..., ...)."""
    out = git(target, "for-each-ref", "--sort=-committerdate", "--format=%(refname:short)",
              "refs/heads", "refs/remotes", check=False)
    names = []
    for name in out.splitlines():
        name = name.split("/", 1)[1] if name.startswith("origin/") else name
        # gh/ and pr/: the workflow's own branches before 2.0, not the team's naming
        if name not in names and name not in ("HEAD", "origin") and not name.startswith(("gh/", "pr/")):
            names.append(name)
    return names[:limit]


# ------------------------------------------------------------------------- doctor, remove

def doctor(target):
    """(failures, warnings) of an installed workflow."""
    target = os.path.abspath(target)
    fails, warns = [], []
    record = load_install(target)
    if record is None:
        return [f"{INSTALL_FILE} is missing: the workflow is not installed here"], []
    if record.get("mode", "shared") != "local":
        fails.append("an install of the old shared mode (before 2.0): update it with "
                     "golden-harness 2.x first, then with this one")
    installed = load_installed(target)
    for rel, digest in installed.items():
        path = os.path.join(target, rel)
        if not os.path.exists(path):
            fails.append(f"missing engine file {rel}")
        elif file_hash(rel, path) != digest:
            warns.append(f"engine file changed locally: {rel} (update will back it up)")
    entry = read_text(os.path.join(target, ".claude", "rules", "golden-harness.md")) or ""
    if "@../gh/WORKFLOW.md" not in entry:
        fails.append(".claude/rules/golden-harness.md does not import ../gh/WORKFLOW.md")
    prose = old_project_prose(target)
    if prose:
        warns.append(f"{PROJECT_MD} keeps {prose} fill-in paragraph(s) of 3.3 that every session "
                     "loads: run /gh-setup update (it replaces them)")
    bare = bare_pack_lines(target)
    if bare:
        warns.append(f"{PROJECT_MD} imports {bare} rule pack(s) into every context with bare "
                     "`@rules/...` lines: run /gh-setup update (it writes them as code spans)")
    settings_rel = SETTINGS_FILE
    try:
        settings = json.loads(read_text(os.path.join(target, settings_rel)) or "{}")
    except ValueError:
        settings = {}
        fails.append(f"{settings_rel} is not valid JSON")
    commands = {h.get("command", "") for groups in settings.get("hooks", {}).values()
                for g in groups for h in g.get("hooks", [])}
    for hook in REQUIRED_HOOKS:
        if not any(hook in c for c in commands):
            fails.append(f"{settings_rel} has no hook running {hook}")
    if BLOCK_START not in (read_text(exclude_file(target)) or ""):
        fails.append(".git/info/exclude has no golden-harness block (run /gh-setup update)")
    leaked = tracked_work(target, list(installed) + sorted(PROJECT_FILES), False)
    if leaked:
        warns.append(f"{len(leaked)} workflow file(s) are tracked by git (e.g. {leaked[0]}): "
                     f"untrack them in a commit of their own: {untrack_command(leaked)}")
    for tool in ("make", "python3"):
        if shutil.which(tool) is None:
            fails.append(f"`{tool}` is not on PATH")
    if shutil.which("openspec") is None:
        warns.append("OpenSpec CLI not found: the first /gh-shape installs it (with the owner's yes)")
    defaults = configparser.ConfigParser(inline_comment_prefixes=(";",))
    defaults.read_string(read_text(os.path.join(target, ".claude/gh/defaults.ini")) or "")
    channel = defaults.get("owner", "channel", fallback="").strip()
    if channel == "plannotator" and shutil.which("plannotator") is None:
        warns.append("owner channel is plannotator but it is not installed: install it "
                     "(curl -fsSL https://plannotator.ai/install.sh | bash, then the Claude Code "
                     "plugin) or `gh_quality.py set owner.channel terminal`")
    warns += tool_warnings(target, defaults)
    return fails, warns


# Quality keys whose built-in value needs a tool (gh_quality.BUILT_IN; empty [quality] = these).
NEEDS_DOCKER = {"integration": "yes", "autotests": "yes", "load": "no"}


def tool_warnings(target, defaults):
    """Tools the project's settings will need in build and verify but this machine lacks."""
    warns = []
    on = {k: (defaults.get("quality", k, fallback="") or v).strip()
          for k, v in NEEDS_DOCKER.items()}
    users = [k for k, v in on.items() if v == "yes"]
    if users and shutil.which("docker") is None:
        warns.append(f"docker not found: {', '.join(users)} run in Docker; install Docker "
                     "Desktop / Engine with Compose v2 before build")
    project = read_text(os.path.join(target, ".claude/gh/PROJECT.md")) or ""
    if on["load"] == "yes" and re.search(r"\bk6\b", project) and shutil.which("k6") is None:
        warns.append("load tests use k6 (PROJECT.md) but `k6` is not on PATH: install it "
                     "or run it from its Docker image in the loadtests target")
    pdfs = []
    for d in (".", "docs", "task"):
        folder = os.path.join(target, d)
        if os.path.isdir(folder):
            pdfs += [os.path.normpath(os.path.join(d, f)) for f in sorted(os.listdir(folder))
                     if f.lower().endswith(".pdf")]
    if pdfs and shutil.which("pdftotext") is None:
        warns.append(f"a PDF is in the repository ({pdfs[0]}) but `pdftotext` (poppler) is not on "
                     "PATH: /gh-shape converts the task PDF to .claude/gh/task.md with it "
                     "(brew install poppler / apt install poppler-utils)")
    return warns


def uninstall(target, purge=False, force=False):
    """Remove the workflow; returns (removed, kept) lists of paths."""
    target = os.path.abspath(target)
    record = load_install(target)
    if record is None:
        raise Refused("the workflow is not installed here")
    installed = load_installed(target)
    removed, kept = [], []
    for rel, digest in sorted(installed.items()):
        path = os.path.join(target, rel)
        if not os.path.exists(path):
            continue
        if file_hash(rel, path) != digest and not force:
            kept.append(f"{rel} (changed locally; --force removes it)")
            continue
        os.remove(path)
        removed.append(rel)
    extra = [INSTALL_FILE, INSTALLED_FILE]
    if purge:
        extra += sorted(PROJECT_FILES) + STATE_FILES
    for rel in extra:
        path = os.path.join(target, rel)
        if os.path.exists(path):
            os.remove(path)
            removed.append(rel)
    if purge and os.path.isdir(os.path.join(target, BACKUP_DIR)):
        shutil.rmtree(os.path.join(target, BACKUP_DIR))
    for rel in PROJECT_DIRS if purge else ():
        if os.path.isdir(os.path.join(target, rel)):
            shutil.rmtree(os.path.join(target, rel))
            removed.append(rel)
    take_out(target, SETTINGS_FILE, exclude_file(target))
    remove_empty_dirs(target, removed)
    if not purge:
        kept.append("project files (PROJECT.md, defaults.ini, ...) and the stage: --purge removes them")
    return removed, kept


# ----------------------------------------------------------------------------------- main

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["plan", "apply", "update", "doctor", "uninstall"])
    parser.add_argument("--target", default=".")
    parser.add_argument("--source", default=TEMPLATE)
    parser.add_argument("--for", dest="for_action", choices=["apply", "update"],
                        help="plan: plan an update instead of a first install")
    parser.add_argument("--allow-dirty", action="store_true")
    parser.add_argument("--purge", action="store_true")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--json", action="store_true")
    a = parser.parse_args(argv)
    try:
        if a.command in ("plan", "apply", "update"):
            action = a.command if a.command != "plan" else (
                a.for_action or ("update" if load_install(a.target) else "apply"))
            plan = make_plan(a.target, a.source, action, a.allow_dirty)
            if a.command == "plan":
                if a.json:
                    print(json.dumps({k: v for k, v in plan.items() if k != "shipped_engine"},
                                     indent=2))
                else:
                    print(card(plan))
                return 1 if plan["problems"] else 0
            out = run_apply(plan)
            print(card(plan))
            if out:
                print(out)
            if plan["untrack_command"]:
                print("Workflow files are still tracked by git. To untrack them (one commit of "
                      f"its own; the files stay on disk):\n  {plan['untrack_command']}")
            print(f"gh-install: {action} done. Restart Claude Code in "
                  f"{plan['target']}, then run /gh-shape.")
            return 0
        if a.command == "doctor":
            fails, warns = doctor(a.target)
            for f in fails:
                print(f"FAIL {f}")
            for w in warns:
                print(f"WARN {w}")
            print(f"gh-doctor: {'FAIL' if fails else 'OK'}")
            return 1 if fails else 0
        removed, kept = uninstall(a.target, a.purge, a.force)
        print(f"removed {len(removed)} file(s)")
        for k in kept:
            print(f"kept: {k}")
        return 0
    except Refused as e:
        print(f"gh-install: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
