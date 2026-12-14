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
            commands.mk, suppressions.txt, the stage file, the protected / read-only lists,
            the glossary and the ADR index. Never replaced, never removed without --purge.
- merge   — combined with what the target has: the Claude Code settings in
            .claude/settings.local.json (hooks, the vendored marketplaces and plugins) and
            .git/info/exclude (one marked block).

Everything stays on this machine: nothing of the workflow is committed. The engine and project
files and WORK_FILES (the stage files, the change documents, the reports) are listed in
.git/info/exclude; only code, tests and the lasting documents (living specs, ADRs,
architecture, glossary) go to git. The project's .gitignore is never touched.

An install of the old `shared` mode (before 2.0: committed, hooks in .claude/settings.json, a
block in .gitignore) is moved to this one by `update`: the .gitignore block goes, the exclude
block is written, the hooks move to settings.local.json. Workflow files already tracked by git
are listed with the `git rm -r --cached` command that untracks them; the installer never runs it.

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
    ".claude/shared-files.txt",
}
SETTINGS_SOURCE = ".claude/settings.json"
OUR_ATTRIBUTION = {"commit": "", "pr": "", "sessionUrl": False}
SETTINGS_FILE = ".claude/settings.local.json"
WRITES = (".claude", "openspec")  # every path apply/update may change (+ .gitignore, migration)
NOT_SHIPPED = (INSTALL_FILE, INSTALLED_FILE, BACKUP_DIR + "/", ".gitignore")
STATE_FILES = [".claude/phase", ".claude/change", ".claude/fix-round", ".claude/test-fix",
               ".claude/amend", ".claude/phase-log", ".claude/timing.json",
               ".claude/wave", ".claude/wave-agents.json", ".claude/wave-agents.lock",
               ".claude/done-gate.json", ".claude/done-gate.lock"]
OPENSPEC_CONFIG = "openspec/config.yaml"
# Everything of the workflow besides its engine and project files: listed in
# .git/info/exclude, never committed. A test checks each one against the default *Release
# exclusions* of PROJECT.md. openspec/config.yaml is left out when the team already tracks it.
WORK_FILES = STATE_FILES + [SETTINGS_FILE, "openspec/changes/", "openspec/schemas/tdd-clean/",
                            OPENSPEC_CONFIG, "docs/build/", "docs/verify/", "docs/release/",
                            "docs/explain/", ".scratch/"]
# The old shared mode (before 2.0): hooks in the team's settings, a block in .gitignore, and the
# workflow CI copied to .github/workflows/.
SHARED_SETTINGS = ".claude/settings.json"
SHARED_IGNORE_FILE = ".gitignore"
SHARED_CI = ".github/workflows/gh.yml"
MODEL_KEYS = ("model", "effortLevel", "autoCompactWindow")  # gh_models.py writes these
BLOCK_START = "# >>> golden-harness (managed by gh_install.py; do not edit inside)"
BLOCK_END = "# <<< golden-harness"
REQUIRED_HOOKS = (".claude/hooks/guard_paths.py", ".claude/hooks/session_start.py")
OUR_HOOKS = REQUIRED_HOOKS + (".claude/gh/scripts/gh_timing.py",  # timing, done gate: optional for doctor
                              ".claude/hooks/done_gate.py")
OUR_MARKETPLACES = ("trailofbits-vendored", "mattpocock-vendored")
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


LEGACY_DIR = ".claude/wf"  # the engine's folder before 1.0
LEGACY_RENAMES = [("/wf.mk", "/gh.mk"), ("/ci/wf.yml", "/ci/gh.yml")]


def legacy_layout(target):
    """True when the engine still lives in .claude/wf/ (an install from before 1.0)."""
    return (os.path.isfile(os.path.join(target, LEGACY_DIR, "install.ini"))
            and not os.path.exists(os.path.join(target, ".claude", "gh")))


