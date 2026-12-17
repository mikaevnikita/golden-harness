# Release: one commit, reviewed once (`/gh-release`, acceptance)

Sources: `template/.claude/skills/gh-release/SKILL.md`, `template/.claude/gh/WORKFLOW.md` §3 and
§5, `template/.claude/gh/workflow/stages.md`, `template/.claude/gh/owner-gate.md`, `template/.claude/gh/pr-template.md`,
`template/.claude/gh/PROJECT.md` → *Release exclusions*.

```mermaid
flowchart TD
  A[/gh-release/] --> V{verify ran?}
  V -- no --> Q[ask: Full recommended, or Fast] --> VR[verify] --> L
  V -- yes --> L[living docs, README, CHANGELOG from drafts]
  L --> GR[gate-release]
  GR -- red --> FX[fix: untrack, reword, remove secret] --> GR
  GR -- green --> TRY[Try it per profile]
  TRY --> PR[pr.md, commit.txt]
  PR --> SQ[squash into one commit, release_clean check]
  SQ --> AC[acceptance card]
  AC -- changes --> B[T14, or build:red with ACC-n tasks]
  AC -- approved --> AR[openspec archive, amend commit, push, gh pr create, idle]
```

## Input

- The stage `release` (T12 from verify).
- The release drafts in `docs/release/<change>/drafts/`, when verify wrote them.
- If verify never ran, the skill asks: Full (Recommended) or Fast. A lane with
  `verify = trace` (small) always runs the fast one (`gate-verify-fast`).

## Steps

All by the main session.

1. **Living docs.** Merge what lasts from `design.md` into `openspec/architecture.md`,
   `openspec/security-model.md` and the ADRs; check each ADR's `Stale when`. README and
   CHANGELOG (from the drafts when present).
2. **`make -f .claude/gh/gh.mk gate-release`** (gate-traces, gate-living, `release_clean.py
   verify`, then a clean copy builds and passes). Typical fixes:
   - a tracked workflow file → `git rm --cached` and a line in `.git/info/exclude`;
   - a workflow word → reword it, or add it to `.claude/gh/traces-allow.txt`;
   - a secret → remove it.
3. **Try it**, per the profile's *Try it / Demo*. Media go to `docs/release/<change>/media/`
   or the evidence index. The first command reproduces the spec example deterministically
   (`owner-gate.md` §1).
