#!/usr/bin/env python3
"""Static checks of the workflow's own files: no model calls, no external tools.

    harness_lint.py [--root DIR] [--extra-skills DIR]

--root is the folder that holds `.claude/` (default: `template/` of this repository).
--extra-skills is a folder of more skills to check, one per subfolder (the global /gh-setup
skill lives in `skills/` of a golden-harness checkout; it is used by default when present).

What it checks:
- every agent in `.claude/agents/` has frontmatter with `name` (the file name), `description`,
  `tools` and `model`, its description at most 200 characters;
- every skill has frontmatter with `name` (the folder name) and `description`; a `gh-*`
  SKILL.md has at most 500 lines and a description of at most 250 characters;
- every path the agents, skills and workflow documents name under `.claude/`, `openspec/`
  or `vendor/` exists, except placeholders (`<change>`, `*`) and the files the workflow
  writes while it runs (RUNTIME);
- every script or hook that `.claude/settings.json` and `gh.mk` run exists;
- every agent named in WORKFLOW.md, the skills, `[models]` of defaults.ini, gh_models.py and
  the path guard has a file, and every agent file is named in WORKFLOW.md or a skill;
- every rule pack has a title and the sections *Rules*, *Required tests*, *Tooling* and
  *Review checklist* in this order, and its `RT:` IDs start with the pack's own path;
- no agent or skill names a skill (`<plugin>:<skill>`) of a plugin that is off in
  `enabledPlugins` (read it by path); every plugin skill an agent names is
  preloaded in its `skills:` or reachable through `Skill` in its `tools` (a subagent cannot
  invoke a skill otherwise);
- every `/gh-*` command the documents name is a skill;
- the memory every session and subagent loads (`.claude/rules/*.md` and the files they import
  with `@`, recursively) stays within CHAIN_BUDGET bytes, and PROJECT.md lists its rule packs
  as code spans, never as `@rules/...` import lines.

It checks the template, for the maintainers of this repository only: it is not installed
into projects. CI runs it from test_harness_lint.py (`python3 -m unittest discover -s tools`).
Prints one line per problem and exits 1 if there is any.
Standard library only.
"""
import argparse
import ast
import configparser
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.abspath(os.path.join(HERE, "..", "template"))

AGENT_KEYS = ("name", "description", "tools", "model")
SPAWN_TOOLS = {"Agent", "Task"}  # the tool that spawns subagents (`Task` is its old name)
SKILL_KEYS = ("name", "description")
SKILL_MAX_LINES = 500
# Descriptions sit in the context of every session (skills) or of every agent spawn: keep them short.
SKILL_MAX_DESCRIPTION = 250
AGENT_MAX_DESCRIPTION = 200
PACK_SECTIONS = ["Rules", "Required tests", "Tooling", "Review checklist"]
CHAIN_BUDGET = 32000  # bytes, about 8k tokens at 4 bytes a token
IMPORT_LINE = re.compile(r"^[ \t]*@(\S+\.md)[ \t]*$", re.M)

# Files the workflow writes while it runs, outside the template: named in the documents, never
# shipped. A path matches an entry or lies under it.
RUNTIME = (
    ".claude/change", ".claude/phase-log", ".claude/fix-round", ".claude/test-fix",
    ".claude/amend", ".claude/timing.json", ".claude/wave", ".claude/wave-agents.json",
    ".claude/wave-agents.lock", ".claude/wave.lock", ".claude/seal.lock", ".claude/worktrees",
    ".claude/done-gate.json", ".claude/done-gate.lock",
    ".claude/waiting.json", ".claude/waiting.lock",
    ".claude/guard-unlock.json", ".claude/guard-log",
    ".claude/settings.local.json", ".claude/projects",
    ".claude/gh/traces-allow.txt", ".claude/gh/install.ini", ".claude/gh/installed.txt",
    ".claude/gh/backup", ".claude/skills/gh-setup",
    ".claude/gh/task.md",  # the text copy of a PDF task (PROJECT.md -> Task)
    ".claude/gh/canaries",  # the gate canaries, written with the skeleton or the adoption
)
# openspec/ holds the project's own documents (specs, changes, ADRs, architecture), written
# while the workflow runs; only the schema ships with the template.
OPENSPEC_SHIPPED = "openspec/schemas/"
PLACEHOLDER = re.compile(r"[<>{}*]|\.\.\.|…|NNNN|X\.Y\.Z")
PATH = re.compile(r"(?<![\w./@-])(@?rules/[\w./-]+\.md|(?:\.claude|openspec|vendor)/[^\s`'\"|)\]]*)")
# A backticked agent name: the role words of the workflow's agents.
AGENT_REF = re.compile(
    r"`((?:[a-z]+-)*(?:writer|checker|reviewer|auditor|builder|scaffolder)|check-[a-z]+|"
    r"implementer|planner|merger)`")


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def frontmatter(text):
    """The `key: value` lines between the leading `---` lines, or None without frontmatter."""
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return None
    out = {}
    for line in lines[1:]:
        if line.strip() == "---":
            return out
        m = re.match(r"([A-Za-z][\w-]*):\s*(.*)$", line)
        if m:
            out[m.group(1)] = m.group(2).strip().strip("\"'")
    return None


