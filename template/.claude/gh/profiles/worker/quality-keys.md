# Profile worker: Quality keys meaning

- `tests.scope`, `tests.coverage_*`, `tests.mutation`, `process.tdd_cycle`: as in WORKFLOW.md.
- `tests.integration`: the real database and broker in Docker.
- `stages.security`: the security step; yes when it moves money, handles personal data or calls
  providers with credentials.
- `stages.autotests`: **black-box**: start the worker in Docker, publish messages or advance
  the clock, check the visible results (database rows through a read-only connection,
  published messages, provider sandbox calls).
- `stages.load`: throughput (messages or rows per second) and lag at the target volume,
  several worker instances, invariants checked after the run.
