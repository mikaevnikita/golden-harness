# Profile mobile: Design topics

Design part 1, topic 4:
- **Design system and tokens**, following platform guidelines (`.claude/gh/rules/mobile/platform-guidelines.md`);
  Figma through a Figma MCP server when available.
- **Screens, navigation and deep links** — the navigation graph and each link's parameters.
- **Clickable prototype** of the key screens with all states (HTML at phone size, or a build
  in a simulator), in `notes/prototype/`, shown at the **plan review**; the reference for snapshot
  baselines and `ui-reviewer`.
- **Offline and sync** — the local schema, the sync and conflict rule (ADR), the idempotency
  keys of queued writes.
- **Lifecycle and permissions** — background work, process death and restoration, each
  permission's prompt moment.
- **API compatibility** — which contract changes are additive; the minimum supported version
  and the forced-update rule.
