# Profile: worker

A process without a user-facing API that does work in the background: consumes queues, runs
schedules, processes batches. Examples: payment reconciliation against provider statements,
payout runs, chain indexers, report generation, outbox relays.

## When
- The component runs as its own process (or a job in a scheduler) and is triggered by
  messages, time or a backlog, not by user requests.
- It may expose a small admin or health HTTP endpoint. A full API means it is a `backend`.
- It usually shares the database and domain code with a `backend` component. Shared code lives
  in one place with one owner component, and the other imports it.

## Architecture
The same layers as `backend.md`, with the entry points changed:

| Layer | Contains | May import |
|---|---|---|
| `domain` | entities, value objects, domain errors, pure rules | stdlib only |
| `application` | job and message handlers as use cases, ports (repositories, unit of work, publisher, clock, external providers) | `domain` |
| `infrastructure` | DB repositories, outbox, queue consumers and producers, provider adapters, migrations, config | inner layers, approved libs |
| `entrypoints` | the consumer loop, scheduler registration, batch CLI, health endpoint; map a message or tick to a use case | `application`, approved libs |

A message schema (JSON Schema, Avro, Protobuf, or AsyncAPI in `api/asyncapi.yaml`) is the
contract for messages, decided in design like `api/openapi.yaml` and kept under `api/` (e.g.
`api/events/*.json`, `api/proto/*.proto`), where the guard protects it and `gate-contract`
lints it.

## Stack slices
Round 1 is language and runtime. Then:
1. trigger model: queue consumer / scheduler / batch / stream processing (one or several);
2. broker or job system (PostgreSQL job table, Redis/Sidekiq/BullMQ, RabbitMQ, Kafka, SQS,
   Celery, Temporal, River, Oban, Hangfire) and its client library;
3. scheduler (the job library's cron, Kubernetes CronJob, a cloud scheduler), single-run
   guarantee;
4. concurrency: number of consumers, prefetch, the DB connection pool;
5. database, driver, data access, migrations (as `backend.md` slices 3–5);
6. message schema and serialisation (JSON Schema, Avro + registry, Protobuf; AsyncAPI);
7. retries, backoff, DLQ (the library's settings);
8. external providers' clients (payment, bank statements, chain RPC) and their sandboxes;
9. configuration and secrets;
10. logging, metrics, tracing (as `backend.md` slices 8–10, with job ids instead of request
    ids);
11. test runner, the real database and broker in tests (Testcontainers / Docker Compose);
12. lint and format, type checking, architecture checks, dependency audit;
13. container and how it runs (Deployment, CronJob, serverless function);
14. feature flags.

## Shape additions
The second pass asks about behaviour of background work:
- when the job runs (event, schedule with time zone, backlog), and what "done" means;
- what happens on a duplicate message, a provider timeout and a crash halfway;
- how late it may be (freshness: "statements reconciled by 09:00 local");
- volume (messages per second, rows per batch) and the time window;
- who is told about failures and breaks, and how (an operations report, an alert).

## Design topics
Design part 1, topic 4:
- **Database schema** and **transactions and concurrency**, as in `backend.md`.
- **Message contract** — every message type with its schema, version, key and ordering
  guarantee.
- **Delivery and idempotency** — at-least-once, the processed-id store, the outbox, DLQ and
  replay (`.claude/gh/rules/backend/queues-workers.md`).
- **Schedules and batches** — the schedule, single-run guarantee, chunking and cursor,
  restart.
- **Provider integration** — timeouts, retries, idempotency keys, sandbox
  (`.claude/gh/rules/common/external-integrations.md`).

## Test levels

| Level | Tested by | Threshold |
|---|---|---|
| unit | handlers and domain rules with fake ports | `tests.coverage_domain`, `tests.mutation` |
| integration | consumers, outbox, repositories against the real database and broker in Docker | when `tests.integration = yes` |
| contract | message schemas: producer output validated against the schema, consumer accepts every supported version; provider sandbox contract tests | per test plan |
| system | the worker running in Docker, fed messages or ticks, results checked in the database or outbox | when `stages.autotests = yes`; scenario IDs apply |
| load | throughput and lag at the target volume with invariants afterwards | when `stages.load = yes` |
| property (optional) | invariants of domain code checked on generated inputs, with the stack's property library (e.g. Hypothesis, fast-check, jqwik, rapid); a new library needs the owner's approval | per test plan, when a spec states an invariant |

## Quality keys meaning
- `tests.scope`, `tests.coverage_*`, `tests.mutation`, `process.tdd_cycle`: as in WORKFLOW.md.
- `tests.integration`: the real database and broker in Docker.
- `stages.security`: the security step; yes when it moves money, handles personal data or calls
  providers with credentials.
- `stages.autotests`: **black-box**: start the worker in Docker, publish messages or advance
  the clock, check the visible results (database rows through a read-only connection,
  published messages, provider sandbox calls).
- `stages.load`: throughput (messages or rows per second) and lag at the target volume,
  several worker instances, invariants checked after the run.

## Observability
`.claude/gh/rules/common/observability.md` with job id and message id instead of request id. Metrics:
processed / failed / retried per message type, queue lag or backlog age, batch duration,
DLQ size. Health: a heartbeat or liveness endpoint; readiness = database and broker reachable;
an alert when the schedule did not run.

## Security
`.claude/gh/rules/common/security-baseline.md`, `.claude/gh/rules/common/external-integrations.md`. Trust boundary:
every message is external input, even from our own services, and is validated against its
schema. Threats: poison messages, replay, credential leakage to providers, unbounded batch
sizes.

## Try it / Demo
- Demo lines: an input and its visible effect (`Demo: drop the sample statement into the
  inbox → the reconciliation report lists 1 break`).
- "Try it" at acceptance: `docker compose up`, the command that publishes a sample message or runs
  the batch, and the query or file that shows the result.

## Release
Container image. Rolling restart with graceful shutdown. Message schemas stay backward
compatible across one release (consumers first, producers second). Schedules are deployed
paused when the specs say so, then enabled. Rollback: the previous image. The outbox and DLQ
survive.

## PR checklist

Added to the *Checklist* of the PR description (`.claude/gh/pr-template.md`), each only when it
applies and is true:
- Old and new messages can coexist during the deployment.
- Retries are idempotent on the changed handlers.
- Backfill or reprocessing, if any, named in *What changed* with how to stop it.

## Waves

Hints for build mode waves, for `skeleton-builder` (or adoption) and `planner`: examples of what to look for in this repository, not a list to follow.

- Foundation task: the job or queue registration, message schemas from the contract, retry and
  dead-letter settings, logging and metrics setup, shared types.
- Merge configuration: the lock file gets `gh-regen=<target>`; a job registry that is a plain
  list may get `merge=union`.
- Two tasks that add consumers to one topic configuration share a wave only with `Parallel
  with:`.

## Default rule packs
`common/observability`, `common/feature-flags`, `common/security-baseline`,
`common/external-integrations`, `backend/queues-workers`, `backend/db-concurrency`,
`backend/schema-migrations` (when the worker owns migrations of its database); add
`domain/fintech/*` for payouts and reconciliation and `domain/crypto/*` for chain indexers; the `llm-app/` packs when a job calls a large language
model.