def agent_files(root):
    folder = os.path.join(root, ".claude/agents")
    if not os.path.isdir(folder):
        return {}
    return {n[:-3]: os.path.join(folder, n) for n in sorted(os.listdir(folder))
            if n.endswith(".md")}


def skill_files(root, extra=None):
    out = {}
    for base in (os.path.join(root, ".claude/skills"), extra):
        if not base or not os.path.isdir(base):
            continue
        for name in sorted(os.listdir(base)):
            path = os.path.join(base, name, "SKILL.md")
            if not os.path.isfile(path):
                continue
            out[name] = path
    return out


def rel(root, path):
    return os.path.relpath(path, root).replace(os.sep, "/")


def check_agents(root, agents):
    problems = []
    for name, path in agents.items():
        meta = frontmatter(read(path))
        where = rel(root, path)
        if meta is None:
            problems.append(f"{where}: no frontmatter")
            continue
        for key in AGENT_KEYS:
            if not meta.get(key):
                problems.append(f"{where}: frontmatter has no `{key}`")
        if meta.get("name") and meta["name"] != name:
            problems.append(f"{where}: name `{meta['name']}` is not the file name `{name}`")
        if len(meta.get("description") or "") > AGENT_MAX_DESCRIPTION:
            problems.append(f"{where}: description has {len(meta['description'])} characters, "
                            f"more than {AGENT_MAX_DESCRIPTION}")
        tools = [t.strip() for t in (meta.get("tools") or "").split(",")]
        if SPAWN_TOOLS & set(tools):
            problems.append(f"{where}: `tools` allows spawning agents ({', '.join(sorted(SPAWN_TOOLS & set(tools)))})")
        if "Agent" not in [t.strip() for t in (meta.get("disallowedTools") or "").split(",")]:
            problems.append(f"{where}: `disallowedTools` does not name `Agent` (a subagent never spawns agents)")
    return problems


def check_skills(root, skills):
    problems = []
    for name, path in skills.items():
        text = read(path)
        where = rel(root, path)
        meta = frontmatter(text)
        if meta is None:
            problems.append(f"{where}: no frontmatter")
        else:
            for key in SKILL_KEYS:
                if not meta.get(key):
                    problems.append(f"{where}: frontmatter has no `{key}`")
            if meta.get("name") and meta["name"] != name:
                problems.append(f"{where}: name `{meta['name']}` is not the folder name `{name}`")
            if name.startswith("gh-") and len(meta.get("description") or "") > SKILL_MAX_DESCRIPTION:
                problems.append(f"{where}: description has {len(meta['description'])} characters, "
                                f"more than {SKILL_MAX_DESCRIPTION}")
        lines = text.count("\n") + (0 if text.endswith("\n") else 1)
        if name.startswith("gh-") and lines > SKILL_MAX_LINES:
            problems.append(f"{where}: {lines} lines, more than {SKILL_MAX_LINES}")
    return problems


def is_runtime(path):
    p = path.rstrip("/")
    if p.startswith("openspec/") and not (p + "/").startswith(OPENSPEC_SHIPPED):
        return True
    return any(p == r or p.startswith(r + "/") for r in RUNTIME)


def resolve(path):
    """The path relative to the root, or None when it is not meant to exist in the template."""
    path = path.rstrip(".,:;")
    if PLACEHOLDER.search(path):
        return None
    if path.startswith("@"):
        path = path[1:]
    if path.startswith("rules/"):
        path = ".claude/gh/" + path
    elif path.startswith("vendor/"):
        path = ".claude/gh/" + path
    if path in (".claude", "openspec") or is_runtime(path):
        return None
    return path


