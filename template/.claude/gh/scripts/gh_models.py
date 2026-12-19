#!/usr/bin/env python3
"""Models per workflow step: `[models]` in `.claude/gh/defaults.ini`, applied to Claude Code.

Each agent of `.claude/agents/` runs on `<model>/<effort>`:
model `haiku | sonnet | opus | fable`, effort `low | medium | high | xhigh | max`. The owner
picks a preset in /gh-setup (`.claude/gh/bootstrap.md`) and may change any step
later. The main session's model is the owner's own (`/model`, their settings): it is never
written here. Presets:

  balanced  thinking steps on Opus, writing steps on Sonnet, test runs on Haiku (default)
  max       every model one tier up: Haiku -> Sonnet, Sonnet -> Opus, Opus -> Fable
  economy   Sonnet everywhere, every check-* agent on Haiku

Two extra keys:
- `domain_boost` — while a `.claude/gh/rules/domain/fintech/` or `.claude/gh/rules/domain/crypto/` pack is enabled
  (.claude/gh/PROJECT.md -> Rule packs), `reviewer` and `security-auditor` run at least on it
  (balanced, max: fable/high; economy: opus/high). It only raises a step, never lowers it.
- `escalation` — the model alias /gh-build passes to `implementer` after two red gate-task
  runs in a row on the same task (balanced, economy: opus; max: fable).

Context windows: `[windows]` in defaults.ini, one key per step and `main` (not `explore`), the
auto-compact window in tokens: `100k`, `200k`, `300k`, `400k` or any value from 100k to 1m.
Empty = the window of the models preset (a `custom` preset: balanced):

  economy        main session 200k, every agent 100k
  balanced, max  main session 400k, every agent 200k

A bigger window spreads the model's attention and costs more per turn, so 400k is the
practical top. An agent's window only makes it compact **earlier** than the window it inherits
from the session (Claude Code >= 2.1.296): one above `main` runs at `main`, and the summary says
so. `window STEP VALUE` changes one step (`agents`: every step but `main`) and
writes every window out; `window default` clears them back to the preset.

Claude Code reads models from its own files, so `apply` writes them there:
- `model:`, `effort:` and `autoCompactWindow:` in the frontmatter of each `.claude/agents/<agent>.md` (Claude Code
  reloads agent files, so the next subagent uses them without a restart);
- `"autoCompactWindow"` (the main session's window) in `.claude/settings.local.json`. It wins
  over a top-level key in the owner's `~/.claude/settings.json`; `--autocompact` and the
  `CLAUDE_CODE_AUTO_COMPACT_WINDOW` variable win over it (the summary names the variable when
  it is set). The running session keeps the window it started with: a session that
  wrote 200k at setup still compacted near 368k (the 1M models' `auto` window), and the next
  session compacted near 167k. So when the main window changes, `apply` prints RESTART_NOTE
  and the skill passes it to the owner. `/autocompact` with no value shows the window in use.
  A window the owner saved per model with `/autocompact` (`modelSettings` in user settings)
  may still win: the docs give that order only within one file.
The built-in Explore agent (/gh-explain) and the research agents of /gh-tour have no file: the
skills pass `get explore-model` as the Agent tool's `model`.

Commands (paths relative to --root, default the current directory):

  show                 every step with its effective value (domain boost applied)
  get STEP             one effective value; `get escalation` / `get explore-model` print an alias
  preset NAME          write a preset into [models] (and clear [windows]) and apply it
  set STEP VALUE       change one step (or domain_boost / escalation), preset becomes
                       `custom` with every value written out, and apply
  window STEP VALUE    change one step's context window (every window written out), apply;
                       STEP `agents` = every step but main
  window default       clear [windows]: every step back to the preset's window, apply
  apply                write the effective values into the agents and the main window into
                       settings.local.json
  check                [models] parses and the agents and settings.local.json match it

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
AGENTS_DIR = ".claude/agents"
# Steps in pipeline order. `explore` = the Explore agent of /gh-explain (and /gh-tour); the rest are
# files in .claude/agents/.
STEPS = ["plan-checker", "skeleton-builder", "planner", "domain-scaffolder", "test-writer", "implementer",
         "merger", "reviewer", "ui-reviewer", "security-auditor", "autotest-writer", "loadtest-writer",
         "securitytest-writer", "check-acceptance", "check-autotests", "check-perf", "explore"]
NOT_AGENTS = ("explore",)
BOOSTED = ("reviewer", "security-auditor")
EXTRA = ["domain_boost", "escalation"]
# `main` = the main session (shape, design, release, orchestration): only its window is ours.
# explore is built in: no file to write.
WINDOW_STEPS = ["main", *(s for s in STEPS if s != "explore")]
OLD_KEYS = ("main",)  # [models] keys written before 3.0, now ignored
WINDOW_MIN, WINDOW_MAX = 100_000, 1_000_000
ENV_WINDOW = "CLAUDE_CODE_AUTO_COMPACT_WINDOW"
RESTART_NOTE = ("The main session's context window ({window}) applies from the next Claude Code "
                "session; this one keeps its current window. To use it now, quit and run "
                "`claude --continue` in this folder (the conversation stays). `/autocompact` "
                "shows the window in use.")

BALANCED = {
    **{s: "sonnet/medium" for s in STEPS},
    "plan-checker": "opus/high", "planner": "opus/high",
    "skeleton-builder": "sonnet/high", "reviewer": "opus/high", "security-auditor": "opus/high",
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
        "plan-checker": "sonnet/high", "planner": "sonnet/high",
        "skeleton-builder": "sonnet/high", "reviewer": "sonnet/high",
        "security-auditor": "sonnet/high",
        "check-acceptance": "haiku/medium", "check-autotests": "haiku/medium",
        "check-perf": "haiku/medium",
        "domain_boost": "opus/high", "escalation": "opus",
    },
}


WINDOWS = {
    "economy": {**{s: "100k" for s in WINDOW_STEPS}, "main": "200k"},
    "balanced": {**{s: "200k" for s in WINDOW_STEPS}, "main": "400k"},
}
WINDOWS["max"] = dict(WINDOWS["balanced"])


def window_tokens(value):
    """Tokens of a window value (`200k`, `1m`, `250000`), or None when it is not one."""
    m = re.fullmatch(r"(\d+)(k|m)?", str(value).strip().lower())
    if not m:
        return None
    tokens = int(m.group(1)) * {None: 1, "k": 1000, "m": 1_000_000}[m.group(2)]
    return tokens if WINDOW_MIN <= tokens <= WINDOW_MAX else None


def window_text(tokens):
    """`200k`, `1m`: how a window is written in [windows] and shown."""
    return "1m" if tokens == 1_000_000 else (f"{tokens // 1000}k" if tokens % 1000 == 0
                                              else str(tokens))


def validate_window(step, value):
    """None if `value` is an allowed window for `step`, else the problem."""
    if step not in WINDOW_STEPS:
        return f"unknown step {step} for a window ({', '.join(WINDOW_STEPS)})"
    if window_tokens(value) is None:
        return (f"window {step} = {value!r}: tokens from 100k to 1m expected, "
                f"e.g. 100k, 200k, 300k, 400k")
    return None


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
    return None


def stronger(a, b):
    """The stronger of two `<model>/<effort>` values: model first, then effort."""
    key = lambda v: (MODELS.index(v.split("/")[0]), EFFORTS.index(v.split("/")[1]))
    return max(a, b, key=key)


def parse_defaults(root):
    return gh_quality.parse_ini(gh_quality.read(os.path.join(root, gh_quality.DEFAULTS_FILE)))


def load_windows(root, preset):
    """(window in tokens per step, problems). Empty keys: the preset's window."""
    parser = parse_defaults(root)
    values = {s: window_tokens(v) for s, v in WINDOWS.get(preset, WINDOWS["balanced"]).items()}
    problems = []
    if parser.has_section("windows"):
        for key, value in parser["windows"].items():
            value = " ".join(value.split())
            if not value:
                continue
            problem = validate_window(key, value)
            if problem:
                problems.append(f"{gh_quality.DEFAULTS_FILE}: {problem}")
            else:
                values[key] = window_tokens(value)
    return values, problems


