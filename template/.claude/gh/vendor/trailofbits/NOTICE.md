# Vendored Trail of Bits plugins

Unmodified copies of plugins from https://github.com/trailofbits/skills, licensed CC-BY-SA-4.0
(see LICENSE). Copyright Trail of Bits and the authors named in each plugin.
Only `.claude-plugin/marketplace.json` in this folder was written for vendoring.
Left out: the upstream `tests/` folders of insecure-defaults, static-analysis and entry-point-analyzer
(test harnesses and fixtures with deliberately insecure code and fake secrets, which would trip
scanners in user projects; `SOURCES.json` excludes them).

| Plugin | Version | Upstream commit | How the workflow uses it |
|---|---|---|---|
| insecure-defaults | 2.0.3 | 149d7b21f4067765b82e67029730b42d228ef4b4 | plugin, on only while the security step runs (`gh_quality.py plugins`) |
| sharp-edges | 1.1.3 | 149d7b21f4067765b82e67029730b42d228ef4b4 | plugin, on only while the security step runs (`gh_quality.py plugins`) |
| static-analysis | 1.5.1 | 149d7b21f4067765b82e67029730b42d228ef4b4 | plugin, on only while the security step runs (`gh_quality.py plugins`) |
| fp-check | 1.0.5 | 149d7b21f4067765b82e67029730b42d228ef4b4 | **plugin off** (its global Stop/SubagentStop prompt hooks loop); the method is read as files by build:security |
| building-secure-contracts | 1.2.2 | c8b882174a4a67ef0ff56ea9eb1f02fd62e764e5 | not a plugin: read as files by the `smart-contracts` security kit (`.claude/gh/security-kits.md`) |
| entry-point-analyzer | 2.0.0 | c8b882174a4a67ef0ff56ea9eb1f02fd62e764e5 | not a plugin: read as files by the `smart-contracts` security kit |

Vetted before vendoring (2026-12-13): every file read; no hooks, MCP servers or scripts in the
last two. Their install lines, on-chain/RPC calls and repo-editing steps are not followed (rules
in the kit catalogue).
To update: `vendor_update.py trailofbits <upstream> <commit> [--only plugins/<name> ...]` in the
golden-harness repository (see its CONTRIBUTING.md), read the new files in full, and check the
Version column by hand.
