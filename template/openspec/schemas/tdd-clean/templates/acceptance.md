<!-- Acceptance criteria in plain words, for the person who approves the change (G1).
10–20 criteria, grouped by what the user does. Each criterion: one line and an example with
real values. Under it, the checks in plain words — the normal case, the edge cases, the errors.
[x] = mandatory: a planned test proves it (gate-plan); [ ] = left to the builder. The agent
proposes the marks; the owner changes them at G1. Each spec scenario names its criterion
(`Criterion: AC-n`); every criterion has at least one scenario (trace_check.py criteria). -->

## <What the user does, e.g. Pay an invoice>

- **AC-1** <one line: what the user gets>. Example: <input> → <result>.
  - [x] AC-1.1 <normal case>
  - [x] AC-1.2 <edge case>
  - [ ] AC-1.3 <error: what the user sees, what stays unchanged>
  - <N> more technical checks for coverage, no decision needed.

## Status
<!-- accepted by owner, <date>, G1 -->
