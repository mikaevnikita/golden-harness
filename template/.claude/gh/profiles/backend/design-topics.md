# Profile backend: Design topics

Design part 1, topic 4 (profile topics), after stack, domain model and interfaces:
- **Database schema** — an ER diagram (mermaid `erDiagram`) and the DDL of the migrations:
   tables, keys, constraints (`CHECK`, `UNIQUE`, `FOREIGN KEY`), indexes.
- **Why this schema** — right after the diagram, in `design.md` → *Data model rationale*:
  - **Why this shape**: for each table and each non-obvious column, key, constraint or index,
    the scenario, invariant (`INV-n`) or query that needs it. A table nothing needs is removed.
  - **Alternatives**: for every real schema choice (e.g. a balance column vs. a ledger of
    entries summed on read; one table with a type column vs. a table per type; normalised
    tables vs. a JSON column; surrogate vs. natural keys; soft delete vs. a history table; an
    enum type vs. a lookup table; a status column vs. a state history table), at least two
    options in a table: option, pros, cons, verdict. Pros and cons name concrete effects
    (consistency, query cost, locking, migrations later, reporting, audit), not "simpler" or
    "flexible".
  - **What would change the choice**: one line per choice (e.g. "above ~10 M rows a month:
    partition by month").
  - A choice that is hard to reverse (keys, how money and history are stored) also gets an
    ADR; the rationale links it. Obvious columns need no alternatives.
- **Transactions and concurrency** — what one transaction covers, the lock order, what holds
   when two requests change the same rows (`.claude/gh/rules/backend/db-concurrency.md` when enabled).
   When the change writes rows other requests write too, `design.md` → `## Concurrency` has
   one table row per business operation: the rows it locks and in what order (table, key,
   `ORDER BY`), the **implicit locks** it takes as well (a foreign-key insert or update locks
   the parent row `FOR KEY SHARE`; a unique index makes a second insert of the same key wait;
   a trigger or cascade touches other tables), the isolation level, and what a concurrent
   operation on the same rows sees. Then check every **pair** of operations: both take their
   locks, explicit and implicit, in one global order, or the pair can deadlock and the design
   changes (lock the parent first, one statement for all rows, drop the FK lock with a
   different write order). The table goes into the plan review as one line per operation. Plan the
   `RT:backend/db-concurrency/no-deadlock` and `parallel-invariants` tests for the **first
   task** that writes shared rows (a spike: they run against the real database before the
   rest is built, so a wrong lock order is found early, not at verify).
- **Contract `api/openapi.yaml` (API first)** — design is the only stage that changes it, and
   it is written before any endpoint code: every operation, request and response schema, every
   error status with its body, examples. `make -f .claude/gh/gh.mk gate-contract` validates and lints it
   (before the skeleton exists, validate it with the approved linter directly).

The plan review adds: the ER diagram with one line per schema choice (chosen option, the main
rejected alternative and why), and the endpoint list (method, path, success and error
statuses).
