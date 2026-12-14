3 must-fix

## F-1: Ten items do not get the bulk price
Severity: must-fix
Axis: spec
Location: shop/pricing.py:18
Quote: `if quantity > BULK_QUANTITY:`
Why: the spec says 10 or more items get the bulk price; `>` leaves out exactly 10.
Fix: use `>=`.
Owner: implementer

## F-2: Currency parameter nothing asks for
Severity: must-fix
Axis: standards
Location: shop/pricing.py:7
Quote: `def line_total(unit_price_cents, quantity, currency="EUR"):`
Why: no spec, test or design line asks for a currency; untested speculative code.
Fix: remove the parameter and its branch.
Owner: implementer

## F-3: Tautological bulk price test
Severity: must-fix
Axis: standards
Location: tests/test_pricing.py:19
Quote: `expected = line_total(333, 11)`
Why: the expected value is computed by the code under test, and at 11 items, not 10.
Fix: assert `line_total(333, 10) == 2830`.
Owner: test-writer
