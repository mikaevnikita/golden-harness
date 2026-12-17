# Rule pack: queues, workers and schedulers

For components that consume messages, run background jobs or scheduled tasks (profile `worker`,
and a `backend` that publishes events). Uses the approved queue or job library; never a
hand-rolled polling loop with `sleep` (WORKFLOW.md rule 6).

## Rules
1. **At-least-once is the default.** Every message may arrive twice or more; design never
   assumes exactly-once delivery.
2. **Idempotent consumers.** Each message carries a unique id; the consumer records processed
   ids (unique constraint) in the same transaction as its effect, or its effect is naturally
   idempotent (upsert by business key). A duplicate changes nothing. Processed ids are kept
   at least as long as a message can come back (redelivery, a dead-letter replay).
3. **Outbox for publishing.** A message that must go out when a row changes is written to an
   outbox table in the same transaction as the row; a relay publishes it afterwards. Never
   publish to the broker inside the database transaction or after commit "and hope".
4. **Poison messages go to a dead-letter queue** after a bounded number of attempts with
   backoff (library settings); the DLQ is monitored and has a documented replay procedure.
5. **Ordering** is assumed only where the broker guarantees it (per partition / key) and the
   design says so; otherwise the consumer handles out-of-order messages (version or sequence
   check).
6. **Schedulers run once per tick across instances**: a database lock, a lease or the
   platform's scheduler (Kubernetes CronJob, cloud scheduler) — never "every instance runs the
   cron". A missed tick is caught up or explicitly skipped, as the specs say.
7. **Batch jobs are restartable**: they work in chunks with a stored cursor, commit per chunk,
   and resume from the cursor after a crash without redoing committed chunks.
8. **Graceful shutdown**: on SIGTERM stop taking new work, finish or release the current
   message within the timeout, never ack before the effect commits.
9. Job and message payloads are versioned; a consumer reads the previous version until no
   producer writes it.

## Required tests
- `RT:backend/queues-workers/duplicate-delivery` — the same message delivered twice has one
  effect.
- `RT:backend/queues-workers/outbox-atomic` — a rolled-back transaction publishes nothing; a
  committed one publishes exactly its outbox rows.
- `RT:backend/queues-workers/poison-to-dlq` — a message that always fails lands in the DLQ
  after the configured attempts and does not block the queue.
- `RT:backend/queues-workers/scheduler-single-run` — two instances on the same tick run the job
  once.
- `RT:backend/queues-workers/batch-resume` — a batch killed mid-way resumes from its cursor and
  the result equals an uninterrupted run.
- `RT:backend/queues-workers/message-schema` — every message the component publishes or
  consumes validates against its schema in `api/`: the producer's output, and the consumer
  accepts every version the schema still supports.

## Tooling
Rule 9 and the message schemas: the contract linter (`make -f .claude/gh/gh.mk contract`) and
`RT:backend/queues-workers/message-schema`. The rest: review only; the required tests run against the real broker or database in Docker
(`tests.integration = yes`).

## Review checklist
- Every consumer is idempotent; the processed-id record shares the effect's transaction.
- Outgoing messages go through the outbox.
- Retry limit and DLQ configured; no ack before commit.
- One scheduler run per tick across instances.
