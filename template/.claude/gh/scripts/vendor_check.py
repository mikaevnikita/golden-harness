#!/usr/bin/env python3
"""Keep the vendored third-party skills exactly as recorded, and scan prompt files for hidden content.

For the golden-harness source repository (CI `lint` job); run from anywhere.

  write  [--root DIR]
         Writes template/.claude/gh/vendor/MANIFEST.sha256: one line "<sha256>  <path>" per
         vendored file, path relative to vendor/, sorted. Run it after re-vendoring, once you
         have read the new files.
  check  [--root DIR]
         Fails when a vendored file was added, removed or changed and the manifest was not
         updated, and when the scan below finds anything.

Scan (vendor/ and our own template/.claude/agents/, template/.claude/skills/, skills/):
  - invisible or bidi Unicode: zero-width characters, word joiners, a byte-order mark after the
    start of a file, bidi marks, embeddings, overrides and isolates, tag characters;
  - a download piped into a shell or interpreter (`curl ... | sh`, `wget ... | bash`);
  - a long base64 run (120+ characters with upper case, lower case and digits);
  - a `.mcp.json` or `hooks.json` file, or a `plugin.json` that declares hooks or MCP servers;
  - a symbolic link.
A real match that is fine goes into ALLOW below, with its reason; never widen a rule instead.

DIR: the repository root; default the one this script lives in. Standard library only.
"""
import argparse
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_ROOT = os.path.normpath(os.path.join(HERE, "..", "..", "..", ".."))
VENDOR = "template/.claude/gh/vendor"
MANIFEST = "MANIFEST.sha256"
OWN = ("template/.claude/agents", "template/.claude/skills", "skills")

# (path from the root, rule, line; 0 = not about a line) -> why this match is fine.
# Keyed by line on purpose: a new match in the same file still fails.
ALLOW = {
    (VENDOR + "/trailofbits/plugins/fp-check/hooks/hooks.json", "hooks-file", 0):
        "fp-check is vendored but its plugin is off (global Stop/SubagentStop prompt hooks loop); "
        "see vendor/trailofbits/NOTICE.md",
    (VENDOR + "/trailofbits/plugins/sharp-edges/skills/sharp-edges/references/lang-swift.md",
     "invisible-unicode", 96):
        "zero width joiners inside a family emoji, the example of grapheme counting",
}

INVISIBLE = {
    0x200B: "zero width space", 0x200C: "zero width non-joiner", 0x200D: "zero width joiner",
    0x2060: "word joiner", 0x2061: "function application", 0x2062: "invisible times",
    0x2063: "invisible separator", 0x2064: "invisible plus", 0xFEFF: "zero width no-break space",
    0x180E: "mongolian vowel separator", 0x061C: "arabic letter mark",
    0x200E: "left-to-right mark", 0x200F: "right-to-left mark",
    0x202A: "LRE", 0x202B: "RLE", 0x202C: "PDF", 0x202D: "LRO", 0x202E: "RLO",
    0x2066: "LRI", 0x2067: "RLI", 0x2068: "FSI", 0x2069: "PDI",
}
INVISIBLE_RE = re.compile("[%s\U000E0000-\U000E007F]" % "".join(chr(c) for c in INVISIBLE))
PIPE_RE = re.compile(
    r"\b(?:curl|wget)\b[^\n|]*\|\s*(?:sudo\s+(?:-\S+\s+)*)?"
    r"(?:ba|z|da|k|c|tc|fi)?sh\b|\b(?:curl|wget)\b[^\n|]*\|\s*(?:sudo\s+)?(?:python3?|node|perl|ruby)\b")
BASE64_RE = re.compile(r"[A-Za-z0-9+/]{120,}={0,2}")
HOOK_FILES = (".mcp.json", "hooks.json")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def walk(top):
    """Every file and symlink under top, as paths relative to top, sorted ('/' separators)."""
    out = []
    for dirpath, dirnames, filenames in os.walk(top):
        for d in list(dirnames):
            if os.path.islink(os.path.join(dirpath, d)):
                filenames.append(d)
                dirnames.remove(d)
        for name in filenames:
            out.append(os.path.relpath(os.path.join(dirpath, name), top).replace(os.sep, "/"))
    return sorted(out)


def manifest_lines(vendor):
    lines = []
    for rel in walk(vendor):
        if rel == MANIFEST:
            continue
        path = os.path.join(vendor, rel)
        digest = "symlink:" + os.readlink(path) if os.path.islink(path) else sha256(path)
        lines.append("%s  %s" % (digest, rel))
    return lines


