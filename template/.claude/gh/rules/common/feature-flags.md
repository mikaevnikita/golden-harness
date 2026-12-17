# Rule pack: feature flags

For every component. Whether a change ships behind a flag is the owner's explicit decision at
the plan review (`design.md` → `## Rollout and feature flags`); the flag tool is a stack slice chosen with
the owner. A client app (web, mobile, desktop, game) reads flags the same way; its profile says
where flags are fetched and cached.

## Rules
1. **One interface.** The application layer reads flags through one port (`FeatureFlags` with
   `is_enabled(name, context)`), implemented in infrastructure by the approved tool
   (OpenFeature provider, configuration). The domain never reads a flag: a use case decides
   which path to call.
2. **Safe default.** Every flag has a default in code used when the provider is unreachable or
   the flag is missing: the old behaviour (off) unless `design.md` says otherwise. Fail closed.
3. **One flag, one behaviour.** A flag guards the scenarios `design.md` names and nothing else;
   no flags inside flags; names are kebab-case and say what they turn on
   (`bulk-payments-enabled`).
4. **Not a permission system.** Who may do what is authorisation, never a flag.
5. **The off path is real.** With the flag off the component behaves as `design.md` says (the
   old behaviour, or an explicit "not available" answer) — tested, not assumed.
6. **Flags are temporary.** Each release flag has a removal task or follow-up change; once
   rolled out to everyone, the flag, its off path and its off tests are deleted. A permanent
   kill switch (an operational flag) is named as such in an ADR.
7. **Data stays compatible.** Data written with the flag on must still be read correctly with
   the flag off (turning it off is the rollback).
8. Flag changes are logged (who, when, the new value) by the tool or the service.

## Required tests
- `RT:common/feature-flags/flag-on` — every guarded scenario with the flag on.
- `RT:common/feature-flags/flag-off` — the flag off: the old behaviour or the answer
  `design.md` names.
- `RT:common/feature-flags/provider-down` — the provider unreachable: the default from code is
  used.
- `RT:common/feature-flags/data-compatible` — data written with the flag on is read correctly
  with it off.

## Tooling
- Rule 1 (no flag reads in the domain): the architecture check (the domain may not import the
  flag port's implementation or the flag SDK).
- Rules 2–8: review only.

## Review checklist
- The flag in the code matches `design.md` (name, default, guarded scenarios).
- Read only through the port; no flag reads in the domain.
- The removal task exists.
