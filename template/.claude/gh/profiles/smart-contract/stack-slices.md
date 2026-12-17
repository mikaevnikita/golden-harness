# Profile smart-contract: Stack slices

Round 1 is the **chain and language**: Solidity + Foundry (EVM: Ethereum, L2s, other EVM
chains) or Rust + Anchor (Solana); others (Vyper, Move, CosmWasm) only with an ADR. Then:
1. compiler version, pinned (solc / Rust toolchain + Anchor CLI) and the EVM version / target;
2. libraries (OpenZeppelin Contracts or Upgradeable, Solmate/Solady; Anchor SPL);
3. upgradeability pattern (immutable, transparent, UUPS, beacon, diamond; Solana upgrade
   authority): **an ADR in the first change** (`.claude/gh/rules/smart-contract/upgrades-deploy.md`);
4. access control and admin (Ownable2Step, AccessControl, a multisig such as Safe, a timelock);
5. oracles and external protocols (Chainlink, Pyth, Uniswap TWAP…);
6. test framework: Foundry (`forge test`, fuzz, invariant, fork) or Anchor/Bankrun/LiteSVM
   with Trident for fuzzing;
7. static analysis: Slither, Aderyn, solhint; `cargo clippy` and anchor checks;
8. formal verification or symbolic execution, if the value at risk justifies it (Certora,
   Halmos, Kontrol);
9. gas reporting and snapshots (`forge snapshot`, `--gas-report`);
10. deploy and verification (`forge script`, block explorer verification, Anchor deploy);
11. client bindings for the `web` or `worker` component (wagmi/viem, typechain, the Anchor
    TS client);
12. RPC providers and node access for tests (fork URLs) and deploys;
13. key management for deploy and admin (hardware wallet, KMS, multisig).
