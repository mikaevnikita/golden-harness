# Profile smart-contract: Architecture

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
