#!/usr/bin/env python3
"""SessionStart hook: prints stage, the owner's settings, the project's quality defaults,
whether the skeleton is built, the components with their profiles and the enabled rule packs
(.claude/gh/PROJECT.md), the active change, lane, build mode and progress.

An owner's unlock of the path guard (`gh_guard.py`) comes first, loudly; one given in an
earlier stage is closed here (its deny rules put back in the settings).

Reads files (and writes only to close a stale unlock); never calls the OpenSpec CLI (session
start must be fast and offline).
"""
import configparser
import json
import os
import re
import sys

ROOT = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "gh", "scripts"))
import gh_quality  # noqa: E402  (.claude/gh/scripts/gh_quality.py, stdlib only)
import gh_models  # noqa: E402  (.claude/gh/scripts/gh_models.py: models per step)
import gh_guard  # noqa: E402  (.claude/gh/scripts/gh_guard.py: the owner's unlock of the guard)


def read(name):
    try:
        with open(os.path.join(ROOT, name), encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return None


def section_word(text, heading, choices):
    """First of `choices` that appears in the section `## heading` (outside HTML comments)."""
    if not text:
        return None
    match = re.search(rf"^##\s+{heading}\s*$(.*?)(?=^##\s|\Z)", text, re.M | re.S | re.I)
    if not match:
        return None
    body = re.sub(r"<!--.*?-->", "", match.group(1), flags=re.S)
    found = re.search(r"\b(" + "|".join(choices) + r")\b", body)
    return found.group(1) if found else None


def skeleton_built():
    """True once paths.ini names the code paths (written when the skeleton is built)."""
    parser = configparser.ConfigParser(inline_comment_prefixes=(";", "#"))
    try:
        parser.read_string(read(".claude/gh/paths.ini") or "")
    except configparser.Error:
        return False
    return any(parser[s].get("code", "").strip() for s in parser.sections())


def components():
    """`name (profile, path)` per filled row of .claude/gh/PROJECT.md -> ## Components; placeholders skip."""
    body = gh_quality.section(read(".claude/gh/PROJECT.md"), "Components")
    out = []
    for line in body.splitlines():
        cells = [c.strip().strip("`") for c in line.strip().strip("|").split("|")]
        if (len(cells) < 3 or not cells[0] or cells[0].lower() == "name" or "<" in line
                or set(cells[0]) <= set("-: ")):
            continue
        out.append(f"{cells[0]} ({cells[2]}, {cells[1] or '.'})")
    return out


def project_lines():
    """Components and rule packs, one line; profiles are read from .claude/gh/profiles/."""
    found = components()
    packs = gh_quality.enabled_packs(ROOT)
    text = ("Components: " + ", ".join(found) + "." if found
            else "Components: not set yet (the first /gh-shape writes them to .claude/gh/PROJECT.md).")
    return [f"{text} Rule packs enabled: {len(packs)} (.claude/gh/PROJECT.md; .claude/gh/rules/README.md)."]


def settings(change):
    """Owner settings, quality values in force and the skeleton, a few lines."""
    try:
        v, problems, notes = gh_quality.effective(ROOT, change)
        recorded = gh_quality.load(ROOT)[2]
    except Exception as e:  # a broken file must not break the session start
        return [f"Settings: {gh_quality.DEFAULTS_FILE} does not parse ({e})."]
    if not (v.get("owner.chat") and v.get("owner.documents")):
        lines = ["Owner settings: not set; /gh-shape asks languages and channel first "
                 "(/gh-setup normally does)."]
    else:
        lines = [f"Languages: chat {v['owner.chat']}; documents {v['owner.documents']}; "
                 f"commits {v.get('owner.commits') or 'en'}; code en. "
                 f"Owner channel: {v.get('owner.channel') or '?'}."]
    other = v["tests.coverage_other"]
    source = ("change's Quality decisions" if change and gh_quality.plan_text(ROOT, change)
              else "project defaults" if recorded
              else "built-in defaults (recorded after the first plan review)")
    lines.append(
        f"Quality ({source}): TDD cycle {v['process.tdd_cycle']}; unit tests "
        f"{v['tests.scope']}; coverage domain {v['tests.coverage_domain']}%, other "
        f"{other + '%' if other != '0' else 'not enforced'}; mutation {v['tests.mutation']}%; "
        f"integration {v['tests.integration']}; stages: "
        f"{' '.join(gh_quality.stages(v)) or 'none'}.")
    try:
        lines.append(gh_models.summary(ROOT))
    except Exception as e:  # a broken file must not break the session start
        lines.append(f"Models: cannot be read ({e}).")
    adopted = v.get("project.kind") == "adopted"
    if adopted:
        lines.append("Adopted repository (base " + (v.get("project.base") or "?") + "): " +
                     ("commands and baseline set; quality on changed code." if skeleton_built()
                      else "not adopted yet (.claude/gh/adopt.md, after the first design)."))
    else:
        lines.append("Skeleton: built." if skeleton_built()
                     else "Skeleton: not built yet (built once, after the first design).")
    lines += [f"Settings problem: {p}" for p in problems]
    lines += [f"Looser than the project default: {n}" for n in notes]
    return lines


def listing(rel):
    try:
        return sorted(os.listdir(os.path.join(ROOT, rel)))
    except OSError:
        return []


def draft_lines(phase, change, base):
    """Work done in the background while the owner answers (rule 9), so a resumed session
    knows it is there."""
    lines = []
    drafts = listing(f"{base}/notes/drafts")
    if drafts and phase in ("shape", "design", "design:skeleton", "design:plan"):
        lines.append(f"Drafts written in the background: {base}/notes/drafts/ ({', '.join(drafts)}); "
                     "moved into design and the test plan when shape ends, discarded if the "
                     "owner's answers changed their basis.")
    release = f"docs/release/{change}/drafts"
    if listing(release) and (phase in ("verify", "release") or phase.startswith("build:")):
        lines.append(f"Release drafts: {release}/ ({', '.join(listing(release))}); "
                     "/gh-release uses them on PASS, a fix round updates or discards them.")
    return lines


def guard_lines():
    """The owner's unlock of the path guard, loud, first; or a line that a stale one closed."""
    root = os.path.realpath(ROOT)
    try:
        closed = gh_guard.close_if_stage_changed(root)
        line = gh_guard.short(root)
    except OSError as e:
        return [f"Guard unlock: cannot be read ({e})."]
    return [f"!!! {text}" for text in (line, closed) if text]


def summary():
    phase = (read(".claude/phase") or "missing").strip()
    change = (read(".claude/change") or "").strip()
    if change and not gh_quality.CHANGE_NAME.match(change):
        change = ""
    lines = [*guard_lines(),
             f"Workflow stage: {phase} (.claude/gh/workflow/stages.md; /gh-status for the next step).",
             *settings(change or None), *project_lines()]
    if phase == "build:amend":
        lines.append("Amend window open (gh_phase.py amend): finish the named files, then "
                     "`python3 -I .claude/gh/scripts/gh_phase.py amend done`; "
                     "files in .claude/amend.")
    if phase == "init":
        lines.append("Workflow not set up yet: run /gh-shape to describe the first change "
                     "(it sets OpenSpec up first); /gh-tour gives a guided tour of existing code.")
    if not change:
        lines.append("Active change: none.")
        return lines
    base = f"{gh_quality.CHANGES}/{change}"
    try:
        known = gh_quality.lanes(ROOT)[0]
    except Exception:  # a broken defaults.ini is reported by the settings line
        known = {}
    lane = gh_quality.change_lane(ROOT, change, known)
    mode = section_word(gh_quality.plan_text(ROOT, change), "Build mode",
                        list(gh_quality.BUILD_MODES))
    fix_round = (read(".claude/fix-round") or "0").strip()
    lines.append(f"Active change: {change}; lane: {lane or '?'}; build mode: {mode or '?'}; "
                 f"fix round: {fix_round}.")
    lane_settings = known.get(lane or "")
    if lane_settings:
        stops = [s.replace("-", " ") for s in lane_settings.get("steps", "").split()
                 if s in gh_quality.APPROVALS]
        lines.append(f"Lane {lane}: owner stops {', '.join(stops) or 'none'}; size "
                     f"{lane_settings.get('size', '?')}; steps {lane_settings.get('steps', '')}; "
                     "plan-checker "
                     f"{lane_settings.get('plan_checker', 'on')}; verify "
                     f"{lane_settings.get('verify', 'full')} "
                     f"(`gh_quality.py lane get <key>`, `lane list`).")
        if gh_quality.is_chore(lane, lane_settings):
            lines.append("Chore: no plan review and no verify; the guard tests stay green and "
                         "unchanged; continue with /gh-chore. A change of behaviour stops the "
                         "chore: propose the bug or small lane to the owner.")
    lines += draft_lines(phase, change, base)
    tasks = read(f"{base}/tasks.md")
    if tasks is None:
        lines.append("Tasks: tasks.md not written yet.")
    else:
        done = len(re.findall(r"^\s*- \[[xX]\]", tasks, re.M))
        todo = re.findall(r"^\s*- \[ \]\s*(.+)$", tasks, re.M)
        lines.append(f"Tasks: {done}/{done + len(todo)} done."
                     + (f" Next: {todo[0].strip()[:100]}" if todo else ""))
    lines += waiting_lines(change)
    return lines


def waiting_lines(change):
    """Tasks of the active change that wait for the owner (`gh_wave.py wait`)."""
    try:
        data = json.loads(read(".claude/waiting.json") or "{}")
    except ValueError:
        return ["Waiting tasks: .claude/waiting.json is unreadable."]
    tasks = data.get("tasks") if isinstance(data, dict) and data.get("change") == change else None
    if not isinstance(tasks, dict) or not tasks:
        return []
    named = "; ".join(f"{t}: {str((v or {}).get('question', ''))[:80]}" for t, v in tasks.items())
    return [f"Waiting for the owner: {named}. Ask the open question again if it was not answered; "
            f"the other tasks go on (`gh_wave.py waiting --change {change}`)."]


if __name__ == "__main__":
    print("\n".join(summary()))