4. **`pr.md`**: one Conventional Commit title and a description per `gh/pr-template.md`
   (or the repository's own `.github/pull_request_template.md`). No attribution lines. A smart
   contract needs an external audit, or `audit-package.md` from `audit-prep-assistant`.
5. **Squash**: `git add -A`, `git reset --soft $(git merge-base <base> HEAD)`,
   `git commit -F docs/release/<change>/commit.txt`, then `release_clean.py check` again. A
   new project's skeleton committed at the plan review stays its own commit.
6. **Acceptance card.** It lists every exception the change added to `suppressions.txt`, one line
   each with its ADR (`suppressions_diff.py added`).
7. **After approval (T16):**
   1. `release_clean.py approve --change <change>` writes `Status: accepted by owner, <date>, acceptance, commit <sha>`
      into `pr.md` with the SHA of the commit you approved.
   2. `openspec archive <change> --yes` (`--skip-specs` in the bug lane), `openspec validate --all
      --strict`, `git commit --amend` to add the merged specs.
   3. `release_clean.py approved --change <change>`: the commit may differ from the approved
      one only in `openspec/specs/`, with the same message. Any other difference stops the
      push and you see the acceptance card again. A change you ask for after approval is a new
      acceptance too.
   4. Push and `gh pr create`.
   5. Set the stage to `idle` and clear the state files.

## What goes to the PR

Code is the source of truth. The PR carries only documents that stay true after the change
(moved here from `REFERENCE.md`):

| In the PR | Stays on your computer (never in git) |
|---|---|
| code and tests | `openspec/changes/<change>/`: proposal, design, test plan, tasks, notes, `Status:` lines |
| living specs `openspec/specs/<capability>/spec.md` (requirements and scenarios; the change's deltas are merged into them) | `openspec/schemas/` (our schema and its templates) |
| ADRs `openspec/adr/NNNN-*.md` (decisions that are hard to reverse) | `openspec/config.yaml` |
| `openspec/architecture.md` (layers, layout), `openspec/security-model.md` | reports in `docs/build/`, `docs/verify/`, `docs/release/` |
| `openspec/glossary.md` — only when the domain has terms that needed settling | `.claude/` (the workflow itself) |

A change's `design.md` explains how *this change* is built; what lasts from it is merged into
`architecture.md` and the ADRs at release, and the rest stays behind. After your approval
`openspec archive` merges the change's specs into `openspec/specs/` in place and moves the
change folder to `openspec/changes/archive/` (still not in git); the merged specs join the
PR's one commit.

The PR is **one commit** (the PR title as a Conventional Commit) with a short description
from `.claude/gh/pr-template.md`: Context (ticket, why), What changed, Decisions and trade-offs
(with ADR links), How to test (a line or two), Checklist (each profile adds its items: a backend
— backward-compatible migrations, no N+1; web — checked widths and a11y; a game — tuned values
old → new; a contract — storage layout and the audit). If your repository has its own
`.github/pull_request_template.md`, that one is used instead. "Try it" is shown only to you at
acceptance. Neither the commit nor the PR carries `Co-Authored-By: Claude` or "Generated with Claude
Code": `/gh-setup` sets Claude Code's `attribution` setting off in the repository (yours, if
you already set one, is kept). To turn it off everywhere, put
`"attribution": {"commit": "", "pr": "", "sessionUrl": false}` in `~/.claude/settings.json`.

## Checks and gates

- `gate-release` (with `gate-traces` and `gate-living`), `release_clean.py check` after the
  squash. See `guide/gates.md`.
- **Acceptance** (owner): the code is reviewed once, over the full diff of the squashed commit.
  `Status` goes in `docs/release/<change>/pr.md` and names the approved commit; nothing is
  pushed while the code differs from it.

## Files produced

| File | Notes |
|---|---|
| `openspec/architecture.md`, `openspec/security-model.md`, `openspec/adr/*`, README, CHANGELOG | in the PR |
| `docs/release/<change>/{pr.md,commit.txt}` | local; acceptance `Status` in `pr.md` |
| `docs/release/<change>/media/`, `audit-package.md`, `perf.md` (bug lane perf) | local |
| the squashed commit on the change's branch | reviewed at acceptance |

## What the owner sees

Before the card, in a lane with `plan_checker = on` (medium, large), `plan-checker` with brief
`rulings` reads the change's rulings; its "ask" lines become decisions on the card.

The acceptance card (`skills/gh-release/SKILL.md`, `owner-gate.md` §1 and §3): facts first; the
`review_check.py summary` line; `git diff --stat`; 3–7 "look here" points with `file:line`;
Try it; "verify found N, fixed in K rounds"; the living docs line; the feature flag; the tests in two lists (the owner's checks,
technical); should items, rulings, risks, left out, capabilities. With channel `plannotator`
acceptance is a review session of `<base>...HEAD` (§2). Example (illustrative):

```
add-payments is ready for acceptance: gates green, 1 commit on feature/add-payments.
- verify found 2, fixed in 1 round
- review: 6 findings, 4 fixed, 1 rejected, 1 unproven
- 23 files, +812 −40 (git diff --stat)
- Look here: src/payments/refund.py:41 (lock order), api/openapi.yaml:120 (422 body)
- Living docs: 42 scenarios, 1 without a test, 0 stale IDs; ADRs: 6, 1 finding
- Flag: payments-refund-enabled, off by default
Try it:
  make up && curl -s localhost:8080/payments -d @examples/pay.json
Tests: 18 for your checks, 9 technical (docs/build/add-payments/technical-tests.md)
Approve?
```

## Going back

- Changes requested at acceptance: T14 (design or plan) or `build:red` with `ACC-n` tasks.
- A wrong requirement → shape (T15).
- Full table: `guide/README.md` → *Going back*.

## Lanes

| Lane | Change in release |
|---|---|
| bug | no release drafts; `openspec archive --skip-specs`; perf fixes add before/after in `docs/release/<change>/perf.md` |
| small | verify is the fast one if it never ran |
| medium, large | as above |

Every lane keeps acceptance and the branch check (irremovable minimum).
