# Profile smart-contract: Quality keys meaning

- `tests.scope`: `domain` = the core contracts; `all` = periphery and libraries too.
- `tests.coverage_domain`: line + branch of core contracts (`forge coverage`); 100 % is the
  norm.
- `tests.mutation`: mutation score of core contracts; recommend 80 or more.
- `tests.integration`: fork tests against real deployed protocols at a pinned block.
- `stages.security`: **always `yes`**: Slither plus `security-auditor` in the security step. The
  external audit is a separate release requirement (`release.md`), not this stage.
- `stages.autotests`: black-box scenario scripts through the ABI against a local node after
  running the real deploy script.
- `stages.load`: **gas budgets** per external function (`forge snapshot --check`).
- `process.tdd_cycle`: as in WORKFLOW.md.
