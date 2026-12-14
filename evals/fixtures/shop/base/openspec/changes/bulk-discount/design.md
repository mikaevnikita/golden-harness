# Design: bulk discount

## Interfaces
`shop/pricing.py`: `line_total(unit_price_cents: int, quantity: int) -> int` keeps its
signature. Two module constants: `BULK_QUANTITY = 10`, `BULK_PERCENT_PAID = 85`. The bulk
price is `gross * BULK_PERCENT_PAID // 100` (integer cents, rounded down).

## Errors
Unchanged: a quantity below 1 raises `ValueError`.

## Observability
None: a pure function with no I/O.

## Rollout and feature flags
None: no flag.
