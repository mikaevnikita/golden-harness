# PROJECT.md — shop

## Task
A tiny pricing library (`shop/pricing.py`). This change adds a bulk discount.

## Domain notes
Money is in whole cents (int). Rounding is always down.

## Components

| Name | Path | Profile | Rule packs |
|---|---|---|---|
| shop | `.` | backend | none |

## Rule packs

None: a pure function library with no I/O, no HTTP and no database.

## Approved stack

| Item | Choice | Approved |
|---|---|---|
| Language and runtime | Python 3.9+, standard library only | owner, 2026-12-01 |
| Tests | unittest (stdlib) | owner, 2026-12-01 |

## Commands

| Target | Command |
|---|---|
| `test` / `test-fast` | `python3 -m unittest discover -s tests -t . -q` |

Scenario ID marker in tests: a `# scenario: cap/req/scn` comment on the first line of the test
body.
