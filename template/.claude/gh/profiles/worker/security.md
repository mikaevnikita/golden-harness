# Profile worker: Security

`.claude/gh/rules/common/security-baseline.md`, `.claude/gh/rules/common/external-integrations.md`. Trust boundary:
every message is external input, even from our own services, and is validated against its
schema. Threats: poison messages, replay, credential leakage to providers, unbounded batch
sizes.
