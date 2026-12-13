# Rule pack: upgradeability and deployment

For on-chain programs. Summarises OpenZeppelin Upgrades guidance
(https://docs.openzeppelin.com/upgrades-plugins/) and Foundry scripting
(https://book.getfoundry.sh/), not fetched at run time.

## Rules
1. **Upgradeability is an ADR in the first change**: immutable, transparent proxy, UUPS, beacon,
   diamond, or (Solana) an upgrade authority / frozen program. The ADR names who can upgrade
   (multisig, timelock) and how users are warned.
2. **Storage layout** of upgradeable contracts only appends; no reordering or type changes;
   `initializer` instead of a constructor and `_disableInitializers()` in the implementation's
   constructor; storage gaps or ERC-7201 namespaced storage.
3. **Deploys are scripts** (`forge script`, Anchor deploy scripts) in the repository,
   parameterised per network, never manual console clicks. Each deploy writes the addresses
   and the commit to a versioned deployments file.
4. **Testnet first**: every release deploys to a testnet with the same script and runs the
   smoke checks before mainnet.
5. **Verification**: source verified on the block explorer in the same release step.
6. **Keys for deploy and admin** live in a hardware wallet, a KMS or the multisig; never in
   `.env` files committed or in CI logs (`domain/crypto/key-management.md` when enabled).
7. **Gas budgets** per external function are numbers in the specs; a regression beyond them
   fails the gate.

## Required tests
- `RT:smart-contract/upgrades-deploy/storage-layout` — the upgrade safety check passes against
  the last deployed version (`@openzeppelin/upgrades-core validate`, or `forge inspect …
  storageLayout` diffed in a test).
- `RT:smart-contract/upgrades-deploy/deploy-script` — the deploy script runs on a local fork
  (anvil) and the deployed system passes its smoke checks.
- `RT:smart-contract/upgrades-deploy/gas-budget` — gas snapshots (`forge snapshot --check` or
  `forge test --gas-report` against the budget) fail on a function above its budget.

## Tooling
- `forge snapshot --check` in `make -f .claude/gh/gh.mk test` or `make -f .claude/gh/gh.mk loadtests` (the profile maps `stages.load`
  to gas budgets).
- OpenZeppelin upgrades validation; Slither's upgradeability checks (`slither-check-upgradeability`).

## Review checklist
- Storage layout diff shows only appends.
- Deploy script and deployments file updated.
- No key material anywhere in the repository.
