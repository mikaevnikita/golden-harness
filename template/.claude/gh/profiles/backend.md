# Profile: backend

An HTTP service over a relational database, run as several instances behind a load balancer.
This profile holds what the workflow did before profiles existed. A pure backend repository
has one component with this profile and works exactly as before.

## When
- The component serves an API (REST/JSON over HTTP; gRPC or GraphQL with the same rules for
  their own contract file) to other services, a web or mobile client, or the public.
- It owns data in a database and changes it in transactions.
- Background work belongs to a `worker` component when it runs as its own process. A few
  in-process jobs may stay here with `.claude/gh/rules/backend/queues-workers.md`.

## Architecture
Dependencies point inwards only: `interface → application → domain`; `infrastructure`
implements ports declared inside.

| Layer | Contains | May import |
|---|---|---|
| `domain` | entities, value objects, domain errors, pure rules | stdlib only |
| `application` | use cases, ports (repository / unit-of-work interfaces), DTOs | `domain` |
| `infrastructure` | DB repositories, unit of work, migrations, config | inner layers, approved libs |
| `interface` | HTTP handlers, request/response schemas from the contract, error mapping | `application`, approved libs |

API first (WORKFLOW.md rule 7): `api/openapi.yaml` is written and approved in design before
endpoint code. Pinned runtime: the service and tests run in Docker on the pinned version.

