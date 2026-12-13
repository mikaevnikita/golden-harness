# Rule pack: on-chain amounts

For components that store or compute amounts of on-chain assets (native coins, tokens).
Enabling any `domain/crypto` pack makes `stages.security = yes` mandatory (`gate-quality`).

**Override.** This pack overrides rule 1 of `domain/fintech/money-ledger.md` (`BIGINT` minor
units) for on-chain amounts: an amount with 18 decimals (wei) exceeds the `BIGINT` range
(about 9.2 × 10^18) at 9.2 ETH. The other money-ledger rules (no float, append-only double
entry, reconciliation) still apply. Fiat amounts in the same system may stay `BIGINT`.

## Rules
1. **Base units, integers only**: amounts are integers of the asset's smallest unit (wei,
   lamports, satoshis), never floats or decimals in the domain.
2. **Storage**: `NUMERIC(78,0)` in PostgreSQL (fits 2^256 − 1) or a fixed-width decimal string;
   in code a big-integer type (`int` in Python, `big.Int` or `uint256` in Go, `bigint` in
   TypeScript, `U256` in Rust). Never JavaScript `number`, never `float64`, never JSON numbers
   on the wire (strings instead).
3. **Decimals are per asset**, read from the token contract or a verified asset registry and
   stored with the asset; never assumed to be 18. Formatting for people uses the asset's
   decimals and never feeds back into arithmetic.
4. **An asset is identified by chain id + contract address** (or mint), never by its symbol.
5. **Bounds**: every amount is non-negative and below the asset's maximum; arithmetic checks for
   overflow even with big integers where the column is bounded.
6. **Fee-on-transfer and rebasing tokens** are refused or handled explicitly (ADR): the
   credited amount is what actually arrived (balance difference), not the requested amount.

## Required tests
- `RT:domain/crypto/chain-amounts/large-values` — amounts at 2^64, 10^30 and 2^256 − 1 round
  trip through the API, the domain and the database unchanged.
- `RT:domain/crypto/chain-amounts/decimals-per-asset` — assets with 0, 6, 8 and 18 decimals
  parse and format correctly.
- `RT:domain/crypto/chain-amounts/no-json-numbers` — the API rejects amounts sent as JSON
  numbers and returns them as strings.
- `RT:domain/crypto/chain-amounts/arithmetic-properties` — property-based tests: sums and
  splits of base-unit amounts are exact and never overflow the column.

## Tooling
- A lint rule (Semgrep) for `parseFloat` / `Number(` / `float(` on amount fields; TypeScript
  `bigint` types; otherwise review only.

## Review checklist
- No amount column narrower than `NUMERIC(78,0)` (or the agreed big-int type).
- No symbol used as an asset key.
- No JSON number for an amount.
