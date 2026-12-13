# Rule pack: finality and reorgs

For components that read chain state: deposits, indexers, bridges, payment detection.

## Rules
1. **A transaction is credited only after the chain's finality rule**, set per chain in
   configuration with an ADR: e.g. Ethereum `finalized` block tag (or N confirmations for
   smaller amounts), Bitcoin N confirmations (6 by default), Solana `finalized` commitment.
   The specs may set tiers by amount.
2. **States**: `seen → confirming (n/N) → final`, plus `dropped` and `reorged`. The UI and API
   show the state; balances available to spend change only at `final`.
3. **Reorg handling**: the indexer stores block hash and parent hash; on a mismatch it rolls
   back to the common ancestor and re-processes; effects of reorged blocks are reversed with
   compensating ledger entries, never by deleting history.
4. **Idempotent processing by (chain id, tx hash, log index)**: re-processing the same event
   changes nothing.
5. **Several node providers** or a consistency check for critical reads; a lagging or
   disagreeing node stops crediting (fail closed) and alerts.
6. **Cursor-based, restartable indexing** (`backend/queues-workers.md` batch rules).

## Required tests
- `RT:domain/crypto/finality-reorgs/credit-after-finality` — a deposit is not spendable before
  the finality rule and is after it.
- `RT:domain/crypto/finality-reorgs/reorg-rollback` — a simulated reorg that drops a block
  reverses its credits with compensating entries, and the replacement chain is processed once.
- `RT:domain/crypto/finality-reorgs/idempotent-events` — the same log processed twice credits
  once.
- `RT:domain/crypto/finality-reorgs/node-lag` — a node behind the others stops crediting.

## Tooling
- Local chains for tests (anvil with `anvil_reorg`/snapshots, `solana-test-validator`,
  bitcoind regtest). Otherwise review only.

## Review checklist
- Finality rule per chain is configuration with an ADR.
- Block hash and parent stored; reorg path tested.
- Processing keyed by (chain, tx, log index).