## Stack slices
Round 1 is language and runtime. Then, in this order (skip what the service does not need and
say why; a slice the framework already settles is shown, not asked):
1. HTTP framework and the application server (workers, sync or async);
2. concurrency: the runtime's executors or async, the number of workers, the DB connection
   pool (the driver's pool, or an external pooler such as PgBouncer);
3. database and its driver;
4. data access: ORM / query builder / plain SQL through the driver;
5. migrations tool;
6. request validation and serialisation;
7. configuration and secrets;
8. logging — structured, the library;
9. metrics — Prometheus client / OpenTelemetry / none;
10. tracing — OpenTelemetry / none;
11. test runner, fixtures, the real database in tests (Testcontainers / Docker Compose);
12. contract: the linter of `api/openapi.yaml` and the contract-test tool;
13. lint and format; 14. type checking; 15. architecture checks; 16. dependency audit;
17. container: the base image, Docker Compose for local runs;
18. feature flags — none / flags in configuration / OpenFeature with a provider
   (flagd, Unleash, GrowthBook, LaunchDarkly…): what the project uses to turn a
   behaviour on and off without a deploy. "None" is a valid answer: then every change
   ships its behaviour on.

Slices 8–10 follow what shape settled about observability (requirements in the specs or
lines under `## Not needed` in the proposal).

## Shape additions
In the second pass (non-functional requirements), propose values for:
- request size limits and validation policy for unknown fields;
- expected load: requests per second, concurrent users, data volume (perf requirements);
- latency targets (p95/p99) when the specs need them;
- what happens when two requests change the same thing at once (a business answer per
  requirement);
- duplicates: the same request sent twice (idempotency as behaviour).

## Design topics
Design part 1, topic 4 (profile topics), after stack, domain model and interfaces:
- **Database schema** — an ER diagram (mermaid `erDiagram`) and the DDL of the migrations:
   tables, keys, constraints (`CHECK`, `UNIQUE`, `FOREIGN KEY`), indexes.
- **Why this schema** — right after the diagram, in `design.md` → *Data model rationale*:
  - **Why this shape**: for each table and each non-obvious column, key, constraint or index,
    the scenario, invariant (`INV-n`) or query that needs it. A table nothing needs is removed.
  - **Alternatives**: for every real schema choice (e.g. a balance column vs. a ledger of
    entries summed on read; one table with a type column vs. a table per type; normalised
    tables vs. a JSON column; surrogate vs. natural keys; soft delete vs. a history table; an
    enum type vs. a lookup table; a status column vs. a state history table), at least two
    options in a table: option, pros, cons, verdict. Pros and cons name concrete effects
    (consistency, query cost, locking, migrations later, reporting, audit), not "simpler" or
    "flexible".
  - **What would change the choice**: one line per choice (e.g. "above ~10 M rows a month:
    partition by month").
  - A choice that is hard to reverse (keys, how money and history are stored) also gets an
    ADR; the rationale links it. Obvious columns need no alternatives.
- **Transactions and concurrency** — what one transaction covers, the lock order, what holds
   when two requests change the same rows (`.claude/gh/rules/backend/db-concurrency.md` when enabled).
   When the change writes rows other requests write too, `design.md` → `## Concurrency` has
   one table row per business operation: the rows it locks and in what order (table, key,
   `ORDER BY`), the **implicit locks** it takes as well (a foreign-key insert or update locks
   the parent row `FOR KEY SHARE`; a unique index makes a second insert of the same key wait;
   a trigger or cascade touches other tables), the isolation level, and what a concurrent
   operation on the same rows sees. Then check every **pair** of operations: both take their
   locks, explicit and implicit, in one global order, or the pair can deadlock and the design
   changes (lock the parent first, one statement for all rows, drop the FK lock with a
   different write order). The table goes into the plan review as one line per operation. Plan the
   `RT:backend/db-concurrency/no-deadlock` and `parallel-invariants` tests for the **first
   task** that writes shared rows (a spike: they run against the real database before the
   rest is built, so a wrong lock order is found early, not at verify).
- **Contract `api/openapi.yaml` (API first)** — design is the only stage that changes it, and
   it is written before any endpoint code: every operation, request and response schema, every
   error status with its body, examples. `make -f .claude/gh/gh.mk gate-contract` validates and lints it
   (before the skeleton exists, validate it with the approved linter directly).

The plan review adds: the ER diagram with one line per schema choice (chosen option, the main
rejected alternative and why), and the endpoint list (method, path, success and error
statuses).

## Test levels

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

## Quality keys meaning
- `tests.scope`, `tests.coverage_*`, `tests.mutation`, `process.tdd_cycle`: as in WORKFLOW.md.
- `tests.integration`: adapters (database, queues, HTTP clients) against the real dependency
  in Docker; yes when there is a database.
- `stages.security`: the security review in build; yes for money, auth, personal data, input
  from outside.
- `stages.autotests`: black-box tests of the running service through its HTTP API
  (`autotest-writer`, `BASE_URL`, read-only DB URL).
- `stages.load`: load tests against several instances behind a load balancer, with invariant
  checks afterwards; yes only when a perf requirement has numbers.

## Observability
`.claude/gh/rules/common/observability.md`: structured logs with a request id per HTTP request, RED
metrics per endpoint, a span per request and per DB call, `GET /health` and `GET /ready`
(the database reachable).

## Security
`.claude/gh/rules/common/security-baseline.md` plus `.claude/gh/rules/backend/http-api.md`. Trust boundary: every
HTTP request. Threats to name in the model: injection (SQL, header), broken object-level
authorisation (one user's id in another's request), mass assignment, missing rate limits,
SSRF in outgoing calls.

## Try it / Demo
- Demo lines: an HTTP request and its visible result (`POST /refunds for a paid order → 201,
  the balance goes back up by the amount`).
- "Try it" at acceptance: start command (`docker compose up`) and 1–3 `curl` requests with the
  expected answers, from `.claude/gh/PROJECT.md` → *Commands* → local start and example request.

## Release
Container image built from the pinned base. Migrations run before the new version takes
traffic and are backward compatible with the previous version (expand → migrate → contract
in separate deploys; the steps: `.claude/gh/rules/backend/schema-migrations.md`). Rollout through the flag (`design.md` → `## Rollout and feature flags`).

## PR checklist

Added to the *Checklist* of the PR description (`.claude/gh/pr-template.md`), each only when it
applies and is true:
- Migrations are backward compatible (the old version runs on the new schema), destructive steps
  ship alone and last, and the rollback is tested.
- No N+1 queries on the changed paths.
- `api/openapi.yaml` and config examples updated; new environment variables named in *What changed*.

## Waves

Hints for build mode waves, for `skeleton-builder` (or adoption) and `planner`: examples of what to look for in this repository, not a list to follow.

- Foundation task: shared table migrations, the router and dependency wiring, middleware,
  logging and metrics setup, flag registration, the generated API client, shared types.
- Merge configuration: a lock file (`uv.lock`, `go.sum`, `package-lock.json`) gets
  `gh-regen=<target>` with a target that rebuilds it; an append-only list such as a route
  table or a migrations index may get `merge=union` when its order does not matter.
- Migration numbers taken by two tasks keep both, in task order.

## Default rule packs
`common/observability`, `common/feature-flags`, `common/security-baseline`,
`backend/http-api`, `backend/db-concurrency`, `backend/schema-migrations`. Add `common/external-integrations` when it calls
third parties, `backend/queues-workers` when it publishes or consumes messages,
`domain/fintech/money-ledger` when it moves money, the `llm-app/` packs when it calls a large
language model.