def check_paths(root, docs):
    problems = []
    for doc in docs:
        seen = set()
        for number, line in enumerate(read(doc).splitlines(), 1):
            for m in PATH.finditer(line):
                target = resolve(m.group(1))
                if not target or target in seen:
                    continue
                if not os.path.exists(os.path.join(root, target)):
                    seen.add(target)
                    problems.append(f"{rel(root, doc)}:{number}: `{target}` does not exist")
    return problems


def check_commands(root, docs, skills):
    """Every `/gh-<name>` command the documents name is a skill (/gh-setup is global)."""
    problems = []
    for doc in docs:
        for number, line in enumerate(read(doc).splitlines(), 1):
            for name in re.findall(r"(?<![\w./-])/(gh-[a-z]+(?:-[a-z]+)*)", line):
                if name not in skills and name != "gh-setup":
                    problems.append(f"{rel(root, doc)}:{number}: command `/{name}` is not a skill")
    return problems


def check_settings(root):
    """Every command a hook of settings.json runs names a script that exists, and every
    vendored marketplace and enabled plugin is there."""
    path = os.path.join(root, ".claude/settings.json")
    if not os.path.exists(path):
        return []
    try:
        data = json.loads(read(path))
    except ValueError as e:
        return [f".claude/settings.json: not valid JSON ({e})"]
    problems = []
    for event, groups in (data.get("hooks") or {}).items():
        for group in groups:
            for hook in group.get("hooks", []):
                for target in re.findall(r"\$CLAUDE_PROJECT_DIR/([^\s\"']+)", hook.get("command", "")):
                    if not os.path.exists(os.path.join(root, target)):
                        problems.append(f".claude/settings.json: {event} hook runs `{target}`, which does not exist")
    plugins = {}
    for market, spec in (data.get("extraKnownMarketplaces") or {}).items():
        source = spec.get("source", {})
        if source.get("source") != "directory":
            continue
        folder = os.path.normpath(os.path.join(root, source.get("path", "")))
        manifest = os.path.join(folder, ".claude-plugin", "marketplace.json")
        if not os.path.exists(manifest):
            problems.append(f".claude/settings.json: marketplace `{market}` has no {rel(root, manifest)}")
            continue
        entries = json.loads(read(manifest)).get("plugins", [])
        plugins[market] = {p["name"]: os.path.join(folder, p.get("source", "")) for p in entries}
    for key in data.get("enabledPlugins") or {}:
        name, _, market = key.partition("@")
        if market not in plugins:
            continue
        if name not in plugins[market]:
            problems.append(f".claude/settings.json: plugin `{key}` is not in its marketplace")
        elif not os.path.isdir(plugins[market][name]):
            problems.append(f".claude/settings.json: plugin `{key}` has no folder {rel(root, plugins[market][name])}")
    return problems


def check_makefile(root):
    """Every script and folder gh.mk runs exists."""
    path = os.path.join(root, ".claude/gh/gh.mk")
    if not os.path.exists(path):
        return [".claude/gh/gh.mk does not exist"]
    problems = []
    for number, line in enumerate(read(path).splitlines(), 1):
        if line.lstrip().startswith("#"):
            continue
        for target in re.findall(r"(?<![\w./-])(\.claude/[\w./-]+)", line):
            target = target.rstrip(".")
            if is_runtime(target):
                continue
            if not os.path.exists(os.path.join(root, target)):
                problems.append(f".claude/gh/gh.mk:{number}: `{target}` does not exist")
    return problems


def literal(path, name):
    """The value of a top-level `name = <literal>` in a Python file, or None."""
    if not os.path.exists(path):
        return None
    for node in ast.parse(read(path)).body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets):
            try:
                return ast.literal_eval(node.value)
            except ValueError:
                return None
    return None


