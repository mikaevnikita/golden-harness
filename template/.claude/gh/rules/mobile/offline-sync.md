# Rule pack: offline and sync

For mobile (and desktop) apps that keep working without a network or cache server data.

## Rules
1. **The specs name what works offline** (read only, queued writes, nothing); the UI shows the
   offline state (ui-states).
2. **Local store is a cache or an outbox, not the truth** unless design says otherwise (ADR):
   the server decides conflicts.
3. **Queued writes carry an idempotency key** generated on the device, so a resend after a
   lost answer is not applied twice.
4. **Conflict rule in an ADR**: last-writer-wins by server time, version check (reject and
   show), or merge per field. Never silent overwrite of someone else's change.
5. **Sync is resumable**: incremental by cursor or change token, safe to interrupt at any
   point, retried with backoff through the platform's scheduler (WorkManager, BGTaskScheduler).
6. **Schema migrations of the local database** are versioned and tested from every released
   version still supported.
7. **Old app versions in the field**: the server API stays backward compatible for every
   supported app version (the profile's minimum version policy); breaking changes need a
   forced-update path first.
8. Personal data in the local store follows `secure-storage.md`.

## Required tests
- `RT:mobile/offline-sync/queued-write-once` — a write queued offline is applied once after
  reconnect, even when the first send's answer was lost.
- `RT:mobile/offline-sync/conflict-rule` — a conflicting edit follows the ADR's rule and the
  user sees the outcome.
- `RT:mobile/offline-sync/local-migration` — the local database migrates from each supported
  released schema version without data loss.
- `RT:mobile/offline-sync/api-backward-compatible` — contract tests of the previous supported
  app version's requests against the new server (or an OpenAPI breaking-change check such as
  oasdiff in `make -f .claude/gh/gh.mk contract`).

## Tooling
- oasdiff (or openapi-diff) breaking-change check against the last released contract.
- The required tests; otherwise review only.

## Review checklist
- Every queued write has an idempotency key.
- Local migrations exist for every schema change.
- No API change that breaks a supported app version.