def legacy_rel(rel):
    """A path of the old layout in the new one."""
    if rel.startswith(LEGACY_DIR + "/"):
        rel = ".claude/gh/" + rel[len(LEGACY_DIR) + 1:]
        for old, new in LEGACY_RENAMES:
            if rel == ".claude/gh" + old:
                rel = ".claude/gh" + new
    return rel


def legacy_text(text):
    """Old engine paths in a project file rewritten to the new ones."""
    text = text.replace(".claude/wf/", ".claude/gh/").replace("wf.mk", "gh.mk")
    text = text.replace("ci/wf.yml", "ci/gh.yml")
    text = re.sub(r"\bWF_", "GH_", text)
    text = re.sub(r"\bwf_(quality|install|models)\b", r"gh_\1", text)
    return re.sub(r"\bwf-(todo|selftest|change|models|quality|install|gates|doctor)\b",
                  r"gh-\1", text)


def migrate_legacy(target):
    """Move an old install from .claude/wf/ to .claude/gh/ in place; the file contents of the
    engine stay as installed (the update that follows replaces them), the project files get
    their engine paths rewritten. Returns notes for the card."""
    target = os.path.abspath(target)
    if not legacy_layout(target):
        return []
    old_root = os.path.join(target, LEGACY_DIR)
    os.rename(old_root, os.path.join(target, ".claude", "gh"))
    for old, new in LEGACY_RENAMES:
        src = os.path.join(target, ".claude", "gh" + old)
        if os.path.exists(src):
            os.rename(src, os.path.join(target, ".claude", "gh" + new))
    lines = []
    for line in (read_text(os.path.join(target, INSTALLED_FILE)) or "").splitlines():
        if line.strip() and not line.startswith("#"):
            digest, rel = line.split(None, 1)
            line = f"{digest}  {legacy_rel(rel.strip())}"
        lines.append(line)
    write_text(os.path.join(target, INSTALLED_FILE), "\n".join(lines) + "\n")
    for rel in sorted(PROJECT_FILES):
        path = os.path.join(target, rel)
        text = read_text(path)
        if text is not None and legacy_text(text) != text:
            write_text(path, legacy_text(text))
    for path in (exclude_file(target), os.path.join(target, SHARED_IGNORE_FILE)):
        text = read_text(path)
        if text and BLOCK_START in text:
            head, _, rest = text.partition(BLOCK_START)
            block, end, tail = rest.partition(BLOCK_END)
            block = block.replace("/.claude/wf/", "/.claude/gh/").replace(".claude/wf/", ".claude/gh/")
            write_text(path, head + BLOCK_START + block + end + tail)
    notes = ["moved the engine from .claude/wf/ to .claude/gh/ (paths in the project files "
             "rewritten)"]
    out = git(target, "grep", "-l", "-F", ".claude/wf/", "--", ".", ":!.claude/", check=False)
    for rel in out.split():
        notes.append(f"{rel} still names .claude/wf/: change it to .claude/gh/ "
                     "(the workflow's old CI file .github/workflows/gh.yml: delete it)")
    return notes


def exclude_file(target):
    path = git(target, "rev-parse", "--git-path", "info/exclude").strip()
    return path if os.path.isabs(path) else os.path.join(target, path)


def tracked(target, prefix):
    return [p for p in git(target, "ls-files", "-z", "--", prefix).split("\0") if p]


# ------------------------------------------------------------------------------- merges

def merge_settings(current, ours):
    """`current` with our hooks, marketplaces and plugins added; (new dict, what was added)."""
    new = json.loads(json.dumps(current))
    added = []
    have = {h.get("command") for groups in new.get("hooks", {}).values()
            for g in groups for h in g.get("hooks", [])}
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
    if "attribution" in ours and "attribution" not in new:
        new["attribution"] = ours["attribution"]
        added.append("attribution off (no Claude lines in commits and PRs)")
    return new, added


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
    return new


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
            if p not in ours and not p.startswith((".claude/gh/", ".claude/wf/"))]