def check_agent_names(root, agents, skills):
    """Agents named anywhere have a file; every agent file is named in WORKFLOW.md or a skill."""
    problems = []
    workflow = os.path.join(root, ".claude/gh/WORKFLOW.md")
    parts = os.path.join(root, ".claude/gh/workflow")
    docs = ([workflow] if os.path.exists(workflow) else []) + list(skills.values())
    if os.path.isdir(parts):
        docs += [os.path.join(parts, n) for n in sorted(os.listdir(parts)) if n.endswith(".md")]
    named = set()
    for doc in docs:
        for number, line in enumerate(read(doc).splitlines(), 1):
            for name in AGENT_REF.findall(line):
                named.add(name)
                if name not in agents:
                    problems.append(f"{rel(root, doc)}:{number}: agent `{name}` has no file in .claude/agents/")
    for name in agents:
        if name not in named:
            problems.append(f".claude/agents/{name}.md: named neither in WORKFLOW.md nor in a skill")

    others = {}
    steps = literal(os.path.join(root, ".claude/gh/scripts/gh_models.py"), "STEPS")
    not_agents = literal(os.path.join(root, ".claude/gh/scripts/gh_models.py"), "NOT_AGENTS") or ()
    if steps is not None:
        others["gh_models.py STEPS"] = [s for s in steps if s not in not_agents]
    groups = literal(os.path.join(root, ".claude/hooks/guard_paths.py"), "AGENT_GROUPS")
    if groups is not None:
        others["guard_paths.py AGENT_GROUPS"] = list(groups)
    drafts = literal(os.path.join(root, ".claude/hooks/guard_paths.py"), "DRAFT_WRITERS")
    if drafts is not None:
        others["guard_paths.py DRAFT_WRITERS"] = list(drafts.values())
    defaults = os.path.join(root, ".claude/gh/defaults.ini")
    if os.path.exists(defaults):
        ini = configparser.ConfigParser(inline_comment_prefixes=(";",))
        ini.read(defaults, encoding="utf-8")
        if ini.has_section("models"):
            others["defaults.ini [models]"] = [k for k in ini["models"]
                                               if k not in ("preset", "domain_boost", "escalation")
                                               and k not in not_agents]
    for where, names in others.items():
        for name in names:
            if name not in agents:
                problems.append(f"{where}: agent `{name}` has no file in .claude/agents/")
    if steps is not None:
        for name in agents:
            if name not in steps:
                problems.append(f".claude/agents/{name}.md: not a step of gh_models.py STEPS")
    return problems


def check_rule_packs(root):
    base = os.path.join(root, ".claude/gh/rules")
    problems = []
    if not os.path.isdir(base):
        return problems
    for dirpath, _, names in sorted(os.walk(base)):
        for n in sorted(names):
            if not n.endswith(".md") or (dirpath == base and n == "README.md"):
                continue
            path = os.path.join(dirpath, n)
            where = rel(root, path)
            pack = rel(base, path)[:-3]
            lines = read(path).splitlines()
            if not lines or not lines[0].startswith("# "):
                problems.append(f"{where}: no title on the first line")
            sections = [line[3:].strip() for line in lines if line.startswith("## ")]
            order = [s for s in sections if s in PACK_SECTIONS]
            if order != PACK_SECTIONS:
                problems.append(f"{where}: sections {order}, expected {PACK_SECTIONS} in this order")
            if sections[:1] != ["Rules"]:
                problems.append(f"{where}: the first section is not `## Rules`")
            for number, line in enumerate(lines, 1):
                for rt in re.findall(r"`RT:([^`]+)`", line):
                    if not rt.startswith(pack + "/") or not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*",
                                                                         rt[len(pack) + 1:]):
                        problems.append(f"{where}:{number}: `RT:{rt}` is not `RT:{pack}/<kebab-slug>`")
    return problems


def listed(value):
    """The entries of a frontmatter list: `a, b` or `[a, b]`."""
    return [v.strip().strip("\"'") for v in (value or "").strip("[]").split(",") if v.strip()]


def check_agent_skills(root, agents, skills=None):
    """An agent that names a plugin skill (`mattpocock:tdd`) preloads it or has `Skill`; no
    agent or skill names a skill of a plugin that is off (it cannot be invoked: read it by path)."""
    path = os.path.join(root, ".claude/settings.json")
    try:
        enabled = json.loads(read(path)).get("enabledPlugins") or {}
    except (OSError, ValueError):
        return []
    plugins = sorted({key.partition("@")[0] for key in enabled})
    if not plugins:
        return []
    off = {key.partition("@")[0] for key, on in enabled.items() if on is False}
    ref = re.compile(r"`((?:%s):[\w-]+)`" % "|".join(map(re.escape, plugins)))
    problems = []
    for path in list(agents.values()) + list((skills or {}).values()):
        for skill in sorted(s for s in set(ref.findall(read(path))) if s.partition(":")[0] in off):
            problems.append(f"{rel(root, path)}: names skill `{skill}` of a plugin that is off "
                            f"(read its SKILL.md by path)")
    for name, path in agents.items():
        text = read(path)
        meta = frontmatter(text) or {}
        if "Skill" in listed(meta.get("tools")) and "Skill" not in listed(meta.get("disallowedTools")):
            continue
        preloaded = set(listed(meta.get("skills")))
        for skill in sorted(s for s in set(ref.findall(text)) - preloaded
                            if s.partition(":")[0] not in off):
            problems.append(f"{rel(root, path)}: names skill `{skill}` but neither preloads it "
                            f"(`skills:`) nor has the `Skill` tool")
    return problems


