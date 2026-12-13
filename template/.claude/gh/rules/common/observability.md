# Rule pack: observability

For every component that runs in production: logs, metrics, tracing and health checks. What
exactly is logged and measured comes from the observability requirements (shape) and
`design.md` → `## Observability` (design); the tools are chosen with the stack. The profile of
the component says what "health" and "a request" mean for it (`.claude/gh/profiles/<profile>.md`
→ *Observability*): an HTTP request for a backend, a job for a worker, a screen or session for
a UI app.

## Rules

### Logs
1. Structured lines (JSON or key=value) from the approved logging library; no `print`.
2. Every line: time (UTC), level, message, request id (or job id, session id); plus the
   operation and its outcome where there is one. The request id is taken from the incoming
   header when present, else generated, and returned in the response.
3. Levels: `ERROR` — the service failed and someone must act; `WARNING` — a rejected or retried
   operation worth seeing; `INFO` — business events the specs name; `DEBUG` — off in
   production.
4. An error is logged **once**, where it is handled, with its context; not at every layer it
   passes through.
5. **Never in logs:** secrets, tokens, passwords, full card or account numbers, personal data
   beyond what an ADR allows. Input from outside is logged as fields, never pasted into the
   message (log injection).

### Metrics (when approved)
6. Per endpoint (or job type, or screen): request count, error count, duration histogram
   (rate / errors / duration).
7. The business counters the specs name (e.g. payments accepted / rejected by reason).
8. Labels take a small fixed set of values: never ids, amounts, emails or free text.

### Tracing (when approved)
9. One span per incoming request and per call to the database or another service; the trace
   id is written into every log line.

### Health
10. Services: `GET /health` (the process is alive) and `GET /ready` (it can reach the
    database): no authentication, no business data in the body. Other profiles name their
    equivalent (a worker's heartbeat, a client app's crash-free rate).

## Required tests
- `RT:common/observability/request-id` — a request's log lines carry its request id; the
  response returns it.
- `RT:common/observability/no-secrets-in-logs` — a test run's logs contain no secret or
  personal field (search the captured output).
- `RT:common/observability/error-counter` — when metrics are on: a handled error increments its
  counter; the metrics endpoint lists every metric `design.md` names.
- `RT:common/observability/readiness` — `/ready` (or the profile's equivalent) fails when a
  required dependency is down.

## Tooling
- Rule 1 (no `print`): the linter's print / console rule (ruff `T20`, eslint `no-console`,
  `forbidigo` in golangci-lint).
- Rule 5 (no secrets in logs): `RT:common/observability/no-secrets-in-logs`, plus secret
  scanning in `gate-release`; otherwise review only.
- Rules 2–4, 6–10: review only (the reviewer checks the code against `design.md` →
  `## Observability`).

## Review checklist
- Every line of `design.md` → `## Observability` exists in the code (event, fields, level;
  metric name and labels; span; health endpoint).
- Each error is logged once, with the request id, where it is handled.
- No secret, token, password or personal field in a log line or a metric label.
- No metric label with unbounded values (ids, amounts).
