# Contributing to golden-harness

Thanks for helping. Bug reports, ideas, new profiles and rule packs are all welcome.

## Where things are

- `template/` is what `/gh-setup` copies into a repository: the rules (`.claude/gh/WORKFLOW.md`, always
  loaded, and `.claude/gh/workflow/`, read on demand), profiles, rule packs, skills, agents, hooks and scripts.
- `skills/gh-setup/` and `bin/golden-harness` are installed once per machine by `install.sh`.
- `tools/` holds scripts for maintainers only, never installed: `vendor_update.py`,
  `vendor_check.py`, `harness_lint.py`, with their tests.
- `template/.claude/gh/vendor/` holds third-party skills. Never edit them in place: re-vendor
  them from upstream (below).

## Re-vendoring a third-party skill

`template/.claude/gh/vendor/SOURCES.json` records, per vendor folder, the upstream, the paths
it takes (`from` upstream, `to` in the folder, excluded globs) and the pinned commit of each.
`vendor_update.py` does the update. It is for this repository only and refuses to run in a
project the workflow is installed in. From the repository root:

```bash
# see what would change, write nothing
python3 tools/vendor_update.py mattpocock https://github.com/mattpocock/skills <commit> --dry-run
# do it
python3 tools/vendor_update.py mattpocock https://github.com/mattpocock/skills <commit>
```

1. It fetches the upstream at `<commit>` into a temporary folder (a URL or a local clone).
2. It prints the added, removed and changed files, and what was left out (excluded files,
   symbolic links).
3. It scans the old and the new copy with `vendor_check.py` and prints only the findings that
   are new. When `skillspector` is on your `PATH`, it also runs `skillspector scan --no-llm` on
   each skill folder, old and new, and prints its new findings. SkillSpector is never required.
4. Without `--dry-run` it writes the files, puts the new commit in `SOURCES.json`, in the
   vendor's `NOTICE.md` and in `template/.claude/THIRD_PARTY.md`, and rewrites
   `MANIFEST.sha256`.

A vendor pinned at more than one commit (Trail of Bits) is updated part by part:
`--only plugins/sharp-edges plugins/fp-check`. Then:

- read every added and changed file in full; a new finding is either fixed upstream, left out
  with an `exclude` glob, or, when it is fine, added to `ALLOW` in `vendor_check.py` with its
  reason;
- check by hand what the script does not know: version numbers in `NOTICE.md` and
  `THIRD_PARTY.md`, and the "how the workflow uses it" notes;
- run `python3 tools/vendor_check.py check`.

A new vendor folder, or a new path in one, is added to `SOURCES.json` by hand first. CI runs
`vendor_check.py check`: it fails when a vendored file was added, removed or changed without
`MANIFEST.sha256` (`vendor_check.py write` refreshes it), and when vendored files or our own
agents and skills hold invisible or bidi Unicode, a download piped into a shell, a long base64
run, a `.mcp.json` or `hooks.json` file, or a symbolic link.

## Trying a change

1. Clone the repository and start Claude Code in a test repository with
   `GOLDEN_HARNESS_DIR=<your clone>` set, then run `/gh-setup` (or `/gh-setup update`).
2. Run the workflow's own tests from `template/`:

   ```bash
   make -f .claude/gh/gh.mk gh-selftest
   ```

   They use only Python 3.9+ and the standard library. They must never touch your real
   `~/.claude`; CI runs them with a throwaway `HOME`.
   Then the maintainers' tools from the repository root:

   ```bash
   python3 -I -m unittest discover -s tools -p 'test_*.py'
   ```

   They include `harness_lint.py`, a static check of the template itself: agent and skill
   frontmatter, `gh-*` skills at most 500 lines, every `.claude/...`, `openspec/...` and
   `vendor/...` path the documents name exists, every script that `settings.json` and
   `gh.mk` run exists, every agent named has a file and every file is named, and the rule
   packs keep their four sections. A file the workflow writes only while it runs goes to
   `RUNTIME` in `tools/harness_lint.py`.
3. After changing the schema in `template/openspec/schemas/tdd-clean/`, run
   `openspec schema validate tdd-clean`.
4. Before a major release, or after changing an agent's prompt or the default models, run the
   behaviour evals by hand (paid, on your own Claude login): see `evals/README.md`.

## Pull requests

- One topic per PR, with a short description of what changed and why.
- New behaviour of a hook or a script comes with a test next to it (`test_*.py`).
- A new rule pack follows `template/.claude/gh/rules/README.md`: the four sections *Rules*,
  *Required tests* (`RT:` IDs), *Tooling*, *Review checklist*.
- A change to the workflow's behaviour (a stage, an agent, a gate, a guard, a vendored method)
  updates [`guide/`](guide/README.md) in the same PR. A new or re-vendored unit must be used by a
  template file or explained in `ALLOW` of `tools/vendor_usage.py`, and listed in
  `guide/borrowed.md`; CI runs `python3 tools/vendor_usage.py`.
- Keep the docs in plain English: short sentences, no marketing words.
- Commits follow [Conventional Commits](https://www.conventionalcommits.org/).

## Licence

By contributing you agree that your contribution is licensed under the project's
[LICENSE](LICENSE).
