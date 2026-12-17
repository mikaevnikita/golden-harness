# Profile game: Security

`.claude/gh/rules/common/security-baseline.md`. For online games: the server is authoritative, client
messages are validated like any external input, saves and the economy are not trusted from the
client, store receipts are verified on the server. Threats: cheating (memory editing, speed
hacks, packet tampering), save tampering, piracy (an ADR on what is worth defending).