def documents(root, agents, skills):
    """The workflow's own documents whose paths are checked (vendored files are not ours)."""
    docs = list(agents.values()) + list(skills.values())
    for folder in (".claude/gh", ".claude/gh/workflow", ".claude/gh/profiles", ".claude/gh/security-kits", ".claude/rules",
                   ".claude/output-styles"):
        full = os.path.join(root, folder)
        if os.path.isdir(full):
            docs += [os.path.join(full, n) for n in sorted(os.listdir(full)) if n.endswith(".md")]
    for path in skills.values():  # a skill's reference files, read on demand
        folder = os.path.dirname(path)
        docs += [os.path.join(folder, n) for n in sorted(os.listdir(folder))
                 if n.endswith(".md") and n != "SKILL.md"]
    for folder in (".claude/gh/rules", ".claude/gh/profiles"):  # a profile's section files
        for dirpath, _, names in sorted(os.walk(os.path.join(root, folder))):
            if dirpath == os.path.join(root, ".claude/gh/profiles"):
                continue  # the profile indexes are listed above
            docs += [os.path.join(dirpath, n) for n in sorted(names) if n.endswith(".md")]
    return docs


def loaded_chain(root):
    """The files Claude Code loads into every context: `.claude/rules/*.md` without `paths:`
    frontmatter, and every file they import with an `@` line (outside code spans), recursively."""
    base = os.path.join(root, ".claude/rules")
    todo = [os.path.join(base, n) for n in sorted(os.listdir(base))
            if n.endswith(".md")] if os.path.isdir(base) else []
    todo = [p for p in todo if "paths" not in (frontmatter(read(p)) or {})]
    seen = []
    while todo:
        path = os.path.normpath(todo.pop(0))
        if path in seen or not os.path.isfile(path):
            continue
        seen.append(path)
        text = re.sub(r"```.*?```", "", read(path), flags=re.S)
        todo += [os.path.join(os.path.dirname(path), m) for m in IMPORT_LINE.findall(text)]
    return seen


def check_loaded_chain(root, budget=CHAIN_BUDGET):
    chain = loaded_chain(root)
    size = sum(os.path.getsize(p) for p in chain)
    problems = []
    if size > budget:
        problems.append(f"always-loaded memory is {size} bytes (~{size // 4} tokens), over "
                        f"{budget}: " + ", ".join(rel(root, p) for p in chain)
                        + " (move rarely needed parts to on-demand files)")
    project = os.path.join(root, ".claude/gh/PROJECT.md")
    if os.path.exists(project):
        for number, line in enumerate(read(project).splitlines(), 1):
            if re.match(r"^\s*@rules/", line):
                problems.append(f".claude/gh/PROJECT.md:{number}: rule pack imported into every "
                                "context; list it as a code span (`@rules/<pack>.md`)")
    return problems


def lint(root, extra_skills=None):
    agents = agent_files(root)
    skills = skill_files(root, extra_skills)
    docs = documents(root, agents, skills)
    return (check_agents(root, agents) + check_skills(root, skills)
            + check_paths(root, docs) + check_commands(root, docs, skills)
            + check_settings(root) + check_makefile(root)
            + check_agent_names(root, agents, skills) + check_rule_packs(root)
            + check_agent_skills(root, agents, skills) + check_loaded_chain(root))


def default_extra(root):
    path = os.path.join(root, "..", "skills")
    return os.path.normpath(path) if os.path.isdir(path) else None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--root", default=TEMPLATE)
    parser.add_argument("--extra-skills")
    args = parser.parse_args(argv)
    root = os.path.abspath(args.root)
    problems = lint(root, args.extra_skills or default_extra(root))
    for p in problems:
        print(p)
    print(f"harness_lint: {len(problems)} problem(s)" if problems else "harness_lint: ok")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