def load(root):
    """(configured values, preset, problems). Missing keys fall back to the preset, then to
    balanced; `preset` is None while the owner has not chosen one."""
    parser = parse_defaults(root)
    raw = {k: " ".join(v.split()) for k, v in parser["models"].items()} \
        if parser.has_section("models") else {}
    problems = []
    preset = raw.pop("preset", "") or None
    if preset and validate("preset", preset):
        problems.append(f"{gh_quality.DEFAULTS_FILE}: {validate('preset', preset)}")
        preset = None
    values = dict(PRESETS.get(preset, BALANCED))
    for key, value in raw.items():
        if not value or key in OLD_KEYS:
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


def effective_windows(root):
    """(window in tokens per step, problems)."""
    return load_windows(root, load(root)[1])


def write_models(root, pairs, section="models"):
    """Write `key = value` pairs into a section ([models], [windows]) of defaults.ini,
    keeping comments."""
    path = os.path.join(root, gh_quality.DEFAULTS_FILE)
    lines = (gh_quality.read(path) or "").splitlines()
    pending = dict(pairs)
    out, current = [], None
    for line in lines:
        m = re.match(r"^\[(\w+)\]\s*$", line)
        if m:
            if current == section:
                out += [f"{k} = {v}" for k, v in pending.items()]
                pending = {}
            current = m.group(1)
        elif current == section:
            km = re.match(r"^([\w-]+)\s*=", line)
            if km and km.group(1) in pending:
                comment = re.search(r"\s;.*$", line)
                line = f"{km.group(1)} = {pending.pop(km.group(1))}" + \
                    (f"  {comment.group(0).strip()}" if comment else "")
        out.append(line)
    if pending:
        if current != section:
            out += ["", f"[{section}]"]
        out += [f"{k} = {v}" for k, v in pending.items()]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")


FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n", re.S)


def agent_frontmatter(text, model, effort, window):
    """`text` with `model:`, `effort:` and `autoCompactWindow:` set in its frontmatter, in
    this order."""
    m = FRONTMATTER.match(text)
    if not m:
        raise ValueError("no frontmatter")
    lines = [l for l in m.group(1).split("\n")
             if not re.match(r"^(model|effort|autoCompactWindow):", l)]
    at = next((i + 1 for i, l in enumerate(lines) if l.startswith("tools:")),
              next((i + 1 for i, l in enumerate(lines) if l.startswith("description:")),
                   len(lines)))
    lines[at:at] = [f"model: {model}", f"effort: {effort}", f"autoCompactWindow: {window}"]
    return "---\n" + "\n".join(lines) + "\n---\n" + text[m.end():]


def read_agent(root, step):
    return gh_quality.read(os.path.join(root, AGENTS_DIR, f"{step}.md"))


def apply(root):
    """Write the effective values; returns the problems (missing agent files). Sets
    `apply.main_changed` when the main session's window in the settings file changed."""
    apply.main_changed = False
    values, _, _, problems = effective(root)
    windows, window_problems = effective_windows(root)
    problems += window_problems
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
        new = agent_frontmatter(text, model, effort, windows[step])
        if new != text:
            with open(os.path.join(root, AGENTS_DIR, f"{step}.md"), "w", encoding="utf-8") as f:
                f.write(new)
    path = os.path.join(root, gh_quality.settings_file(root))
    settings = json.loads(gh_quality.read(path) or "{}")
    if settings.get("autoCompactWindow") != windows["main"]:
        settings["autoCompactWindow"] = windows["main"]
        apply.main_changed = True
        with open(path, "w", encoding="utf-8") as f:
            f.write(json.dumps(settings, indent=2, ensure_ascii=False) + "\n")
    return problems


