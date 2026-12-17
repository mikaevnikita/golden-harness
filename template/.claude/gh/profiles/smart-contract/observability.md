# Profile smart-contract: Observability

Events for every state change an indexer or monitor needs (`.claude/gh/rules/smart-contract/contract-security.md`
rule 8). Off-chain monitoring (Tenderly, OpenZeppelin Defender/Monitor, Forta, an own `worker`)
watches admin calls, large transfers, paused state and invariant breaches. "Health" is the
invariant monitors staying green.
