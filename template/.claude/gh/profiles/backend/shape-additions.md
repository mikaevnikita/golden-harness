# Profile backend: Shape additions

In the second pass (non-functional requirements), propose values for:
- request size limits and validation policy for unknown fields;
- expected load: requests per second, concurrent users, data volume (perf requirements);
- latency targets (p95/p99) when the specs need them;
- what happens when two requests change the same thing at once (a business answer per
  requirement);
- duplicates: the same request sent twice (idempotency as behaviour).
