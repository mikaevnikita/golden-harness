# Rule pack: currency precision and FX

For components that handle more than one currency or convert between currencies. Currency
minor units follow ISO 4217 (https://www.iso.org/iso-4217-currency-codes.html; the list is kept
as data in the repository, not fetched at run time).

## Rules
1. **Minor units per currency** from an ISO 4217 table in code or data: e.g. JPY 0, EUR 2,
   USD 2, BHD 3, KWD 3. Never assume two decimals. Parsing and formatting use the currency's
   exponent.
2. **Every amount carries its currency**; arithmetic across currencies without a conversion is
   a type error (a `Money(amount_minor, currency)` value object).
3. **The rounding rule is an ADR**: the mode (half-even / bankers, half-up, down), where it
   happens (once, at the end of a conversion, never on intermediate steps), and who absorbs the
   remainder (e.g. allocation by largest remainder so parts add up to the whole).
4. **A rate is data with a timestamp and a source**: stored with the conversion it was used
   for (rate, inverse or not, source, quoted at, valid until). A conversion is reproducible from
   the stored rate.
5. **Rates are exact decimals** (string or `Decimal` / big rational), never floats; enough
   precision (e.g. 10 significant digits) per the ADR.
6. **Stale rates are refused** beyond the age the specs allow; the quote shown to the user is
   the one applied, or the user is asked again.
7. Spread and fees are explicit ledger entries, not hidden in the rate.

## Required tests
- `RT:domain/fintech/fx-precision/minor-units` — parsing and formatting for currencies with 0,
  2 and 3 decimals (JPY, EUR, BHD), rejecting extra decimals.
- `RT:domain/fintech/fx-precision/rounding-rule` — conversions round per the ADR at the edges
  (exact half cases) and only once.
- `RT:domain/fintech/fx-precision/allocation-adds-up` — property-based: splitting any amount
  into N parts gives parts that add up to the whole.
- `RT:domain/fintech/fx-precision/stale-rate` — a rate older than allowed is refused.
- `RT:domain/fintech/fx-precision/reproducible` — a stored conversion recomputed from its
  stored rate gives the same amount.

## Tooling
Review only, plus the required tests (the float ban from `money-ledger.md` covers rates too).

## Review checklist
- No hard-coded "2 decimals"; no float rates.
- Each conversion stores its rate, source and timestamp.
- Rounding happens once, per the ADR.
