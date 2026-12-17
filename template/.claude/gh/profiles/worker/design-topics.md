# Profile worker: Design topics

Design part 1, topic 4:
- **Database schema** and **transactions and concurrency**, as in `.claude/gh/profiles/backend/design-topics.md`.
- **Message contract** — every message type with its schema, version, key and ordering
  guarantee.
- **Delivery and idempotency** — at-least-once, the processed-id store, the outbox, DLQ and
  replay (`.claude/gh/rules/backend/queues-workers.md`).
- **Schedules and batches** — the schedule, single-run guarantee, chunking and cursor,
  restart.
- **Provider integration** — timeouts, retries, idempotency keys, sandbox
  (`.claude/gh/rules/common/external-integrations.md`).
