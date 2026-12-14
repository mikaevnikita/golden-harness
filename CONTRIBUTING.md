# Contributing to golden-harness

Thanks for helping. Bug reports, ideas, new profiles and rule packs are all welcome.

## Where things are

- `template/` is what `/gh-setup` copies into a repository: the rules (`.claude/gh/WORKFLOW.md`),
  profiles, rule packs, skills, agents, hooks and scripts.
- `skills/gh-setup/` and `bin/golden-harness` are installed once per machine by `install.sh`.
- `template/.claude/gh/vendor/` holds third-party skills. Never edit them in place: re-vendor
  from upstream and update the commit in their `NOTICE.md`. After re-vendoring, read the new
  files, then refresh the manifest of their sha256 sums and check it from the repository root:

  ```bash
  python3 template/.claude/gh/scripts/vendor_check.py write
  python3 template/.claude/gh/scripts/vendor_check.py check
  ```

  CI runs `check`: it fails when a vendored file was added, removed or changed without
  `MANIFEST.sha256`, and when vendored files or our own agents and skills hold invisible or bidi
  Unicode, a download piped into a shell, a long base64 run, a `.mcp.json` or `hooks.json`
  file, or a symbolic link. A match that is fine goes into `ALLOW` in the script, with its
  reason.

## Trying a change

1. Clone the repository and start Claude Code in a test repository with
   `GOLDEN_HARNESS_DIR=<your clone>` set, then run `/gh-setup` (or `/gh-setup update`).
2. Run the workflow's own tests from `template/`:

   ```bash
   make -f .claude/gh/gh.mk gh-selftest
   ```

   They use only Python 3.9+ and the standard library. They must never touch your real
   `~/.claude`; CI runs them with a throwaway `HOME`.
   They include `harness_lint.py`, a static check of the template itself: agent and skill
   frontmatter, `gh-*` skills at most 500 lines, every `.claude/...`, `openspec/...` and
   `vendor/...` path the documents name exists, every script that `settings.json` and
   `gh.mk` run exists, every agent named has a file and every file is named, and the rule
   packs keep their four sections. A file the workflow writes only while it runs goes to
   `RUNTIME` in the script.
3. After changing the schema in `template/openspec/schemas/tdd-clean/`, run
   `openspec schema validate tdd-clean`.
4. Before a major release, or after changing an agent's prompt or the default models, run the
   behaviour evals by hand (paid, on your own Claude login): see `evals/README.md`.

## Pull requests

- One topic per PR, with a short description of what changed and why.
- New behaviour of a hook or a script comes with a test next to it (`test_*.py`).
- A new rule pack follows `template/.claude/gh/rules/README.md`: the four sections *Rules*,
  *Required tests* (`RT:` IDs), *Tooling*, *Review checklist*.
- Keep the docs in plain English: short sentences, no marketing words.
- Commits follow [Conventional Commits](https://www.conventionalcommits.org/).

## Licence

By contributing you agree that your contribution is licensed under the project's
[LICENSE](LICENSE).
