# Rule pack: transaction lifecycle

For components that build, sign and broadcast on-chain transactions (withdrawals, payouts,
contract calls).

## Rules
1. **One sender, one nonce manager**: nonces for each hot address are assigned from our
   database under a row lock (`backend/db-concurrency.md`), never from `eth_getTransactionCount
   (pending)` at send time by several workers.
2. **States**: `created → signed → broadcast → included → final`, plus `replaced`, `dropped`,
   `failed`. Each transition is recorded; the money movement is final only at `final`
   (`finality-reorgs.md`).
3. **Idempotent broadcast**: the signed transaction (and its hash) is stored before broadcast;
   a retry re-broadcasts the same signed bytes, never signs a new transaction for the same
   withdrawal. One withdrawal request id maps to one logical transaction.
4. **Fee estimation** from the node (`eth_feeHistory`, EIP-1559 base + priority fee; Solana
   priority fees) with a configured maximum; a fee above the maximum stops and alerts.
5. **Fee bumping**: a stuck transaction is replaced with the same nonce and a higher fee (by
   the chain's minimum bump, e.g. ≥ 10 % on Ethereum) or cancelled with a zero-value self
   transfer; the replaced transaction is tracked until one of them is final.
6. **Simulate before sending** (`eth_call` / `simulateTransaction`) and refuse a transaction
   that would revert.
7. **Gaps**: a nonce gap blocks later transactions; a monitor detects it and fills it.

## Required tests
- `RT:domain/crypto/tx-lifecycle/nonce-concurrency` — parallel withdrawals from one address get
  consecutive unique nonces.
- `RT:domain/crypto/tx-lifecycle/idempotent-broadcast` — retrying a broadcast after a timeout
  sends the same signed transaction and pays out once.
- `RT:domain/crypto/tx-lifecycle/fee-bump` — a stuck transaction is replaced with a higher fee
  and the same nonce; only one is final.
- `RT:domain/crypto/tx-lifecycle/fee-cap` — an estimate above the cap stops the send.
- `RT:domain/crypto/tx-lifecycle/revert-simulated` — a transaction that would revert is not
  broadcast.

## Tooling
Review only, plus the required tests on a local chain (anvil, solana-test-validator, regtest).

## Review checklist
- Nonce assignment under a database lock.
- Signed bytes stored before broadcast.
- Fee cap configured.
