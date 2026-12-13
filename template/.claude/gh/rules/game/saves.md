# Rule pack: saves and persistent data

For games (and other apps) that save player progress.

## Rules
1. **Saves are versioned**: every save file starts with a format version; loading runs ordered
   migrations from every released version to the current one. A save from a newer version is
   refused with a clear message, never corrupted.
2. **Atomic writes**: write to a temporary file, flush, then rename over the old one; keep the
   previous save as a backup. A crash while saving never loses both.
3. **Schema is data, not engine objects**: saves store plain values (ids, numbers, strings),
   never serialised engine objects or pointers.
4. **Validate on load**: a corrupt or tampered save is detected (checksum) and the player is
   offered the backup; the game does not crash.
5. **Cloud saves** (Steam Cloud, iCloud, Play Games) follow a conflict rule in an ADR.
6. Competitive or economy data that matters is decided on the server; local saves are not
   trusted for it.

## Required tests
- `RT:game/saves/migrate-every-version` — a fixture save of every released format version
  loads into the current version with the expected state.
- `RT:game/saves/crash-during-save` — an interrupted write leaves a loadable save (the old one
  or the backup).
- `RT:game/saves/corrupt-save` — a corrupt save is detected and the backup is offered.
- `RT:game/saves/round-trip` — save then load gives an identical simulation state hash.

## Tooling
Review only, plus the required tests (save fixtures per version are kept in the test data).

## Review checklist
- A format change bumps the version and adds a migration and a fixture.
- Writes go through the atomic save routine.
