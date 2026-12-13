#!/usr/bin/env python3
"""Models per workflow step: `[models]` in `.claude/gh/defaults.ini`, applied to Claude Code.

Each step (the main session and every agent of `.claude/agents/`) runs on `<model>/<effort>`:
model `haiku | sonnet | opus | fable`, effort `low | medium | high | xhigh | max`. The owner
picks a preset in /gh-setup (`.claude/gh/bootstrap.md`) and may change any step
later. Presets:

  balanced  thinking steps on Opus, writing steps on Sonnet, test runs on Haiku (default)
  max       every model one tier up: Haiku -> Sonnet, Sonnet -> Opus, Opus -> Fable
  economy   Sonnet everywhere, every check-* agent on Haiku

Two extra keys:
- `domain_boost` — while a `.claude/gh/rules/domain/fintech/` or `.claude/gh/rules/domain/crypto/` pack is enabled
  (.claude/gh/PROJECT.md -> Rule packs), `reviewer` and `security-auditor` run at least on it
  (balanced, max: fable/high; economy: opus/high). It only raises a step, never lowers it.
- `escalation` — the model alias /gh-build passes to `implementer` after two red gate-task
  runs in a row on the same task (balanced, economy: opus; max: fable).

Claude Code reads models from its own files, so `apply` writes them there:
- `model:` and `effort:` in the frontmatter of each `.claude/agents/<agent>.md` (Claude Code
  reloads agent files, so the next subagent uses them without a restart);
- `"model"` and `"effortLevel"` (the main session) in `.claude/settings.json`
  (`.claude/settings.local.json` when the workflow is installed in `local` mode); Claude Code
  reads `model` only at session start: it takes effect from the next session (or `/model`
  now), never a reason to ask for a restart. `effortLevel` has no `max`.
The built-in Explore agent (/gh-explain) has no file: the skill passes `get explore` as the
Agent tool's `model`.

Commands (paths relative to --root, default the current directory):

  show                 every step with its effective value (domain boost applied)
  get STEP             one effective value; `get escalation` / `get explore-model` print an alias
  preset NAME          write a preset into [models] and apply it
  set STEP VALUE       change one step (or domain_boost / escalation), preset becomes
                       `custom` with every value written out, and apply
  apply                write the effective values into the agents and settings.json
  check                [models] parses and the agents and settings.json match it

Standard library only.
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gh_quality  # noqa: E402  (same folder; reads defaults.ini and the enabled packs)

MODELS = ["haiku", "sonnet", "opus", "fable"]  # weakest to strongest
EFFORTS = ["low", "medium", "high", "xhigh", "max"]
SETTINGS_EFFORTS = ["low", "medium", "high", "xhigh"]  # settings.json effortLevel
AGENTS_DIR = ".claude/agents"
SETTINGS = ".claude/settings.json"
# Steps in pipeline order. `main` = the main session (shape, design, release, orchestration);
# `explore` = the built-in Explore agent of /gh-explain; the rest are files in .claude/agents/.
STEPS = ["main", "plan-checker", "domain-scaffolder", "test-writer", "implementer",
         "reviewer", "ui-reviewer", "security-auditor", "autotest-writer", "loadtest-writer",
         "check-acceptance", "check-autotests", "check-perf", "explore"]
NOT_AGENTS = ("main", "explore")
BOOSTED = ("reviewer", "security-auditor")
EXTRA = ["domain_boost", "escalation"]

BALANCED = {
    **{s: "sonnet/medium" for s in STEPS},
    "main": "opus/high", "plan-checker": "opus/high", "reviewer": "opus/high",
    "security-auditor": "opus/high",
    "check-autotests": "haiku/medium", "check-perf": "haiku/medium",
    "domain_boost": "fable/high", "escalation": "opus",
}


def tier_up(value):
    model, effort = value.split("/")
    return f"{MODELS[min(MODELS.index(model) + 1, len(MODELS) - 1)]}/{effort}"


PRESETS = {
    "balanced": BALANCED,
    "max": {**{s: tier_up(BALANCED[s]) for s in STEPS},
            "domain_boost": "fable/high", "escalation": "fable"},
    "economy": {
        **{s: "sonnet/medium" for s in STEPS},
        "main": "sonnet/high", "plan-checker": "sonnet/high", "reviewer": "sonnet/high",
        "security-auditor": "sonnet/high",
        "check-acceptance": "haiku/medium", "check-autotests": "haiku/medium",
        "check-perf": "haiku/medium",
        "domain_boost": "opus/high", "escalation": "opus",
    },
}


def validate(key, value):
    """None if `value` is allowed for `key`, else the problem."""
    if key == "preset":
        return None if value in [*PRESETS, "custom"] else \
            f"preset = {value!r}: one of {', '.join([*PRESETS, 'custom'])} expected"
    if key == "escalation":
        return None if value in MODELS else \
            f"escalation = {value!r}: one of {', '.join(MODELS)} expected"
    if key not in STEPS and key != "domain_boost":
        return f"unknown step {key}"
    parts = value.split("/")
    if len(parts) != 2 or parts[0] not in MODELS or parts[1] not in EFFORTS:
        return (f"{key} = {value!r}: <model>/<effort> expected, model one of "
                f"{', '.join(MODELS)}, effort one of {', '.join(EFFORTS)}")
    if key == "main" and parts[1] not in SETTINGS_EFFORTS:
        return f"main = {value!r}: the main session's effort is low, medium, high or xhigh"
    return None


def stronger(a, b):
    """The stronger of two `<model>/<effort>` values: model first, then effort."""
    key = lambda v: (MODELS.index(v.split("/")[0]), EFFORTS.index(v.split("/")[1]))
    return max(a, b, key=key)


def load(root):
    """(configured values, preset, problems). Missing keys fall back to the preset, then to
    balanced; `preset` is None while the owner has not chosen one."""
    text = gh_quality.read(os.path.join(root, gh_quality.DEFAULTS_FILE))
    parser = gh_quality.parse_ini(text)
    raw = {k: " ".join(v.split()) for k, v in parser["models"].items()} \
        if parser.has_section("models") else {}
    problems = []
    preset = raw.pop("preset", "") or None
    if preset and validate("preset", preset):
        problems.append(f"{gh_quality.DEFAULTS_FILE}: {validate('preset', preset)}")
        preset = None
    values = dict(PRESETS.get(preset, BALANCED))
    for key, value in raw.items():
        if not value:
            continue
        problem = validate(key, value)
        if problem:
            problems.append(f"{gh_quality.DEFAULTS_FILE}: {problem}")
        else:
            values[key] = value
    return values, preset, problems


def effective(root):
    """(values per step with the domain boost applied, preset, boosted packs, problems)."""
    values, preset, problems = load(root)
    packs = gh_quality.security_required_by(root)
    if packs:
        for step in BOOSTED:
            values[step] = stronger(values[step], values["domain_boost"])
    return values, preset, packs, problems


def write_models(root, pairs):
    """Write `key = value` pairs into [models] of defaults.ini, keeping comments."""
    path = os.path.join(root, gh_quality.DEFAULTS_FILE)
    lines = (gh_quality.read(path) or "").splitlines()
    pending = dict(pairs)
    out, current = [], None
    for line in lines:
        m = re.match(r"^\[(\w+)\]\s*$", line)
        if m:
            if current == "models":
                out += [f"{k} = {v}" for k, v in pending.items()]
                pending = {}
            current = m.group(1)
        elif current == "models":
            km = re.match(r"^([\w-]+)\s*=", line)
            if km and km.group(1) in pending:
                comment = re.search(r"\s;.*$", line)
                line = f"{km.group(1)} = {pending.pop(km.group(1))}" + \
                    (f"  {comment.group(0).strip()}" if comment else "")
        out.append(line)
    if pending:
        if current != "models":
            out += ["", "[models]"]
        out += [f"{k} = {v}" for k, v in pending.items()]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")


FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n", re.S)


def agent_frontmatter(text, model, effort):
    """`text` with `model:` and `effort:` set in its frontmatter (effort right after model)."""
    m = FRONTMATTER.match(text)
    if not m:
        raise ValueError("no frontmatter")
    lines = [l for l in m.group(1).split("\n") if not re.match(r"^(model|effort):", l)]
    at = next((i + 1 for i, l in enumerate(lines) if l.startswith("tools:")),
              next((i + 1 for i, l in enumerate(lines) if l.startswith("description:")),
                   len(lines)))
    lines[at:at] = [f"model: {model}", f"effort: {effort}"]
    return "---\n" + "\n".join(lines) + "\n---\n" + text[m.end():]


def read_agent(root, step):
    return gh_quality.read(os.path.join(root, AGENTS_DIR, f"{step}.md"))


def apply(root):
    """Write the effective values; returns the problems (missing agent files)."""
    values, _, _, problems = effective(root)
    if problems:
        return problems
    for step in STEPS:
        if step in NOT_AGENTS:
            continue
        text = read_agent(root, step)
        if text is None:
            problems.append(f"{AGENTS_DIR}/{step}.md is missing")
            continue
        model, effort = values[step].split("/")
        new = agent_frontmatter(text, model, effort)
        if new != text:
            with open(os.path.join(root, AGENTS_DIR, f"{step}.md"), "w", encoding="utf-8") as f:
                f.write(new)
    path = os.path.join(root, gh_quality.settings_file(root))
    settings = json.loads(gh_quality.read(path) or "{}")
    model, effort = values["main"].split("/")
    if settings.get("model") != model or settings.get("effortLevel") != effort:
        settings["model"], settings["effortLevel"] = model, effort
        with open(path, "w", encoding="utf-8") as f:
            f.write(json.dumps(settings, indent=2, ensure_ascii=False) + "\n")
    return problems


def check(root):
    """Problems: [models] invalid, or an agent / settings.json not matching it."""
    values, preset, _, problems = effective(root)
    if problems or preset is None:
        return problems
    for step in STEPS:
        if step in NOT_AGENTS:
            continue
        text = read_agent(root, step) or ""
        m = FRONTMATTER.match(text)
        front = m.group(1) if m else ""
        model, effort = values[step].split("/")
        found = dict(re.findall(r"^(model|effort):\s*(\S+)", front, re.M))
        if found.get("model") != model or found.get("effort") != effort:
            problems.append(f"{AGENTS_DIR}/{step}.md: {found.get('model')}/{found.get('effort')}"
                            f" instead of {values[step]} (run `gh_models.py apply`)")
    settings_path = gh_quality.settings_file(root)
    settings = json.loads(gh_quality.read(os.path.join(root, settings_path)) or "{}")
    if f"{settings.get('model')}/{settings.get('effortLevel')}" != values["main"]:
        problems.append(f"{settings_path}: main session {settings.get('model')}/"
                        f"{settings.get('effortLevel')} instead of {values['main']} "
                        f"(run `gh_models.py apply`)")
    return problems


def summary(root):
    """One line for the session start and /gh-status: steps grouped by value."""
    values, preset, packs, problems = effective(root)
    if preset is None:
        return ("Models: not chosen yet (/gh-setup asks; agents inherit the "
                "session model).")
    groups = {}
    for step in STEPS:
        groups.setdefault(values[step], []).append(step)
    order = sorted(groups, key=lambda v: (-MODELS.index(v.split("/")[0]),
                                          -EFFORTS.index(v.split("/")[1])))
    text = "; ".join(f"{v}: {', '.join(groups[v])}" for v in order)
    boost = (f" Domain boost ({', '.join(packs)}): reviewer, security-auditor at least "
             f"{values['domain_boost']}." if packs else "")
    return (f"Models ({preset}): {text}. Implementer escalation: {values['escalation']}.{boost}"
            + "".join(f" Problem: {p}" for p in problems))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("command", choices=["show", "get", "preset", "set", "apply", "check"])
    parser.add_argument("args", nargs="*")
    parser.add_argument("--root", default=".")
    a = parser.parse_args(argv)
    try:
        if a.command == "show":
            values, preset, packs, problems = effective(a.root)
            print(f"preset = {preset or 'not chosen (balanced stands in)'}")
            for key in [*STEPS, *EXTRA]:
                mark = " (domain boost)" if packs and key in BOOSTED else ""
                print(f"{key} = {values[key]}{mark}")
            for p in problems:
                print(f"gh-models: {p}")
            return 1 if problems else 0
        if a.command == "get":
            if len(a.args) != 1 or a.args[0] not in [*STEPS, *EXTRA, "explore-model"]:
                parser.error("get takes one step, domain_boost, escalation or explore-model")
            values = effective(a.root)[0]
            key = a.args[0]
            print(values["explore"].split("/")[0] if key == "explore-model" else values[key])
            return 0
        if a.command == "preset":
            if len(a.args) != 1 or a.args[0] not in PRESETS:
                parser.error(f"preset takes one of {', '.join(PRESETS)}")
            write_models(a.root, {"preset": a.args[0],
                                  **{k: "" for k in [*STEPS, *EXTRA]}})
        elif a.command == "set":
            if len(a.args) != 2:
                parser.error("set takes STEP VALUE")
            problem = validate(*a.args)
            if problem or a.args[0] == "preset":
                print(f"gh-models: {problem or 'use `preset NAME` to change the preset'}")
                return 1
            # A changed step makes the preset `custom`, every value written out.
            values = load(a.root)[0]
            values[a.args[0]] = a.args[1]
            write_models(a.root, {"preset": "custom",
                                  **{k: values[k] for k in [*STEPS, *EXTRA]}})
        if a.command in ("preset", "set", "apply"):
            problems = apply(a.root)
            for p in problems:
                print(f"gh-models: {p}")
            if not problems:
                print(summary(a.root))
            return 1 if problems else 0
        if a.command == "check":
            problems = check(a.root)
            for p in problems:
                print(f"gh-models: {p}")
            return 1 if problems else 0
    except (ValueError, json.JSONDecodeError) as e:
        print(f"gh-models: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
