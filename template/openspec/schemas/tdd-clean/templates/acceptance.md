<!-- Acceptance criteria in plain words, for the person who approves the change at the plan review.
Criteria grouped by what the user does (no limit; many usually mean the change should be split). Each criterion: one line and an example with
real values. Under it, the checks in plain words — the normal case, the edge cases, the errors.
[x] = mandatory: a planned test proves it (gate-plan); [ ] = left to the builder. The agent
proposes the marks; the owner changes them at the plan review. Each spec scenario names its criterion
(`Criterion: AC-n`); every criterion has at least one scenario (trace_check.py criteria). -->

## <What the user does, e.g. Pay an invoice>

- **AC-1** <one line: what the user gets>. Example: <input> → <result>.
  - [x] AC-1.1 <normal case>
  - [x] AC-1.2 <edge case>
  - [ ] AC-1.3 <error: what the user sees, what stays unchanged>
  - <N> more technical checks for coverage, no decision needed.

## Out of scope
<!-- What this change deliberately does not do, one line each, so the owner sees the edge of
the change (e.g. "- Paying in a second currency: a later change"). Write `- none` when
nothing near the change is left out. Required (trace_check.py criteria). -->

- <what is left out>: <why, or where it goes>

## Assumed for you
<!-- Only when the agent decided something without asking (the owner said "enough questions,
decide the rest yourself", or "you decide"); otherwise delete this section. One line each:
- <the assumption, in behaviour words> — <why: the task, the domain, what is typical>
Each one is also a criterion or scenario above; the plan review lists them under
"Decided for you", where the owner can overturn any of them. -->
