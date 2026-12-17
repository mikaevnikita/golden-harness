# Rule pack: schema migrations

For components that change a relational schema while the previous version still runs (profile
`backend`, and a `worker` that owns migrations). A component that shares the database but runs
no migrations marks the required tests `n/a`. Lock and statement timeouts come from
`db-concurrency.md` rule 8.

## Rules
1. **Every migration is backward compatible** with the version running now: the previous
   release's code works on the new schema, because migrations run before the new code takes
   traffic.
2. **Expand, then contract, in separate deploys.** A rename or a type change is add the new
   column or table → write both → backfill → read the new → drop the old, each step its own
   deploy.
3. **Destructive steps go last and alone** (drop, rename in place, `NOT NULL` on an existing
   column, narrowing a type): their own release, once no running version reads the old shape.
4. **Backfill in batches** with a stored cursor and a commit per batch, resumable after a crash;
   never one transaction or one `UPDATE` over the whole table.
5. **Indexes and constraints on a live table do not block writes**: the engine's online form
   (`CREATE INDEX CONCURRENTLY`, a constraint added `NOT VALID` then validated, online DDL), with
   a lock timeout.
6. **A tested rollback.** Every migration has a down step run in tests; one that cannot be undone
   (data dropped) says so in design with how the data is restored (ADR).
7. Schema changes only through the approved migrations tool, as versioned files; an applied
   migration file is never edited, a fix is a new migration.

## Required tests
Against the real database, each with a timeout.
- `RT:backend/schema-migrations/old-code-new-schema` — the previous release's code (its
  repository tests or queries) passes on the migrated schema.
- `RT:backend/schema-migrations/rollback` — up, down, up on a seeded database ends with the
  same schema and keeps the data the down step says it keeps.
- `RT:backend/schema-migrations/backfill-resume` — a backfill stopped mid-way resumes from its
  cursor and ends equal to an uninterrupted run.

## Tooling
- Rules 3 and 5: a migration linter of the stack when approved (e.g. squawk for PostgreSQL,
  strong_migrations for Rails); otherwise review only.
- Rules 1–2, 4, 6–7: review only, plus the required tests.

## Review checklist
- Each migration runs under the previous release's code; destructive steps ship alone and last.
- A rename or type change is split into expand and contract deploys.
- Backfills are batched and resumable; indexes and constraints are built online.
- The down step exists and is tested, or design says why there is none.
- No applied migration file was edited.