def check(root):
    """Problems: [models] invalid, or an agent / the main window not matching it."""
    values, preset, _, problems = effective(root)
    windows, window_problems = effective_windows(root)
    problems += window_problems
    if problems or preset is None:
        return problems
    for step in STEPS:
        if step in NOT_AGENTS:
            continue
        text = read_agent(root, step) or ""
        m = FRONTMATTER.match(text)
        front = m.group(1) if m else ""
        model, effort = values[step].split("/")
        found = dict(re.findall(r"^(model|effort|autoCompactWindow):\s*(\S+)", front, re.M))
        if found.get("model") != model or found.get("effort") != effort:
            problems.append(f"{AGENTS_DIR}/{step}.md: {found.get('model')}/{found.get('effort')}"
                            f" instead of {values[step]} (run `gh_models.py apply`)")
        if found.get("autoCompactWindow") != str(windows[step]):
            problems.append(f"{AGENTS_DIR}/{step}.md: autoCompactWindow "
                            f"{found.get('autoCompactWindow')} instead of {windows[step]} "
                            f"(run `gh_models.py apply`)")
    settings_path = gh_quality.settings_file(root)
    settings = json.loads(gh_quality.read(os.path.join(root, settings_path)) or "{}")
    if settings.get("autoCompactWindow") != windows["main"]:
        problems.append(f"{settings_path}: main session autoCompactWindow "
                        f"{settings.get('autoCompactWindow')} instead of {windows['main']} "
                        f"(run `gh_models.py apply`)")
    return problems


def windows_summary(root):
    """`main 400k; 200k: every agent` or the steps grouped by window."""
    windows, problems = effective_windows(root)
    groups = {}
    for step in WINDOW_STEPS[1:]:
        groups.setdefault(windows[step], []).append(step)
    agents = "; ".join(f"{window_text(w)}: "
                       f"{'every agent' if len(groups) == 1 else ', '.join(groups[w])}"
                       for w in sorted(groups, reverse=True))
    env = os.environ.get(ENV_WINDOW)
    override = f" {ENV_WINDOW}={env} is set and overrides them." if env else ""
    above = [s for s in WINDOW_STEPS[1:] if windows[s] > windows["main"]]
    if above:
        override += (f" Note: {', '.join(above)} above the main session's "
                     f"{window_text(windows['main'])} run at {window_text(windows['main'])} "
                     "(an agent's window only makes it compact earlier).")
    return (f"Context windows: main {window_text(windows['main'])}; {agents}.{override}"
            + "".join(f" Problem: {p}" for p in problems))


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
    text += "; the main session: your own model"
    boost = (f" Domain boost ({', '.join(packs)}): reviewer, security-auditor at least "
             f"{values['domain_boost']}." if packs else "")
    return (f"Models ({preset}): {text}. Implementer escalation: {values['escalation']}.{boost}"
            + "".join(f" Problem: {p}" for p in problems) + " " + windows_summary(root))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("command",
                        choices=["show", "get", "preset", "set", "window", "apply", "check"])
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
            windows, window_problems = effective_windows(a.root)
            problems += window_problems
            for step in WINDOW_STEPS:
                print(f"window {step} = {window_text(windows[step])}")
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
            write_models(a.root, {k: "" for k in WINDOW_STEPS}, "windows")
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
            windows = effective_windows(a.root)[0]  # kept: `custom` alone means balanced
            write_models(a.root, {"preset": "custom",
                                  **{k: values[k] for k in [*STEPS, *EXTRA]}})
            write_models(a.root, {k: window_text(v) for k, v in windows.items()}, "windows")
        elif a.command == "window":
            if a.args == ["default"]:
                write_models(a.root, {k: "" for k in WINDOW_STEPS}, "windows")
            elif len(a.args) == 2:
                step, value = a.args
                problem = validate_window("implementer" if step == "agents" else step, value)
                if problem:
                    print(f"gh-models: {problem}")
                    return 1
                windows = effective_windows(a.root)[0]
                for key in (WINDOW_STEPS[1:] if step == "agents" else [step]):
                    windows[key] = window_tokens(value)
                write_models(a.root, {k: window_text(v) for k, v in windows.items()}, "windows")
            else:
                parser.error("window takes STEP VALUE or `default`")
        if a.command in ("preset", "set", "window", "apply"):
            problems = apply(a.root)
            for p in problems:
                print(f"gh-models: {p}")
            if not problems:
                print(summary(a.root))
                if apply.main_changed:
                    print(RESTART_NOTE.format(
                        window=window_text(effective_windows(a.root)[0]["main"])))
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
