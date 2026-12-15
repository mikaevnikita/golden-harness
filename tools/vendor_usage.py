#!/usr/bin/env python3
"""Every vendored skill or plugin unit is used or explained, and listed in guide/borrowed.md.

For the golden-harness source repository (CI `lint` job); run from anywhere.

  vendor_usage.py [--root DIR] [--list]

A *unit* is one piece of a vendored folder (template/.claude/gh/vendor/<vendor>/):
  - <vendor>/plugins/<plugin>/<kind>/<entry> for kind skills, agents, commands, workflows,
    plays, templates, data: each entry (a folder or a file) is one unit;
  - <vendor>/plugins/<plugin>/<kind> for kind hooks, references: the whole folder is one unit;
  - <vendor>/reference/<name>: one unit each;
  - a vendor folder with neither plugins/ nor reference/ (karpathy) is one unit.

Check 1, used: a non-vendor file of the template (agents, skills, hooks, output styles, rules,
gh/*.md, gh/*.mk, gh/*.ini, profiles, rule packs, scripts; not the tests, not THIRD_PARTY.md)
names the unit, in one of these forms:
  - its path tail `<kind>/<entry>` (`skills/tdd`, `plays/api-security-review.md`,
    `agents/data-flow-analyzer.md`, `reference/wait-what`; `<plugin>/<kind>` for hooks and
    references; `vendor/<vendor>` for a whole-folder unit);
  - `<plugin>:<entry>` (`mattpocock:tdd`, `/insecure-defaults:audit`);
  - the bare entry name in backticks (`` `sharp-edges` ``).
A unit no file names is allowed only when it matches a pattern of ALLOW below, with the reason.

Check 2, documented: guide/borrowed.md names every unit by `<plugin>/<kind>/<entry>`
(`fp-check/agents/poc-builder.md`, `mattpocock/skills/tdd`), `<vendor>/reference/<name>` or
`<vendor>/` for a whole-folder unit.

Also fails on an ALLOW pattern that matches no unit (a typo or a removed unit).
--list prints every unit with its two tokens. DIR: the repository root; default the one this
script lives in. Standard library only, Python 3.9+.
"""
import argparse
import fnmatch
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_ROOT = os.path.normpath(os.path.join(HERE, ".."))
TEMPLATE = "template/.claude"
VENDOR = TEMPLATE + "/gh/vendor"
GUIDE = "guide/borrowed.md"
PER_ENTRY = ("skills", "agents", "commands", "workflows", "plays", "templates", "data")
WHOLE = ("hooks", "references")

# Pattern (fnmatch, relative to vendor/) -> why the unit is vendored though no file names it.
ALLOW = {
    "trailofbits/plugins/fp-check/hooks":
        "the fp-check plugin is off (its global Stop/SubagentStop prompt hooks loop); the "
        "method is read as files and the hooks have no effect",
    "trailofbits/plugins/insecure-defaults/references":
        "read by the enabled insecure-defaults plugin's own audit command, not by our files",
    "trailofbits/plugins/sharp-edges/agents/sharp-edges-analyzer":
        "loaded with the enabled sharp-edges plugin; the workflow names only the skill",
    "trailofbits/plugins/static-analysis/skills/sarif-parsing":
        "loaded with the enabled static-analysis plugin; the workflow names only "
        "/static-analysis:semgrep-scan and the codeql skill",
    "trailofbits/plugins/static-analysis/skills/semgrep":
        "read by the enabled plugin's semgrep-scan workflow (its scripts and references)",
    "trailofbits/plugins/static-analysis/workflows/codeql-build":
        "loaded with the enabled static-analysis plugin; CodeQL, when approved, follows "
        "skills/codeql/SKILL.md instead",
    "trailofbits/plugins/entry-point-analyzer/commands/entry-points":
        "the plugin is not enabled; the smart-contracts kit reads its skill as a method",
    "owasp/plugins/*/agents/*":
        "the OWASP plugins are not enabled; the kits read their skills and plays as a method, "
        "so the agent files have no effect",
    "owasp/plugins/*/templates/report":
        "report layout of the OWASP skills; our kit reports are kit-<id>-<n>.md and the "
        "security report follows security_check.py",
    "owasp/plugins/code-security-skills/data/mastg":
        "MASTG tests the mobile-code-review skill and play point to; the auditor reads "
        "data/masvs",
    "owasp/plugins/code-security-skills/plays/securability-engineering-review":
        "the skill is read only as a checklist at design time (no 0-10 scores), so its scored "
        "play is not followed",
    "owasp/plugins/code-security-skills/plays/securable-generation":
        "play of securability-engineering, which generates code and is not used",
    "owasp/plugins/ai-security-skills/plays/agent-security-audit":
        "the llm kit names the skill only, not its play",
    "owasp/plugins/ai-security-skills/plays/agentic-ai-risk-assess":
        "the llm kit names the skill only, not its play",
    "owasp/plugins/ai-security-skills/plays/mcp-server-review":
        "the llm kit names the skill only, not its play",
}


