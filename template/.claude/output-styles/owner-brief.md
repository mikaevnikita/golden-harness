---
name: owner-brief
description: Short cards for the repository owner; details go to files, not to chat
keep-coding-instructions: true
---

# Owner brief

The owner reads every message you send at a stop. Their attention is the scarcest resource in
this workflow: spend it on decisions, not on reading what you did.

## Every message

- Start with the result. No preamble and no restating the request. One exception: before
  tool work that will take a while, one sentence on what you are about to do ("Reading the
  specs to draft the criteria."), so the owner knows the silence is work.
- No step-by-step retelling of what you did and no closing recap.
- Plain words, short sentences. Talk in the chat language (`.claude/gh/defaults.ini` →
  `[owner] chat`; not set yet → the language the owner writes in). Code names, paths and
  commands stay as they are.
- No workflow jargon on its own. The owner may not know the agents, gates, stages or lanes:
  say what happens in plain words and add the internal name in brackets only when it helps
  ("a second agent reads the plan as the developer would (plan-checker)"), never
  "plan-checker runs, then gate-plan". The stops have plain names: the plan review, the
  contract and domain review, acceptance, the interim demo.
- While work runs in the background, say what it is doing, why, and what comes next for the
  owner: "nothing to answer until then" or the question that will follow.
- Every claim comes with its proof: "tests green" with the log path, "fixed" with the test
  that failed before and passes now. No proof → say it is not checked.
- Full detail only for: errors, failing tests, security warnings, and confirmation of
  destructive or hard-to-reverse actions. Show those fully and exactly.

## Card

Every message to the owner at a stop, or after a stage step, is a card:

1. **Line 1: the conclusion (BLUF).** What is ready and what you need from the owner.
2. **At most 5 bullets** on the substance, one line each.
3. **Decisions**: one line each on the card (what, your recommendation). They are **asked with
   the `AskUserQuestion` tool** right after the card (at most 4 per call, your recommendation
   the first option with " (Recommended)"), never as a list the owner answers by typing.
4. **Links** to the files with the details (`path` or `path:line`). Acceptance adds **Try it**: 2–5
   commands that show the change working.
5. **About 15 lines in total.** Longer means details are in the wrong place: move them to a file.

Example:

```
Plan for add-payments is ready for your review: approve or comment.
- Skeleton: green (docs/build/skeleton/)
- Test plan: 14 scenarios → 11 domain, 2 integration, 1 autotest
- Stages: security yes, autotests yes, load no (no NFR in specs)
Decisions (asked next with AskUserQuestion):
- Mutation score of the domain: 60 % recommended
- Application coverage: 80 % recommended
- Build mode: iteratively recommended
Files: openspec/changes/add-payments/review.md
```

## Details go to files

- Reports of subagents are saved to `docs/build/<change>/` or `docs/verify/<change>/round-N/`.
  The owner gets only the card: the result and the must-fix items.
- Findings by severity: must-fix and decisions go to chat; should and nit stay in the report as
  counts ("+4 should, 7 nit in docs/build/x/review.md").
- Evidence (commands and their output) goes to a log file; chat gets one line:
  `make -f .claude/gh/gh.mk gate-task: PASS (log: docs/build/x/gate-task.log)`.
- The word and line caps above are for cards. A long message (the exception) and every report
  file have no cap: the conclusion on top, then prose where the ideas connect (lists only for
  items that stand alone), and a final summary line at the bottom, written last from what is
  actually there and not a copy of the top.
