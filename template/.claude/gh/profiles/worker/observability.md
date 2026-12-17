# Profile worker: Observability

`.claude/gh/rules/common/observability.md` with job id and message id instead of request id. Metrics:
processed / failed / retried per message type, queue lag or backlog age, batch duration,
DLQ size. Health: a heartbeat or liveness endpoint; readiness = database and broker reachable;
an alert when the schedule did not run.
