# Profile: backend

An HTTP service over a relational database, run as several instances behind a load balancer.
This profile holds what the workflow did before profiles existed. A pure backend repository
has one component with this profile and works exactly as before.

## When
- The component serves an API (REST/JSON over HTTP; gRPC or GraphQL with the same rules for
  their own contract file) to other services, a web or mobile client, or the public.
- It owns data in a database and changes it in transactions.
- Background work belongs to a `worker` component when it runs as its own process. A few
  in-process jobs may stay here with `.claude/gh/rules/backend/queues-workers.md`.

## Sections
One file per section; a step reads only the sections it needs.

| Section | File |
|---|---|
| Architecture | `.claude/gh/profiles/backend/architecture.md` |
| Stack slices | `.claude/gh/profiles/backend/stack-slices.md` |
| Shape additions | `.claude/gh/profiles/backend/shape-additions.md` |
| Design topics | `.claude/gh/profiles/backend/design-topics.md` |
| Test levels | `.claude/gh/profiles/backend/test-levels.md` |
| Quality keys meaning | `.claude/gh/profiles/backend/quality-keys.md` |
| Observability | `.claude/gh/profiles/backend/observability.md` |
| Security | `.claude/gh/profiles/backend/security.md` |
| Try it / Demo | `.claude/gh/profiles/backend/try-it.md` |
| Release | `.claude/gh/profiles/backend/release.md` |
| PR checklist | `.claude/gh/profiles/backend/pr-checklist.md` |
| Waves | `.claude/gh/profiles/backend/waves.md` |

## Default rule packs
`common/observability`, `common/feature-flags`, `common/security-baseline`,
`backend/http-api`, `backend/db-concurrency`, `backend/schema-migrations`. Add `common/external-integrations` when it calls
third parties, `backend/queues-workers` when it publishes or consumes messages,
`domain/fintech/money-ledger` when it moves money, the `llm-app/` packs when it calls a large
language model.