def read_manifest(path):
    entries = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if line:
                digest, rel = line.split("  ", 1)
                entries[rel] = digest
    return entries


def manifest_problems(vendor):
    path = os.path.join(vendor, MANIFEST)
    if not os.path.isfile(path):
        return ["%s is missing: run `vendor_check.py write`" % MANIFEST]
    want = read_manifest(path)
    have = dict(reversed(line.split("  ", 1)) for line in manifest_lines(vendor))
    out = []
    for rel in sorted(set(have) - set(want)):
        out.append("added, not in the manifest: %s" % rel)
    for rel in sorted(set(want) - set(have)):
        out.append("removed, still in the manifest: %s" % rel)
    for rel in sorted(set(have) & set(want)):
        if have[rel] != want[rel]:
            out.append("changed since the manifest: %s" % rel)
    return out


def scan_text(text):
    """(rule, line number, detail) for each suspicious match in text."""
    found = []
    for n, line in enumerate(text.split("\n"), 1):
        names = []
        for m in INVISIBLE_RE.finditer(line):
            c = ord(m.group())
            if c == 0xFEFF and n == 1 and m.start() == 0:
                continue  # a byte-order mark at the start of the file
            name = "U+%04X %s" % (c, INVISIBLE.get(c, "tag character"))
            if name not in names:
                names.append(name)
        if names:
            found.append(("invisible-unicode", n, ", ".join(names)))
        if PIPE_RE.search(line):
            found.append(("pipe-to-shell", n, line.strip()[:120]))
        for m in BASE64_RE.finditer(line):
            s = m.group()
            if re.search(r"[A-Z]", s) and re.search(r"[a-z]", s) and re.search(r"[0-9]", s):
                found.append(("base64-blob", n, "%d characters: %s..." % (len(s), s[:40])))
    return found


def scan_file(path, rel):
    """(rel, rule, line, detail) findings for one file; line 0 when not about a line."""
    name = os.path.basename(rel)
    if os.path.islink(path):
        return [(rel, "symlink", 0, "-> " + os.readlink(path))]
    out = []
    if name in HOOK_FILES:
        out.append((rel, "hooks-file", 0, "a %s file" % name))
    with open(path, "rb") as f:
        data = f.read()
    if b"\0" in data:
        return out  # binary
    text = data.decode("utf-8", errors="replace")
    if name == "plugin.json":
        try:
            keys = set(json.loads(text))
        except (ValueError, TypeError):
            keys = set()
        for key in sorted(keys & {"hooks", "mcpServers"}):
            out.append((rel, "hooks-file", 0, "plugin.json declares %r" % key))
    out.extend((rel, rule, n, detail) for rule, n, detail in scan_text(text))
    return out


def scan(root, tops):
    findings = []
    for top in tops:
        full = os.path.join(root, top)
        if not os.path.isdir(full):
            continue
        for rel in walk(full):
            if top == VENDOR and rel == MANIFEST:
                continue
            path_rel = top + "/" + rel
            for f in scan_file(os.path.join(full, rel), path_rel):
                if f[:3] not in ALLOW:
                    findings.append(f)
    return findings


def cmd_write(root):
    vendor = os.path.join(root, VENDOR)
    lines = manifest_lines(vendor)
    with open(os.path.join(vendor, MANIFEST), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print("vendor: wrote %s (%d files)" % (MANIFEST, len(lines)))
    return 0


def cmd_check(root):
    vendor = os.path.join(root, VENDOR)
    if not os.path.isdir(vendor):
        print("vendor: no %s under %s" % (VENDOR, root), file=sys.stderr)
        return 1
    problems = manifest_problems(vendor)
    for rel, rule, n, detail in scan(root, (VENDOR,) + OWN):
        problems.append("%s%s: %s: %s" % (rel, ":%d" % n if n else "", rule, detail))
    for p in problems:
        print("vendor: " + p, file=sys.stderr)
    if problems:
        print("vendor: %d problem(s). After re-vendoring and reading the new files, run "
              "`python3 template/.claude/gh/scripts/vendor_check.py write`; a fine match goes "
              "into ALLOW in vendor_check.py with its reason." % len(problems), file=sys.stderr)
        return 1
    print("vendor: manifest matches; no hidden content found")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("command", choices=("write", "check"))
    p.add_argument("--root", default=DEFAULT_ROOT)
    a = p.parse_args(argv)
    return cmd_write(a.root) if a.command == "write" else cmd_check(a.root)


if __name__ == "__main__":
    sys.exit(main())
