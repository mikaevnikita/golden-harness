# Profile worker: Stack slices

Round 1 is language and runtime. Then:
1. trigger model: queue consumer / scheduler / batch / stream processing (one or several);
2. broker or job system (PostgreSQL job table, Redis/Sidekiq/BullMQ, RabbitMQ, Kafka, SQS,
   Celery, Temporal, River, Oban, Hangfire) and its client library;
3. scheduler (the job library's cron, Kubernetes CronJob, a cloud scheduler), single-run
   guarantee;
4. concurrency: number of consumers, prefetch, the DB connection pool;
5. database, driver, data access, migrations (as `.claude/gh/profiles/backend/stack-slices.md` slices 3–5);
6. message schema and serialisation (JSON Schema, Avro + registry, Protobuf; AsyncAPI);
7. retries, backoff, DLQ (the library's settings);
8. external providers' clients (payment, bank statements, chain RPC) and their sandboxes;
9. configuration and secrets;
10. logging, metrics, tracing (as `.claude/gh/profiles/backend/stack-slices.md` slices 8–10, with job ids instead of request
    ids);
11. test runner, the real database and broker in tests (Testcontainers / Docker Compose);
12. lint and format, type checking, architecture checks, dependency audit;
13. container and how it runs (Deployment, CronJob, serverless function);
14. feature flags.
