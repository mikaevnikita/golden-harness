# Profile backend: Quality keys meaning

- `tests.scope`, `tests.coverage_*`, `tests.mutation`, `process.tdd_cycle`: as in WORKFLOW.md.
- `tests.integration`: adapters (database, queues, HTTP clients) against the real dependency
  in Docker; yes when there is a database.
- `stages.security`: the security review in build; yes for money, auth, personal data, input
  from outside.
- `stages.autotests`: black-box tests of the running service through its HTTP API
  (`autotest-writer`, `BASE_URL`, read-only DB URL).
- `stages.load`: load tests against several instances behind a load balancer, with invariant
  checks afterwards; yes only when a perf requirement has numbers.
