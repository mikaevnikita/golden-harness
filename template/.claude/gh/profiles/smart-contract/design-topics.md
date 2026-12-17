# Profile smart-contract: Design topics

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
