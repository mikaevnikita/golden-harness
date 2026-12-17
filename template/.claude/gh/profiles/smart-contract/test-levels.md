# Profile smart-contract: Test levels

| Level | Tested by | Threshold |
|---|---|---|
| unit | `forge test` / Anchor tests per external function, every revert path | `tests.coverage_domain` (line + branch with `forge coverage`), `tests.mutation` (Gambit, vertigo-rs, slither-mutate) |
| fuzz | Foundry `testFuzz_*` with bounded inputs; Trident / proptest | per test plan; scenario IDs apply |
| invariant | Foundry `invariant_*` with handlers and ghost variables | every invariant in `design.md`; scenario IDs apply |
| fork | tests against a pinned mainnet block for every integration with a deployed protocol | when `tests.integration = yes` |
| system | deploy script on a local node (anvil / solana-test-validator) plus scenario scripts through the ABI | when `stages.autotests = yes` |
| gas | gas snapshot against the budgets | when `stages.load = yes` |
