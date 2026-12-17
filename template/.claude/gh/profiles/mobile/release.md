# Profile mobile: Release

Signed builds from CI only (certificates and keystores in CI secrets or Play App Signing).
Version and build number from the tag. Internal testing (TestFlight, Play internal track), then
a phased rollout (App Store phased release, Play staged rollout) with crash-free monitoring.
Store listing, privacy declarations and release notes updated (`.claude/gh/rules/mobile/store-policies.md`).
Rollback is a halted rollout plus a flag. A binary cannot be pulled back from devices.
