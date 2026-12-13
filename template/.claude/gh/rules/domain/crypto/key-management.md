# Rule pack: key management

For components that hold or use private keys (custody, hot wallets, deployers, signers).

## Rules
1. **Keys live in an HSM, a cloud KMS or an MPC/TSS service**; the application asks it to sign
   and never sees the raw key. A software key (local development, testnets) comes from the
   secret store and is never used on mainnet.
2. **Never in code, logs, error messages, crash reports, environment dumps, CI output or the
   repository**, including test fixtures (use generated throwaway keys in tests).
3. **Hot / warm / cold split**: the hot wallet holds only what the specs' liquidity limit
   allows; refills from warm or cold storage are separate, approved operations.
4. **Withdrawal limits** per user, per address, per period and globally for the hot wallet,
   enforced before signing; above a threshold the withdrawal waits for manual approval.
5. **Multi-approval** for cold-storage moves, limit changes, new withdrawal addresses for
   treasury, and signer changes (multisig on chain or four-eyes in the signing service, per
   `fintech/strong-auth.md`).
6. **Allow-listed destinations** for treasury and refill flows; a new address waits a
   cool-down before use.
7. **Signing requests are audited** (who, what, which key, approval ids) in an append-only log.
8. **Rotation and recovery** procedures are documented and rehearsed; a compromised key has a
   runbook.

## Required tests
- `RT:domain/crypto/key-management/no-key-material` — logs, errors and API responses of the
  signing flows contain no private key, seed or mnemonic pattern.
- `RT:domain/crypto/key-management/withdrawal-limits` — withdrawals at, below and above each
  limit, including concurrent ones against the global hot-wallet limit.
- `RT:domain/crypto/key-management/multi-approval` — a cold move or limit change does not
  happen with one approval; self-approval is refused.
- `RT:domain/crypto/key-management/signer-port` — the application signs only through the
  signer port (a test with a fake signer proves no code path reads a raw key).

## Tooling
- Secret scanning in `gate-release` with patterns for private keys and mnemonics (e.g.
  gitleaks rules); the `insecure-defaults` audit.
- Otherwise review only; `security-auditor` always on.

## Review checklist
- No raw key handling in application code.
- Limits checked before signing, under lock.
- Approvals required where the rules say.