def ignore_lines(ours, team_claude, config_ours, extra=()):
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
            elif rel.startswith(".claude/skills/"):
                line = "/" + "/".join(parts[:3]) + "/"
            else:
                line = "/" + rel
            if line not in lines:
                lines.append(line)
        lines.append("/.claude/**/__pycache__/")
    else:
        lines.append("/.claude/")
    for rel in WORK_FILES:
        if rel.startswith(".claude/") or (rel == OPENSPEC_CONFIG and not config_ours):
            continue
        lines.append("/" + rel)
    for rel in sorted(ours):  # other files of the template, outside .claude/ and our schema
        if not rel.startswith((".claude/", "openspec/schemas/tdd-clean/")):
            lines.append("/" + rel)
    return lines + ["/" + rel for rel in extra]


def tracked_work(target, ours, config_ours):
    """Workflow files git tracks (left by the old shared mode): what `git rm -r --cached`
    takes out of the index."""
    paths = list(ours)
    paths += [w for w in WORK_FILES if w != OPENSPEC_CONFIG or config_ours]
    paths += [".claude/gh/", SHARED_CI]
    out = set()
    for p in paths:
        out.update(tracked(target, p.rstrip("/")))
    return sorted(out)


def untrack_command(target, files):
    """The commands that take `files` out of git, with the settings and .gitignore the
    migration changed, as one commit's worth of staging."""
    if not files:
        return ""
    cmd = "git rm -r -q --cached -- " + " ".join(files)
    also = [p for p in (SHARED_SETTINGS, SHARED_IGNORE_FILE) if tracked(target, p)]
    if also:
        cmd += " && git add -A -- " + " ".join(also)
    return cmd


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


# ----------------------------------------------------------------------------------- plan

