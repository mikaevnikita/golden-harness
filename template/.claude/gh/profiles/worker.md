# Profile: worker

A process without a user-facing API that does work in the background: consumes queues, runs
schedules, processes batches. Examples: payment reconciliation against provider statements,
payout runs, chain indexers, report generation, outbox relays.

## When
- The component runs as its own process (or a job in a scheduler) and is triggered by
  messages, time or a backlog, not by user requests.
- It may expose a small admin or health HTTP endpoint. A full API means it is a `backend`.
- It usually shares the database and domain code with a `backend` component. Shared code lives
  in one place with one owner component, and the other imports it.

## Sections
One file per section; a step reads only the sections it needs.

| Section | File |
|---|---|
| Architecture | `.claude/gh/profiles/worker/architecture.md` |
| Stack slices | `.claude/gh/profiles/worker/stack-slices.md` |
| Shape additions | `.claude/gh/profiles/worker/shape-additions.md` |
| Design topics | `.claude/gh/profiles/worker/design-topics.md` |
| Test levels | `.claude/gh/profiles/worker/test-levels.md` |
| Quality keys meaning | `.claude/gh/profiles/worker/quality-keys.md` |
| Observability | `.claude/gh/profiles/worker/observability.md` |
| Security | `.claude/gh/profiles/worker/security.md` |
| Try it / Demo | `.claude/gh/profiles/worker/try-it.md` |
| Release | `.claude/gh/profiles/worker/release.md` |
| PR checklist | `.claude/gh/profiles/worker/pr-checklist.md` |
| Waves | `.claude/gh/profiles/worker/waves.md` |

## Default rule packs
`common/observability`, `common/feature-flags`, `common/security-baseline`,
`common/external-integrations`, `backend/queues-workers`, `backend/db-concurrency`,
`backend/schema-migrations` (when the worker owns migrations of its database); add
`domain/fintech/*` for payouts and reconciliation and `domain/crypto/*` for chain indexers; the `llm-app/` packs when a job calls a large language
model.
