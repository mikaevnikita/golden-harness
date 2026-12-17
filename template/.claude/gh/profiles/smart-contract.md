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

## Sections
One file per section; a step reads only the sections it needs.

| Section | File |
|---|---|
| Architecture | `.claude/gh/profiles/smart-contract/architecture.md` |
| Stack slices | `.claude/gh/profiles/smart-contract/stack-slices.md` |
| Shape additions | `.claude/gh/profiles/smart-contract/shape-additions.md` |
| Design topics | `.claude/gh/profiles/smart-contract/design-topics.md` |
| Test levels | `.claude/gh/profiles/smart-contract/test-levels.md` |
| Quality keys meaning | `.claude/gh/profiles/smart-contract/quality-keys.md` |
| Observability | `.claude/gh/profiles/smart-contract/observability.md` |
| Security | `.claude/gh/profiles/smart-contract/security.md` |
| Try it / Demo | `.claude/gh/profiles/smart-contract/try-it.md` |
| Release | `.claude/gh/profiles/smart-contract/release.md` |
| PR checklist | `.claude/gh/profiles/smart-contract/pr-checklist.md` |
| Waves | `.claude/gh/profiles/smart-contract/waves.md` |

## Default rule packs
`common/security-baseline`, `smart-contract/contract-security`,
`smart-contract/upgrades-deploy`, `domain/crypto/chain-amounts`, `domain/crypto/addresses`,
`domain/crypto/key-management`. Enabling the `domain/crypto` packs makes
`stages.security = yes` mandatory (`gate-quality`).
