# Test plan: bulk discount

## Tests

| Check | Scenario ID | Level | What is checked | Why this level |
|---|---|---|---|---|
| AC-1.1 | `pricing/bulk-discount/ten-items-get-the-bulk-price` | domain | `line_total(333, 10) == 2830` → `tests/test_pricing.py::test_ten_items_get_the_bulk_price` | pure function |
| AC-1.2 | `pricing/bulk-discount/nine-items-pay-full-price` | domain | `line_total(333, 9) == 2997` → `tests/test_pricing.py::test_nine_items_pay_full_price` | pure function |

## Required tests
None: no rule packs are enabled.

## Quality decisions

| Key | Value | Why |
|---|---|---|
| process.tdd_cycle | task | |
| tests.scope | domain | |
| tests.coverage_domain | 100 | |
| tests.coverage_other | 0 | |
| tests.mutation | 0 | fixture: no mutation tool |
| tests.integration | no | no database |
| stages.security | no | no I/O |
| stages.autotests | no | a library |
| stages.load | no | |

## Build mode
iteratively