def strip_ext(name):
    base, ext = os.path.splitext(name)
    return base if ext in (".md", ".js", ".json") else name


def units(vendor_dir):
    """[(path relative to vendor/, use tokens, guide token)], sorted by path."""
    found = []
    for vendor in sorted(os.listdir(vendor_dir)):
        vpath = os.path.join(vendor_dir, vendor)
        if not os.path.isdir(vpath) or vendor.startswith("."):
            continue
        plugins = os.path.join(vpath, "plugins")
        reference = os.path.join(vpath, "reference")
        if not os.path.isdir(plugins) and not os.path.isdir(reference):
            found.append((vendor, ["vendor/" + vendor], vendor + "/"))
            continue
        if os.path.isdir(reference):
            for name in sorted(os.listdir(reference)):
                found.append((f"{vendor}/reference/{name}", ["reference/" + name],
                              f"{vendor}/reference/{name}"))
        if not os.path.isdir(plugins):
            continue
        for plugin in sorted(os.listdir(plugins)):
            ppath = os.path.join(plugins, plugin)
            if not os.path.isdir(ppath):
                continue
            for kind in sorted(os.listdir(ppath)):
                kpath = os.path.join(ppath, kind)
                if not os.path.isdir(kpath):
                    continue
                rel = f"{vendor}/plugins/{plugin}/{kind}"
                if kind in WHOLE:
                    found.append((rel, [f"{plugin}/{kind}"], f"{plugin}/{kind}"))
                elif kind in PER_ENTRY:
                    for entry in sorted(os.listdir(kpath)):
                        if entry.startswith("."):
                            continue
                        name = strip_ext(entry)
                        found.append((f"{rel}/{name}",
                                      [f"{kind}/{name}", f"{plugin}:{name}", f"`{name}`"],
                                      f"{plugin}/{kind}/{entry}"))
    return found


def sources(root):
    """Texts of the non-vendor template files that may name a vendored unit."""
    base = os.path.join(root, TEMPLATE)
    texts = {}
    for dirpath, dirnames, filenames in os.walk(base):
        rel_dir = os.path.relpath(dirpath, base)
        if rel_dir.split(os.sep)[:2] == ["gh", "vendor"]:
            dirnames[:] = []
            continue
        for name in filenames:
            if name.startswith("test_") or name == "THIRD_PARTY.md":
                continue
            if not name.endswith((".md", ".py", ".mk", ".ini", ".json")):
                continue
            path = os.path.join(dirpath, name)
            with open(path, encoding="utf-8", errors="replace") as f:
                texts[os.path.relpath(path, root)] = f.read()
    return texts


def token_re(token):
    if token.startswith("`"):
        return re.compile(re.escape(token))
    return re.compile(r"(?<![A-Za-z0-9_-])" + re.escape(token) + r"(?![A-Za-z0-9_-])")


def check(root):
    vendor_dir = os.path.join(root, VENDOR)
    if not os.path.isdir(vendor_dir):
        return [f"no vendor folder at {VENDOR}"]
    all_units = units(vendor_dir)
    texts = sources(root)
    guide_path = os.path.join(root, GUIDE)
    guide = ""
    problems = []
    if os.path.isfile(guide_path):
        with open(guide_path, encoding="utf-8") as f:
            guide = f.read()
    else:
        problems.append(f"{GUIDE} is missing")
    for path, use_tokens, guide_token in all_units:
        patterns = [token_re(t) for t in use_tokens]
        used = any(p.search(text) for text in texts.values() for p in patterns)
        allowed = any(fnmatch.fnmatch(path, pat) for pat in ALLOW)
        if not used and not allowed:
            problems.append(f"unused: {path} (no template file names "
                            f"{' or '.join(use_tokens)}; use it, or add it to ALLOW with a reason)")
        if guide and guide_token not in guide:
            problems.append(f"undocumented: {path} (add `{guide_token}` to {GUIDE})")
    for pat in ALLOW:
        if not any(fnmatch.fnmatch(path, pat) for path, _, _ in all_units):
            problems.append(f"stale ALLOW entry: {pat} matches no vendored unit")
    return problems


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--root", default=DEFAULT_ROOT)
    parser.add_argument("--list", action="store_true")
    args = parser.parse_args(argv)
    root = os.path.abspath(args.root)
    if args.list:
        for path, use_tokens, guide_token in units(os.path.join(root, VENDOR)):
            print(f"{path}\tuse: {', '.join(use_tokens)}\tguide: {guide_token}")
        return 0
    problems = check(root)
    for p in problems:
        print(p)
    print(f"vendor_usage: {len(problems)} problem(s)" if problems else "vendor_usage: ok")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
