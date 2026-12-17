# Profile backend: Observability

`.claude/gh/rules/common/observability.md`: structured logs with a request id per HTTP request, RED
metrics per endpoint, a span per request and per DB call, `GET /health` and `GET /ready`
(the database reachable).
