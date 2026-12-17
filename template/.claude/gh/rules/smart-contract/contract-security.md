# Rule pack: smart-contract security

For on-chain programs (Solidity + Foundry on EVM chains, Rust + Anchor on Solana). Summarises
the SWC registry (https://swcregistry.io/, historical), the OWASP Smart Contract Top 10 (2025,
https://owasp.org/www-project-smart-contract-top-10/) and the Solana/Anchor security notes
(https://www.anchor-lang.com/docs), not fetched at run time.

## Rules
1. **Checks-effects-interactions**: validate, update state, then call out; plus a reentrancy
   guard (OpenZeppelin `ReentrancyGuard`) on functions that move value or call untrusted code.
2. **Access control on every state-changing function** (roles or ownership from an audited
   library); admin roles behind a multisig and, where the specs ask, a timelock.
3. **Solidity ≥ 0.8 checked arithmetic**; any `unchecked` block has a comment proving it cannot
   overflow. Rust: `checked_*` operations or `overflow-checks = true` in release.
4. **No `tx.origin` for auth, no `delegatecall` to untrusted addresses, no
   `selfdestruct`**; external calls check return values (`SafeERC20`).
5. **Oracles**: price feeds checked for staleness and bounds; no spot price from a single pool
   (flash-loan manipulation); TWAP or a decentralised oracle per ADR.
6. **Anchor**: every account is checked (owner, signer, `has_one`, seeds and bump for PDAs);
   no unchecked `AccountInfo`; close accounts by zeroing and transferring lamports
   (`close =`).
7. **Front-running and MEV** are considered for every function whose result depends on order
   (slippage limits, deadlines, commit-reveal).
8. **Events** for every state change an off-chain indexer needs.
9. **Dependencies** only audited libraries pinned by version (OpenZeppelin Contracts, Solmate,
   Anchor); no copy-pasted unaudited code.
10. **No mainnet deploy without an external audit** (profile `smart-contract` → *Release*): the
    owner confirms the audit report path at acceptance.

## Required tests
- `RT:smart-contract/contract-security/unit` — unit tests of every external function, including
  every revert path with its error.
- `RT:smart-contract/contract-security/fuzz` — fuzz tests of every function that takes amounts
  or addresses (Foundry `testFuzz_*`, Trident or proptest for Anchor).
- `RT:smart-contract/contract-security/invariants` — invariant tests (Foundry `invariant_*`
  with handlers): total supply equals the sum of balances, the contract's token balance covers
  its liabilities, no role escalation.
- `RT:smart-contract/contract-security/access-control` — every privileged function reverts for
  a caller without the role.
- `RT:smart-contract/contract-security/reentrancy` — a malicious receiver re-entering a
  value-moving function fails.
- `RT:smart-contract/contract-security/fork` — fork tests against a pinned mainnet block for
  every integration with a deployed protocol or token (`forge test --fork-url … --fork-block-number …`).

## Tooling
- Slither (`slither .` in `make -f .claude/gh/gh.mk lint`, findings triaged; accepted ones in
  `.claude/gh/suppressions.txt` with an ADR), solhint, `forge fmt --check`.
- Aderyn or Mythril optionally; `cargo clippy` and Anchor's account checks for Solana.
- Rules 5, 7: review only, plus `security-auditor` in the security step (always on for this
  profile).

## Review checklist
- Every state-changing function has access control and follows checks-effects-interactions.
- Every `unchecked` block is justified.
- Every external call's return value is handled.
- New oracle use checks staleness.