def make_plan(target, source, action="apply", allow_dirty=False, legacy=False):
    target, source = os.path.abspath(target), os.path.abspath(source)
    problems, notes = [], []
    if not os.path.isdir(os.path.join(source, ".claude", "gh")):
        raise Refused(f"{source} is not a golden-harness template (no .claude/gh/)")
    if git(target, "rev-parse", "--is-inside-work-tree", check=False).strip() != "true":
        raise Refused(f"{target} is not a git repository (run `git init` first)")
    top = os.path.realpath(git(target, "rev-parse", "--show-toplevel").strip())
    if top != os.path.realpath(target):
        raise Refused(f"run it on the repository root ({top}), not a sub-folder")
    record = {} if legacy else load_install(target)
    if action == "apply" and record is not None:
        problems.append("the workflow is already installed: use update")
    if action == "update" and record is None:
        problems.append("the workflow is not installed: use apply")
    found = detect(target)
    old_mode = (record or {}).get("mode")
    migrate = old_mode == "shared"
    writes = WRITES + ((SHARED_IGNORE_FILE,) if migrate else ())
    # only what the installer writes must be clean: other uncommitted work is never touched
    dirty = git(target, "status", "--porcelain", "--", *writes).splitlines()
    if dirty and not allow_dirty:
        problems.append(f"{len(dirty)} uncommitted change(s) in the paths the workflow writes "
                        f"({', '.join(writes)}): commit or stash them first (or --allow-dirty)")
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
    added = merge_settings(current, ours)[1]
    ours = shipped_engine + shipped_project
    team_claude = team_claude_files(target, ours)
    # OpenSpec's config is ours unless the team tracks it; the old shared mode committed it too
    config_ours = migrate or not tracked(target, OPENSPEC_CONFIG)
    tracked_files = tracked_work(target, ours, config_ours)
    extra = [SHARED_CI] if SHARED_CI in tracked_files else []
    lines = ignore_lines(ours, bool(team_claude), config_ours, extra)
    if migrate:
        notes.append("installed in the old shared mode: it moves to local (the .gitignore "
                     "block is taken out, hooks move to .claude/settings.local.json, everything "
                     "of the workflow goes to .git/info/exclude)")
    if tracked_files:
        notes.append(f"{len(tracked_files)} workflow file(s) are tracked by git; untrack them "
                     f"in one commit of their own: {untrack_command(target, tracked_files)}")
    if team_claude:
        notes.append(".claude/ already has committed files of the team: they stay as they are")
    return {
        "action": action, "target": target, "source": source, "mode": "local",
        "old_mode": old_mode, "version": version_of(source),
        "installed_version": (record or {}).get("version"), "branch": branch,
        "has_commits": has_commits, "branches": team_branches(target),
        "engine": engine, "project": project,
        "settings": {"file": settings_rel, "add": added},
        "ignore": {"file": os.path.relpath(exclude_file(target), target), "lines": lines},
        "tracked_workflow_files": tracked_files,
        "untrack_command": untrack_command(target, tracked_files),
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


def take_out(target, settings_rel, ignore_path, models=False):
    """Remove our settings (and, with `models`, the model keys) and our ignore block."""
    text = read_text(os.path.join(target, settings_rel))
    if text:
        data = json.loads(text)
        new = unmerge_settings(data)
        if models:
            for key in MODEL_KEYS:
                new.pop(key, None)
        if new != data:
            write_settings(target, settings_rel, new)
    text = read_text(ignore_path)
    if text is not None and BLOCK_START in text:
        new = with_block(text, [])
        if new or ignore_path.endswith("exclude"):
            write_text(ignore_path, new)
        else:
            os.remove(ignore_path)


def take_out_shared(target):
    """The old shared mode's hooks in .claude/settings.json and block in .gitignore."""
    take_out(target, SHARED_SETTINGS, os.path.join(target, SHARED_IGNORE_FILE), models=True)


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
    if plan["old_mode"] == "shared":
        take_out_shared(target)
    ours = json.loads(read_text(os.path.join(source, SETTINGS_SOURCE)) or "{}")
    rel = SETTINGS_FILE
    current = json.loads(read_text(os.path.join(target, rel)) or "{}")
    write_settings(target, rel, merge_settings(current, ours)[0])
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
        f.write("# Written by gh_install.py. mode is always local (shared was removed in 2.0).\n")
        cfg.write(f)
    models = os.path.join(target, ".claude", "gh", "scripts", "gh_models.py")
    out = ""
    if os.path.exists(models):
        r = subprocess.run([sys.executable, "-I", models, "apply", "--root", target],
                           capture_output=True, text=True)
        out = (r.stdout + r.stderr).strip()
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
        fails.append("installed in the old shared mode: run /gh-setup update to move it to "
                     "local (everything of the workflow untracked, hooks in settings.local.json)")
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
    if BLOCK_START in (read_text(os.path.join(target, SHARED_IGNORE_FILE)) or ""):
        warns.append(".gitignore still has the golden-harness block of the old shared mode "
                     "(run /gh-setup update)")
    leaked = tracked_work(target, list(installed) + sorted(PROJECT_FILES), False)
    if leaked:
        warns.append(f"{len(leaked)} workflow file(s) are tracked by git (e.g. {leaked[0]}): "
                     f"untrack them in a commit of their own: {untrack_command(target, leaked)}")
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
    take_out(target, SETTINGS_FILE, exclude_file(target))
    if record.get("mode") == "shared":
        take_out_shared(target)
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
        if legacy_layout(os.path.abspath(a.target)):
            if a.command in ("plan", "doctor"):
                print("legacy layout: the engine is in .claude/wf/ (an install from before 1.0). "
                      "`update` first moves it to .claude/gh/ (paths in PROJECT.md, "
                      "commands.mk and the other project files are rewritten), then updates "
                      "as usual; old /wf-* skills are removed by the update.")
                return 0 if a.command == "plan" else 1
            if a.command == "update":
                plan = make_plan(a.target, a.source, "update", a.allow_dirty, legacy=True)
                if plan["problems"]:
                    raise Refused("; ".join(plan["problems"]))
            for note in migrate_legacy(a.target):
                print(f"note: {note}")
            a.allow_dirty = True  # checked before the move; the move itself shows as changes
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
