# gh-design: the contract and domain review

Read by `/gh-design` after the plan review, only when the start screen chose it.

When `python3 -I .claude/gh/scripts/gh_quality.py get review.contract --change <name>` prints
`yes` (the start screen's choice; recommended when the change adds or changes a public API, or
business rules with money or access), run `python3 -I .claude/gh/scripts/gh_phase.py set
design --reason "contract and domain review"`. One agent finishes only the contract files in
`api/` (they pass `gate-contract`) and the domain model in `design.md`, and puts both in plain
words, with the files linked, into `openspec/changes/<name>/contract-review.md`. The owner
approves it or comments; comments are applied once, the same way. On approval,
`printf 'design:plan\n' > .claude/phase` and add `Status: accepted by owner, <date>, contract
review` to `## Status` of `plan.md`. Its edits left review.md older than `design.md` and
`plan.md`: assemble review.md again from the sources (it still holds no contract or domain
model section) and rerun gate-plan. The contract is written before any code on either side
(rule 7).

