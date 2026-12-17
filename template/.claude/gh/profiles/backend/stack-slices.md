# Profile backend: Stack slices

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
