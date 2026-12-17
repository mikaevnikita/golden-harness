# How it works

This folder explains how the golden-harness workflow runs, stage by stage. It is written from
the template files (`template/.claude/`), and each page names the files it comes from. When
the guide and a template file disagree, the template file is right: please report it.

## How it all fits

A piece of work is one **change** (an OpenSpec change) on its own branch. It goes through
fixed stages: **shape** (what and why), **design** (how it is built, and the plan), **build**
(code by TDD, review, security, end-to-end tests), **verify** (is it what was accepted?) and
**release** (one commit, reviewed once). The stage is one word in `.claude/phase`; a path
guard lets each stage and each agent write only its own files. The owner approves at a few
**owner gates**: G1 (acceptance criteria), G2 (design and plan), G3 (a fix plan, only on
verify findings), G4 (the code). Between them the main session briefs **subagents**, and
**machine gates** (`make` targets) decide whether a step is done. A **lane** (S, Q, M, L) sets
how much ceremony a change gets. Methods from Matt Pocock, Karpathy, Trail of Bits and OWASP
are used inside the stages; [borrowed.md](borrowed.md) lists each.

```mermaid
flowchart LR
  I[init] --> ID[idle]
  ID -->|/gh-shape| S[shape] -->|G1| D[design]
  D --> SK[design:skeleton] --> DP[design:plan]
  D --> DP
  DP -->|G2| B[build: scaffold, red, green, review, e2e]
  B --> V[verify]
  V -->|PASS| R[release] -->|G4| ID
  V -->|findings, G3| B
  ID -->|/gh-fix, G2s| B
  B -.T14.-> D
  B -.T15.-> S
```

## Pages

- Stages:
  [shape](stages/shape.md) ·
  [design](stages/design.md) ·
  [build](stages/build.md) ·
  [verify](stages/verify.md) ·
  [release](stages/release.md) ·
  [fix (lane S and fix rounds)](stages/fix.md) ·
  [explain, tour, status, remove](stages/other-commands.md)
- [agents.md](agents.md): the 15 subagents, what each reads and writes, and their model and
  window keys.
- [gates.md](gates.md): every machine gate, its typical red causes and what to do.
- [guardrails.md](guardrails.md): the path guard, sealed tests, the done gate, traceability,
  a clean PR.
- [borrowed.md](borrowed.md): every vendored or adopted method, where it is used, and its
  licence.

Reference for install, commands and settings: [REFERENCE.md](../REFERENCE.md). The rules
themselves: `template/.claude/gh/WORKFLOW.md`.

## Lanes at a glance

From `template/.claude/gh/lanes.ini`:

| Lane | Steps | Build mode | Starts with | Time |
|---|---|---|---|---|
| S | G2s, red-green, gate-task, review, verify, G4, branch check | iteratively | no autotests, no load | 1–3 hours |
| Q | shape (1 round, ≤ 8 scenarios), G1, design, G2, build, verify = trace, G4 | at-once | mutation 0; no security, autotests, load; no builder check | about 1 hour |
| M | full cycle | iteratively | the project defaults | half a day to a day |
| L | full cycle with checkpoint C1 | waves | security, autotests and load yes | several days |

No lane can drop the minimum: G1 (G2s in lane S), G4, RED → GREEN, gate-task, one review pass
and the branch check (hard-coded in `gh_quality.py`).

## Going back

Moved from `REFERENCE.md`:

| Transition | When | How |
|---|---|---|
| T13 | verify found problems | `/gh-fix [IDs]` → triage → fix plan (G3) → `FIX-n` tasks through build → verify again |
| T14 | an interface, the DB schema or the contract must change during build | the agent asks; you agree → `/gh-design`, G2 again for the changed part only |
| T14 | only the test plan, the work plan, a stage, a threshold or the TDD cycle must change | → `/gh-design` part 2, G2 again for the changed part only |
| T15 | a requirement is wrong or ambiguous | `/gh-shape` on the same change, G1 again for the changed criteria and specs |
| T17 | drop the change | `/gh-status cancel` |

The full table of transitions is in `template/.claude/gh/WORKFLOW.md` §4.

## Keeping the guide true

A change to the workflow's behaviour updates this folder in the same pull request
(`CONTRIBUTING.md`). CI runs `tools/vendor_usage.py`, which fails when a vendored unit is not
listed in [borrowed.md](borrowed.md).
