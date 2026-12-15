#!/usr/bin/env python3
"""Re-vendor one third-party folder from a pinned upstream commit, and show what is new.

For the golden-harness source repository only (`tools/` is never installed): it refuses to
run on a folder without `install.sh`, `skills/gh-setup/` and the vendor manifest.

  vendor_update.py <vendor> <git-url-or-path> <commit> [--only TO ...] [--dry-run]
                   [--no-skillspector] [--root DIR]

Steps:
  1. fetch the upstream at <commit> into a temporary folder (no hooks run, nothing is built);
  2. copy the paths this vendor takes (vendor/SOURCES.json: from -> to, excludes; symbolic
     links are always left out) and print the added, removed and changed files;
  3. scan old and new with vendor_check.py and print only the findings that are new;
     when `skillspector` is on PATH, scan old and new with it too (`--no-llm`) and print its
     new findings (never required);
  4. write the new files, put the new commit in SOURCES.json, the vendor's NOTICE.md (and its
     other files of ours that name the old commit) and template/.claude/THIRD_PARTY.md, and
     rewrite MANIFEST.sha256.
--dry-run stops after step 3 and writes nothing. --only limits the update to the named 'to'
paths (a vendor whose parts are pinned at different commits, like trailofbits).
Then read every added and changed file before you commit. Standard library only.
"""
import argparse
import collections
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vendor_check as vc  # noqa: E402

SOURCES = "SOURCES.json"
THIRD_PARTY = "template/.claude/THIRD_PARTY.md"
TAG = "vendor-update: "


class Failure(Exception):
    pass


def say(text=""):
    print(TAG + text if text else "")


def is_harness_repo(root):
    return (os.path.isfile(os.path.join(root, "install.sh"))
            and os.path.isdir(os.path.join(root, "skills", "gh-setup"))
            and os.path.isfile(os.path.join(root, vc.VENDOR, vc.MANIFEST)))


