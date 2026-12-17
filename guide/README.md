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
**owner stops**, at most three per change. The **plan review** is the main one: one document,
`review.md`, over what is built, how, the tests and the tasks. The **contract and domain
review** comes only when chosen at the start. **Acceptance** is the last: you try the result
and review the code. Between them the main session briefs **subagents**, and **machine gates**
(`make` targets) decide whether a step is done. Fix rounds after verify run without a stop.
A **lane** (bug, small, medium,
large, chore) sets how much ceremony a change gets. Methods from Matt Pocock, Karpathy, Trail of Bits and OWASP
are used inside the stages; [borrowed.md](borrowed.md) lists each.

```mermaid
flowchart LR
  I[init] --> ID[idle]
  ID -->|/gh-shape: lane and setup| S[shape: interview]
  S -->|machine checks| D[design]
  D --> SK[design:skeleton] --> DP[design:plan]
  D --> DP
  DP -->|plan review| B[build: scaffold, red, green, merge, review, e2e]
  DP -.contract and domain review, if chosen.-> B
  B --> V[verify]
  V -->|PASS| R[release] -->|acceptance| ID
  V -->|findings: up to 2 fix rounds| B
  ID -->|/gh-fix: short plan review| B
  ID -->|/gh-chore: guard, no plan review| B
  B -.chore: no verify.-> R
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
  [fix (bug lane and fix rounds)](stages/fix.md) ·
  [chore lane](stages/chore.md) ·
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

From `template/.claude/gh/lanes.ini`. A lane is described by its stops and its size in tasks:

| Lane | Size | Owner stops | Steps | Build mode | Starts with |
|---|---|---|---|---|---|
| bug | one fix, 1-2 tasks | plan review (short), acceptance | `/gh-fix`: red-green (or a sealed guard for a refactor), gate-task, review, verify | iteratively | no autotests, no load; no plan-checker |
| small | 1-3 tasks | plan review, acceptance | shape, design, build, fast verify (`gate-verify-fast`) | at-once | mutation 0; no security, autotests, load; no plan-checker |
| medium | 3-8 tasks | plan review, acceptance | full cycle, waves when tasks do not overlap | waves | the project defaults |
| large | 8 or more tasks, several waves | plan review, acceptance, interim demo (not an approval) | full cycle | waves | security, autotests and load yes |
| chore | 1-3 tasks | acceptance | `/gh-chore`: the existing tests, build and lint green before the change (sealed guard), gate-task, review; no specs, design, RED or verify | iteratively | mutation 0; no security, autotests, load; no plan-checker |

Any lane can add the contract and domain review: the start screen asks, and recommends it
when the change adds or changes a public API or business rules about money or access. The
start screen also lists the checks the lane turns on (security, UI tests through the
browser, API autotests, load, mutation, parallel build), each with a recommendation; you
toggle them and may save the choice as your own lane (`gh_quality.py lane define`).

No lane can drop the minimum: the plan review, acceptance, RED → GREEN (a refactor keeps its
guard tests green instead), gate-task, one review pass and the branch check (hard-coded in
`gh_quality.py`). The chore lane keeps its own minimum: acceptance, the guard (the existing
checks green before the change, the tests unchanged), gate-task, one review pass and the
branch check. Older changes that name lanes S, Q, M or L still read as bug, small, medium
and large.

## Going back

Moved from `REFERENCE.md`:

| Transition | When | How |
|---|---|---|
| T13 | verify found problems | `/gh-fix [IDs]` → triage → fix plan → `FIX-n` tasks through build → verify again; no stop, at most 2 rounds; you are asked only when a fix would change something you approved or 2 rounds did not fix it |
| T14 | an interface, the DB schema or the contract must change during build | the agent asks; you agree → `/gh-design`, the plan review again for the changed part only |
| T14 | only the test plan, the work plan, a stage, a threshold or the TDD cycle must change | → `/gh-design` part 2, the plan review again for the changed part only |
| T15 | a requirement is wrong or ambiguous | `/gh-shape` on the same change; the changed criteria and specs show in the next plan review |
| T17 | drop the change | `/gh-status cancel` |

The full table of transitions is in `template/.claude/gh/WORKFLOW.md` §4.

## Keeping the guide true

A change to the workflow's behaviour updates this folder in the same pull request
(`CONTRIBUTING.md`). CI runs `tools/vendor_usage.py`, which fails when a vendored unit is not
listed in [borrowed.md](borrowed.md).
