# Profile: smart-contract

On-chain programs: Solidity contracts with Foundry on EVM chains, or Rust programs with Anchor
on Solana.

## When
- The component is deployed to a blockchain and holds or moves value, or encodes rules other
  parties rely on.
- Off-chain parts (an indexer, a relayer, a keeper) are a `worker` component. The UI is a
  `web` component. Both talk to the contracts through the ABI/IDL, which plays the role of
  `api/openapi.yaml` (generated bindings: wagmi/viem codegen, typechain, abigen, the Anchor
  IDL client). Its approved snapshot lives under `api/` (e.g. `api/abi/<Contract>.json`), like
  every contract file.

## Architecture
On-chain code is small and flat. Layers are replaced by these rules:

| Part | Contains | May use |
|---|---|---|
| core contracts / program instructions | state, invariants, external functions | audited libraries pinned by version (OpenZeppelin, Solmate, Anchor, SPL) |
| libraries | pure functions (math, encoding) | nothing stateful |
| interfaces / IDL | the external surface other contracts and clients use | — |
| periphery | routers, helpers, view aggregators; hold no funds unless the design says so | core through interfaces |
| scripts | deploy, upgrade, admin operations (`script/`, Anchor `migrations/`) | everything, never deployed |

The ABI/IDL is the contract. Changing an external function's signature or events is a
contract change, decided in design.

## Stack slices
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

## Shape additions
The second pass asks about behaviour that has consequences on chain:
- who may call each function, and who may change parameters or upgrade (roles as behaviour);
- what happens to funds in every failure and pause case;
- limits and economic parameters (fees, caps, slippage, deadlines) with their numbers;
- the value expected at risk (it sizes the audit and the verification effort);
- which chains and networks; what must be immutable for users to trust it.

## Design topics
Design part 1, topic 4:
- **Storage layout and state** — variables, mappings, packing; for upgradeable contracts the
  layout rule (append only, ERC-7201).
- **External surface (ABI/IDL)** — every external function with access control, events and
  custom errors. This is the contract, reviewed like `api/openapi.yaml`.
- **Invariants** — written as sentences and as invariant tests (supply equals the sum of
  balances, the contract's balance covers liabilities). They become `INV-n` in
  `openspec/security-model.md`.
- **Upgradeability and admin** — the ADR: pattern, who upgrades, timelock, emergency pause.
- **Gas budgets** — a number per external function users call often.
- **Deploy plan** — scripts, networks, order, verification, the deployments file.

## Test levels

| Level | Tested by | Threshold |
|---|---|---|
| unit | `forge test` / Anchor tests per external function, every revert path | `tests.coverage_domain` (line + branch with `forge coverage`), `tests.mutation` (Gambit, vertigo-rs, slither-mutate) |
| fuzz | Foundry `testFuzz_*` with bounded inputs; Trident / proptest | per test plan; scenario IDs apply |
| invariant | Foundry `invariant_*` with handlers and ghost variables | every invariant in `design.md`; scenario IDs apply |
| fork | tests against a pinned mainnet block for every integration with a deployed protocol | when `tests.integration = yes` |
| system | deploy script on a local node (anvil / solana-test-validator) plus scenario scripts through the ABI | when `stages.autotests = yes` |
| gas | gas snapshot against the budgets | when `stages.load = yes` |

## Quality keys meaning
- `tests.scope`: `domain` = the core contracts; `all` = periphery and libraries too.
- `tests.coverage_domain`: line + branch of core contracts (`forge coverage`); 100 % is the
  norm.
- `tests.mutation`: mutation score of core contracts; recommend 80 or more.
- `tests.integration`: fork tests against real deployed protocols at a pinned block.
- `stages.security`: **always `yes`**: Slither plus `security-auditor` in the security step. The
  external audit is a separate release requirement (below), not this stage.
- `stages.autotests`: black-box scenario scripts through the ABI against a local node after
  running the real deploy script.
- `stages.load`: **gas budgets** per external function (`forge snapshot --check`).
- `process.tdd_cycle`: as in WORKFLOW.md.

## Observability
Events for every state change an indexer or monitor needs (`.claude/gh/rules/smart-contract/contract-security.md`
rule 8). Off-chain monitoring (Tenderly, OpenZeppelin Defender/Monitor, Forta, an own `worker`)
watches admin calls, large transfers, paused state and invariant breaches. "Health" is the
invariant monitors staying green.

## Security
`.claude/gh/rules/common/security-baseline.md`, `.claude/gh/rules/smart-contract/contract-security.md`,
`.claude/gh/rules/smart-contract/upgrades-deploy.md`, and `.claude/gh/rules/domain/crypto/*` for amounts, keys and
addresses. Threats: reentrancy, access control gaps, oracle and price manipulation (flash
loans), front-running/MEV, upgrade or admin key compromise, signature replay across chains,
integer edge cases, griefing and denial of service with gas.

## Try it / Demo
- Demo lines: a call and its on-chain result (`Demo: deposit 100 USDC on the local fork →
  Deposited event, the vault share balance is 100`).
- "Try it" at acceptance: `anvil` (or `solana-test-validator`), the deploy script, and 1–3 `cast` /
  client calls with the expected results; the testnet addresses when deployed there.

## Release
1. Deploy to a testnet with the same scripts, verify the source, run the smoke scenarios.
2. **External audit before any mainnet deploy.** An independent auditor reviews the exact
   commit to be deployed. Every finding is fixed (through `/gh-fix`, reviewed again) or
   accepted by the owner and recorded in an ADR (the finding and why we accept it). At acceptance the owner **confirms the audit report path**
   (`docs/release/<change>/audit/<auditor>-<date>.pdf` or a link) and that the audited commit
   equals the deployed one. Without that confirmation the release may go to testnets only.
   This is a release requirement the owner confirms (`/gh-release` step 6); no gate code
   checks it.
   Before it, `/gh-release` writes `docs/release/<change>/audit-package.md` for the auditors
   (goals, scope, build steps, frozen commit, actors, assumptions, open points) from the
   Trail of Bits `audit-prep-assistant` checklist (`.claude/gh/security-kits.md` →
   `smart-contracts`); it changes no code.
3. Mainnet deploy from the scripts, with keys in a hardware wallet, KMS or multisig. Source
   verification follows, then the deployments file is updated, and admin roles move to the
   multisig or timelock.
4. Monitoring is on before funds arrive. A bug bounty is recommended for value at risk.

## PR checklist

Added to the *Checklist* of the PR description (`.claude/gh/pr-template.md`), each only when it
applies and is true:
- Storage layout compatible with the deployed version (or a new deployment, named).
- External audit done before mainnet (report linked), else "testnet only".
- Privileged functions and their roles named in *What changed*.

## Waves

Hints for build mode waves, for `skeleton-builder` (or adoption) and `planner`: examples of what to look for in this repository, not a list to follow.

- Foundation task: the storage layout, interfaces shared by contracts, deployment scripts and
  their config, generated bindings, shared libraries.
- Merge configuration: generated ABIs and bindings get `gh-regen=<target>`; the storage
  layout of an upgradeable contract is never merged by two tasks of one wave.

## Default rule packs
`common/security-baseline`, `smart-contract/contract-security`,
`smart-contract/upgrades-deploy`, `domain/crypto/chain-amounts`, `domain/crypto/addresses`,
`domain/crypto/key-management`. Enabling the `domain/crypto` packs makes
`stages.security = yes` mandatory (`gate-quality`).