def git(args, cwd):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    r = subprocess.run(["git", "-c", "advice.detachedHead=false"] + args, cwd=cwd, env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
    return r.returncode, r.stdout.strip(), r.stderr.strip()


def fetch(url, commit, tmp):
    """Check the upstream out at commit under tmp; (folder, full sha, commit date)."""
    if os.path.isdir(url):
        url = os.path.abspath(url)
    up = os.path.join(tmp, "upstream")
    os.makedirs(up)
    git(["init", "-q"], up)
    code, _, _ = git(["fetch", "-q", "--depth", "1", url, commit], up)
    if code == 0:
        code, _, err = git(["checkout", "-q", "FETCH_HEAD"], up)
    if code != 0:  # a short sha or a server that refuses a sha: take the whole history
        shutil.rmtree(up)
        code, _, err = git(["clone", "-q", "--no-checkout", url, up], tmp)
        if code != 0:
            raise Failure("cannot fetch %s: %s" % (url, err))
        code, _, err = git(["checkout", "-q", commit], up)
        if code != 0:
            raise Failure("no commit %s in %s: %s" % (commit, url, err))
    _, sha, _ = git(["rev-parse", "HEAD"], up)
    _, date, _ = git(["log", "-1", "--format=%cd", "--date=short"], up)
    return up, sha, date


def load_sources(vendor_dir):
    with open(os.path.join(vendor_dir, SOURCES), encoding="utf-8") as f:
        return json.load(f)


def take(upstream, mapping):
    """(files {to-path: abs path}, left out [upstream paths]) for one mapping."""
    src = os.path.join(upstream, mapping["from"])
    files, left = {}, []
    if os.path.islink(src):
        return files, [mapping["from"] + " (symbolic link)"]
    if os.path.isfile(src):
        return {mapping["to"]: src}, left
    if not os.path.isdir(src):
        raise Failure("upstream has no %s" % mapping["from"])
    for rel in vc.walk(src):
        path = os.path.join(src, rel)
        if os.path.islink(path):
            left.append("%s/%s (symbolic link)" % (mapping["from"], rel))
        elif any(fnmatch.fnmatch(rel, pat) for pat in mapping.get("exclude", ())):
            left.append("%s/%s (excluded)" % (mapping["from"], rel))
        else:
            files[mapping["to"] + "/" + rel] = path
    return files, left


def current(vendor_dir, mapping):
    """{to-path: abs path} of what the vendor folder holds now for one mapping."""
    path = os.path.join(vendor_dir, mapping["to"])
    if os.path.isfile(path) or os.path.islink(path):
        return {mapping["to"]: path}
    if not os.path.isdir(path):
        return {}
    return {mapping["to"] + "/" + rel: os.path.join(path, rel) for rel in vc.walk(path)}


def digest(path):
    return "symlink:" + os.readlink(path) if os.path.islink(path) else vc.sha256(path)


def compare(old, new):
    added = sorted(set(new) - set(old))
    removed = sorted(set(old) - set(new))
    changed = sorted(r for r in set(old) & set(new) if digest(old[r]) != digest(new[r]))
    return added, removed, changed


def new_findings(name, old, new):
    """vendor_check findings in new that old lacks (line numbers ignored for the match)."""
    prefix = "%s/%s/" % (vc.VENDOR, name)

    def scan(files):
        out = []
        for rel in sorted(files):
            out.extend(vc.scan_file(files[rel], prefix + rel))
        return out

    seen = collections.Counter((f[0], f[1], f[3]) for f in scan(old))
    fresh = []
    for f in scan(new):
        key = (f[0], f[1], f[3])
        if seen[key]:
            seen[key] -= 1
        else:
            fresh.append(f)
    return fresh


def skill_dirs(files):
    """{skill folder (to-path): abs folder} for every SKILL.md among the files."""
    return {os.path.dirname(rel): os.path.dirname(path)
            for rel, path in files.items() if os.path.basename(rel) == "SKILL.md"}


def skillspector_issues(folder):
    """Set of (fingerprint, text) from one `skillspector scan --no-llm` run, or None."""
    try:
        r = subprocess.run(["skillspector", "scan", folder, "--no-llm", "--format", "json"],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           universal_newlines=True, timeout=600)
        report = json.loads(r.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    skills = report.get("skills") or [report]
    out = set()
    for skill in skills:
        for i in skill.get("issues") or ():
            loc = i.get("location") or {}
            fp = i.get("match_fingerprint") or "%s|%s|%s" % (i.get("id"), loc.get("file"),
                                                            i.get("finding"))
            out.add((fp, "%s %s %s/%s at %s:%s" % (
                i.get("severity", "?"), i.get("id", "?"), i.get("category", "?"),
                i.get("pattern", "?"), loc.get("file", "?"), loc.get("start_line", "?"))))
    return out


def run_skillspector(old, new):
    old_dirs, new_dirs = skill_dirs(old), skill_dirs(new)
    say("skillspector: scanning %d old and %d new skill folder(s) (--no-llm)"
        % (len(old_dirs), len(new_dirs)))
    count = 0
    for rel in sorted(new_dirs):
        after = skillspector_issues(new_dirs[rel])
        if after is None:
            say("skillspector: could not read its report for %s; run it by hand" % rel)
            continue
        before = skillspector_issues(old_dirs[rel]) if rel in old_dirs else set()
        known = {fp for fp, _ in before or ()}
        for fp, text in sorted(after):
            if fp not in known:
                say("skillspector: new in %s: %s" % (rel, text))
                count += 1
    say("skillspector: %d new finding(s)" % count)


def replace_commit(text, old, new, date, rows=None):
    """Put new in place of old in text (only in lines holding one of rows, when given)."""
    def fix(line):
        line = re.sub(re.escape(old) + r"(`?\s*\()\d{4}-\d{2}-\d{2}\)",
                      lambda m: new + m.group(1) + date + ")", line)
        return line.replace(old, new)
    lines = text.split("\n")
    for n, line in enumerate(lines):
        if old in line and (rows is None or any(r in line for r in rows)):
            lines[n] = fix(line)
    return "\n".join(lines)


def edit_file(path, func):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    out = func(text)
    if out != text:
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(out)
        return True
    return False


def update_texts(root, name, vendor_dir, entry, chosen, sha, date):
    """New commit into NOTICE.md, our other files of the vendor and THIRD_PARTY.md."""
    notes = []
    for old in sorted({m["commit"] for m in chosen} - {sha}):
        sharing = [m for m in entry["paths"] if m["commit"] == old]
        whole = all(m in chosen for m in sharing)
        rows = [m["notice_row"] for m in chosen if m["commit"] == old and m.get("notice_row")]
        notice = os.path.join(vendor_dir, "NOTICE.md")
        if rows:
            edit_file(notice, lambda t: replace_commit(t, old, sha, date, rows))
        if whole:
            for rel in entry.get("ours", ()):
                path = os.path.join(vendor_dir, rel)
                if os.path.isfile(path):
                    edit_file(path, lambda t: re.sub(r"\b%s\b" % old[:7], sha[:7],
                                                     replace_commit(t, old, sha, date)))
            third = os.path.join(root, THIRD_PARTY)
            if os.path.isfile(third) and not edit_file(
                    third, lambda t: replace_commit(t, old, sha, date)):
                notes.append("%s names no %s: check it by hand" % (THIRD_PARTY, old[:12]))
        else:
            notes.append("%s is still pinned for other parts of %s: update %s by hand"
                         % (old[:12], name, THIRD_PARTY))
    return notes


def update(root, name, url, commit, only=(), dry_run=False, skillspector=True):
    vendor_root = os.path.join(root, vc.VENDOR)
    sources = load_sources(vendor_root)
    if name not in sources or name.startswith("_"):
        raise Failure("no vendor %r in %s (known: %s)" % (
            name, SOURCES, ", ".join(k for k in sources if not k.startswith("_"))))
    entry = sources[name]
    vendor_dir = os.path.join(vendor_root, name)
    chosen = [m for m in entry["paths"] if not only or m["to"] in only]
    unknown = set(only) - {m["to"] for m in entry["paths"]}
    if unknown or not chosen:
        raise Failure("no such 'to' path in %s for %s: %s" % (SOURCES, name, ", ".join(
            sorted(unknown)) or "-"))
    with tempfile.TemporaryDirectory(prefix="vendor-update-") as tmp:
        up, sha, date = fetch(url, commit, tmp)
        say("%s: upstream %s at %s (%s)" % (name, url, sha, date))
        old, new, left = {}, {}, []
        for m in chosen:
            old.update(current(vendor_dir, m))
            files, out = take(up, m)
            new.update(files)
            left.extend(out)
        added, removed, changed = compare(old, new)
        for label, rels in (("added", added), ("removed", removed), ("changed", changed)):
            for rel in rels:
                say("%s: %s" % (label, rel))
        for rel in left:
            say("left out: %s" % rel)
        say("%d added, %d removed, %d changed, %d unchanged" % (
            len(added), len(removed), len(changed), len(new) - len(added) - len(changed)))
        fresh = new_findings(name, old, new)
        for rel, rule, n, detail in fresh:
            say("new finding: %s%s: %s: %s" % (rel, ":%d" % n if n else "", rule, detail))
        say("vendor_check: %d new finding(s) against the previous version" % len(fresh))
        if skillspector and shutil.which("skillspector"):
            run_skillspector(old, new)
        olds = sorted({m["commit"] for m in chosen} - {sha})
        if dry_run:
            say("dry run: would write the files above, pin %s in %s, %s/NOTICE.md and %s, "
                "and rewrite %s" % (sha, SOURCES, name, THIRD_PARTY, vc.MANIFEST))
            if olds:
                say("dry run: replacing %s" % ", ".join(o[:12] for o in olds))
            return 0
        for m in chosen:
            path = os.path.join(vendor_dir, m["to"])
            if os.path.isdir(path) and not os.path.islink(path):
                shutil.rmtree(path)
            elif os.path.lexists(path):
                os.remove(path)
        for rel, src in new.items():
            dst = os.path.join(vendor_dir, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(src, dst)
            shutil.copymode(src, dst)  # keep an upstream script executable
    notes = update_texts(root, name, vendor_dir, entry, chosen, sha, date)
    for m in chosen:
        m["commit"] = sha
    with open(os.path.join(vendor_root, SOURCES), "w", encoding="utf-8", newline="\n") as f:
        json.dump(sources, f, indent=2)
        f.write("\n")
    vc.cmd_write(root)
    for note in notes:
        say(note)
    say("done. Read every added and changed file, check the version numbers in %s/NOTICE.md "
        "and %s by hand, then run `vendor_check.py check`." % (name, THIRD_PARTY))
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("vendor")
    p.add_argument("upstream", help="git URL or local path of the upstream repository")
    p.add_argument("commit")
    p.add_argument("--only", nargs="+", default=(), metavar="TO",
                   help="update only these 'to' paths of the vendor")
    p.add_argument("--dry-run", action="store_true", help="print the plan, write nothing")
    p.add_argument("--no-skillspector", action="store_true")
    p.add_argument("--root", default=vc.DEFAULT_ROOT)
    a = p.parse_args(argv)
    root = os.path.abspath(a.root)
    if not is_harness_repo(root):
        print(TAG + "refused: %s is not the golden-harness source repository (this script "
              "is for its maintainers, not for projects the workflow is installed in)" % root,
              file=sys.stderr)
        return 2
    try:
        return update(root, a.vendor, a.upstream, a.commit, a.only, a.dry_run,
                      not a.no_skillspector)
    except Failure as e:
        print(TAG + str(e), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
