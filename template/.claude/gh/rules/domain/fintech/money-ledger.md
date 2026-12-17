# Rule pack: money and ledger

For components that store or move money or other balances. Requires
`.claude/gh/rules/backend/db-concurrency.md`. When `.claude/gh/rules/domain/crypto/chain-amounts.md` is enabled too,
its storage rule overrides rule 1 here (on-chain amounts in base units do not fit `BIGINT`):
domain packs at the same level settle the conflict in an ADR, and this override is that
standing decision.

## Rules

### Representation
1. Money is an **integer number of minor units** (e.g. cents) in the domain and the database,
   stored as `BIGINT`. Never `float`, not even temporarily. `Decimal` only if approved in
   design (ADR). Overridden for on-chain amounts by `crypto/chain-amounts.md`.
2. Incoming amounts are parsed strictly from strings by a documented format (e.g.
   `^\d+(\.\d{1,2})?$`) straight into minor units. Reject everything else: zero (unless the
   spec allows it), negatives, exponents, whitespace, signs, missing or extra decimals,
   non-ASCII digits, JSON numbers and booleans where a string is expected (`bool` is an `int`
   in Python). The number of decimals per currency comes from `fx-precision.md` when enabled.
3. Every amount and every total has a documented upper bound; arithmetic must not exceed the
   column type, including the resulting balance of a credited account.
4. Totals are computed by the server, never accepted from the client.

### Ledger (mandatory)
5. **Every balance change is recorded in an append-only ledger**, written in the **same
   transaction** as the balance change. No balance changes without ledger entries.
6. **Double entry:** each money movement is one ledger transaction whose entries (signed
   amounts per account) **sum to zero** — e.g. one debit of the payer, one credit per payee.
7. Ledger rows are **never updated or deleted**; a correction is a new compensating
   transaction. Enforce it in the database where possible (no UPDATE/DELETE grants, or a
   trigger approved in design).
8. Each ledger transaction has an id linking all its entries and the business operation
   (request, payment rows) that caused it, plus a creation timestamp.
9. The stored balance is a projection of the ledger:
   `balance == opening balance + sum(entries of the account)`. A **reconciliation check**
   (test and a runnable script/query) proves it for every account.
10. The exact ledger schema is a design decision recorded in `openspec/architecture.md`; an
    existing journal table may serve only if it has all the properties above.

### Integrity
11. A balance never goes below zero unless the spec says otherwise: checked in code **under the
    row lock** and enforced by `CHECK (balance >= 0)`. Amounts have `CHECK (amount > 0)` where
    the sign is implied by the column.
12. Debits equal credits for every operation; the sum of all balances changes only through
    explicitly modelled external deposits/withdrawals.
13. Behaviour for duplicates is decided in requirements and tested (several movements to the
    same account in one request, an account paying itself, the same request sent twice).
14. Missing authentication/authorisation or idempotency in a task is recorded as an explicit
    assumption with its risk, not silently ignored.

## Required tests
- `RT:domain/fintech/money-ledger/reconciliation` — ledger reconciliation: every account's
  balance equals its opening balance plus its entries.
- `RT:domain/fintech/money-ledger/entries-sum-to-zero` — every ledger transaction's entries sum
  to zero; a denied operation writes no entries (an invariant test over generated operations).
- `RT:domain/fintech/money-ledger/amount-parsing` — amount parsing edge cases and bounds.
- `RT:domain/fintech/money-ledger/money-arithmetic-properties` — property-based tests of money
  arithmetic (Hypothesis, rapid, fast-check, proptest): no overflow past the bound, sums
  associative, split amounts add back up to the whole.
- `RT:domain/fintech/money-ledger/totals-conserved-concurrently` — totals are conserved under
  concurrent operations (against the real database).

## Tooling
- Rule 1 (no `float`): Semgrep or a linter rule banning float types in the domain money module;
  otherwise review only.
- Rules 7, 11: database grants, triggers and `CHECK` constraints (enforced by the database
  itself; the migration is reviewed).
- The rest: review only. A stricter mutation threshold for the domain is recommended at the plan review
  (`tests.mutation` 80).

## Review checklist
- No float in any money path; parsing goes straight to minor units.
- Every balance change writes ledger entries in the same transaction; entries sum to zero.
- No UPDATE or DELETE on ledger rows.
- The reconciliation script exists and runs.
