# ADR format: our additions

The base format is the vendored
`.claude/gh/vendor/mattpocock/plugins/mattpocock/skills/domain-modeling/ADR-FORMAT.md`
(title and 1–3 sentences, optional sections, when to write one). It is not edited; this file
adds three state lines and overrides what to do when a decision changes. ADRs live in
`openspec/adr/NNNN-slug.md`.

## Template for a new ADR

```md
# {Short title of the decision}

Status: accepted
Covers: `services/api/src/ledger/`, `migrations/*`
Stale when: {one line: what would make this decision wrong}

{1-3 sentences: what's the context, what did we decide, and why.}
```

- **Status** — one of `proposed` (still open), `accepted`, `deprecated` (no longer applies,
  nothing replaces it), `superseded by ADR-NNNN` (another ADR replaces it).
- **Covers** — the code the decision is about: files, folders or globs from the repository
  root, comma-separated; a component by its folder. `Covers: none` when the decision has no
  code of its own (a constraint, a scope "no").
- **Stale when** — optional, one line: the event that makes the decision wrong ("we need
  writes in more than one region", "the partner API allows more than 10 requests a second").

## When a decision changes

Unlike the base format, we keep the old ADR: write the new one, and set the old one's
`Status: superseded by ADR-NNNN` (the new number). An ADR whose reason is gone and that nothing
replaces gets `Status: deprecated`.

## Old ADRs

ADRs written before these lines (no `Status:` line) stay as they are; nobody migrates them.
Add the lines when you next change such an ADR anyway.

## The check

`make -f .claude/gh/gh.mk gate-living` (inside `gate-release`) runs
`.claude/gh/scripts/adr_check.py`: for every ADR with a `Status:` line it warns about an
unknown status, a `superseded` without the number of an existing ADR, an `accepted` ADR with
no `Covers:` line, and a `Covers:` path that no longer exists. Warnings only; `STRICT=1` makes
them fail.
