# Rule pack: database concurrency and transactions

For services and workers that run as several instances over one relational database and change
shared rows; also their caches and connection pools.

## Rules

### Synchronisation
1. **Cross-instance concurrency is guaranteed by the database.** Assume several load-balanced
   instances. In-process locks, mutexes, process-local caches of shared state or queues are never
   a synchronisation mechanism. Correctness comes from database transactions, row locks and
   constraints.
2. **Locks are taken in one global deterministic order** (rows sorted by primary key, locked in
   one statement such as `SELECT ... WHERE id = ANY(:ids) ORDER BY id FOR UPDATE`). Never lock
   rows one by one in request order.
3. No advisory locks, `SKIP LOCKED` or isolation-level tricks unless approved in design (ADR).
   (`queues-workers.md` may approve `SKIP LOCKED` for a job table through that ADR.)

### Transactions
4. One business operation = **one database transaction**: every row it writes commits together
   or not at all.
5. Order inside the transaction: resolve identifiers → lock every involved row in key order
   (rule 2) → re-read the state the decision depends on from the locked rows and check it →
   write → commit. Respond with success only after commit.
6. Never decide on state read outside the lock.
7. Keep transactions short: validation and parsing before the transaction opens; no network
   calls or slow work inside it.
8. Configure statement and lock timeouts so contention cannot hang workers.
9. Default isolation (READ COMMITTED) plus explicit row locks; any change is a design decision
   (ADR).
10. Any exception rolls back. Use the library's transaction context manager.

### Caches
11. **A cache key holds every input the answer depends on**: the user or tenant, their
    permissions, locale, flags. A key without the viewer serves one user's data to another.
12. **Concurrent misses on one key compute the value once** (the cache library's single-flight
    or lock, or serve stale while one request refreshes), never one database query per waiting
    request (stampede).
13. Design names each cache's invalidation and the staleness it accepts; what must be fresh
    (balances, permissions, stock at checkout) is not cached.

### Connection pools
14. **Pool size counts the instances**: `instances × pool max` (plus workers, migrations and
    admin sessions) stays under the database's connection limit; with autoscaling, a
    connection pooler in front of the database (approved with the stack), not a larger `max`.

## Required tests
Against the real database, each with a timeout.
- `RT:backend/db-concurrency/parallel-invariants` — parallel operations on the same rows never
  break an invariant.
- `RT:backend/db-concurrency/no-deadlock` — operations that touch the same rows in opposite
  order never deadlock.
- `RT:backend/db-concurrency/no-partial-writes` — a failed operation leaves no partial writes.
- `RT:backend/db-concurrency/cache-per-viewer` — when a cache serves user or tenant data: two
  users (or tenants) asking the same thing each get their own answer.

## Tooling
Review only (no linter sees lock order or transaction scope). The required tests run against
the real database in `make -f .claude/gh/gh.mk test` when `tests.integration = yes`.

## Design checklist (before the plan review, `design.md` → `## Concurrency`)
- Every operation that writes shared rows: its explicit locks in order, and its implicit ones
  (FK parent `FOR KEY SHARE`, unique-index waits, triggers, cascades).
- Every pair of such operations takes all its locks in one global order.
- Every cache: the inputs in its key, its invalidation, the staleness it accepts.
- Pool size × the most instances (and workers) against the database's connection limit.
- `no-deadlock` and `parallel-invariants` are planned in the first task that writes shared
  rows, so they run before the rest of the code.

## Review checklist
- One transaction per business operation, opened by the library's context manager.
- Rows locked in one statement, in key order; the decision re-reads locked rows.
- No network call or slow work inside a transaction.
- No in-process lock used to protect shared rows.
- Every cache key carries the viewer (user, tenant, permissions) when the answer depends on it;
  concurrent misses are coalesced.
- Pool `max` is set with the instance count in mind, not raised to hide waits.
