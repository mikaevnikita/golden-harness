# Rule pack: business time

For components with business days, cut-offs, value dates, end-of-day jobs or period close.

## Rules
1. **Store instants in UTC**; keep the time zone (IANA name, e.g. `Europe/Berlin`) of the
   business entity that defines its day. Convert only at the edges.
2. **The clock is a port** (injected), so tests can set any instant; no direct `now()` in the
   domain.
3. **Business-day calendars are data** (holidays per market or currency, with a source and a
   year), loaded and versioned; a missing year fails loudly, never assumes "no holidays".
4. **Cut-offs** (e.g. "payments after 16:00 local are processed next business day") are
   configuration with the time zone named; the rule for an instant exactly at the cut-off is in
   the specs.
5. **End of day and period close**: closing a day or a period is an explicit, idempotent
   operation; after close, entries for that period are refused and corrections go into the
   next open period (or an adjustment period per ADR).
6. **DST**: days of 23 and 25 hours exist; schedules use the local wall time the specs name and
   handle the missing and the repeated hour.
7. Dates without time (value date, due date) are dates, not midnight timestamps.

## Required tests
- `RT:domain/fintech/business-time/cut-off-edges` — one second before, at and after each
  cut-off, in the entity's time zone.
- `RT:domain/fintech/business-time/holidays-and-weekends` — next-business-day over weekends,
  holidays and year end.
- `RT:domain/fintech/business-time/dst-transitions` — schedules and day boundaries on both DST
  change days.
- `RT:domain/fintech/business-time/period-closed` — an entry for a closed period is refused;
  closing twice is a no-op.

## Tooling
- A linter rule banning direct clock calls in the domain (e.g. ruff `DTZ` rules, a Semgrep
  rule for `time.Now()` / `Date.now()` in domain paths); otherwise review only.

## Review checklist
- No `now()` in the domain; time zone named for every business rule.
- Calendars are data with a year.
- Period close is idempotent and enforced.
