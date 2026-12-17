# Profile worker: Test levels

| Level | Tested by | Threshold |
|---|---|---|
| unit | handlers and domain rules with fake ports | `tests.coverage_domain`, `tests.mutation` |
| integration | consumers, outbox, repositories against the real database and broker in Docker | when `tests.integration = yes` |
| contract | message schemas: producer output validated against the schema, consumer accepts every supported version; provider sandbox contract tests | per test plan |
| system | the worker running in Docker, fed messages or ticks, results checked in the database or outbox | when `stages.autotests = yes`; scenario IDs apply |
| load | throughput and lag at the target volume with invariants afterwards | when `stages.load = yes` |
| property (optional) | invariants of domain code checked on generated inputs, with the stack's property library (e.g. Hypothesis, fast-check, jqwik, rapid); a new library needs the owner's approval | per test plan, when a spec states an invariant |
