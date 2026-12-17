# Profile backend: Test levels

| Layer / level | Tested by | Threshold |
|---|---|---|
| infrastructure | integration tests on the real database in Docker | when `tests.integration = yes`; per test plan |
| interface | contract tests against `api/openapi.yaml` | per test plan |
| system | black-box autotests against the running service | when `stages.autotests = yes` |
| load | scenarios on a production-like topology + invariants | when `stages.load = yes`; numbers from the perf requirements |
| property (optional) | invariants of domain code checked on generated inputs, with the stack's property library (e.g. Hypothesis, fast-check, jqwik, rapid); a new library needs the owner's approval | per test plan, when a spec states an invariant |

Tools per ecosystem (choose in stack slice 11/12, or in part 2 for stages):
- Python: pytest, Testcontainers / Docker Compose, Schemathesis; autotests pytest + httpx;
  load Locust or k6.
- Go: `go test`, testcontainers-go, kin-openapi validation; load k6 or vegeta.
- Node/TypeScript: Vitest or Jest, Testcontainers, Schemathesis or openapi-response-validator;
  load k6 or Artillery.
- JVM: JUnit 5, Testcontainers, RestAssured + swagger-request-validator; load Gatling or k6.
- Ruby: RSpec or Minitest, Testcontainers or Docker Compose, committee (OpenAPI validation);
  load k6.
- .NET: xUnit or NUnit, Testcontainers for .NET, `WebApplicationFactory` for in-process API
  tests, Schemathesis for the contract; load k6 or NBomber.
- PHP: PHPUnit or Pest, Docker Compose, league/openapi-psr7-validator; load k6.
- Rust: `cargo test` (or nextest), testcontainers-rs, Schemathesis; load k6 or Goose.

Mandatory groups: input parsing/validation edge cases; contract conformance; DB behaviour
(constraints, transactions, locks) against the real database.
