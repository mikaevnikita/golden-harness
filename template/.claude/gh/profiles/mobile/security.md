# Profile mobile: Security

`.claude/gh/rules/common/security-baseline.md`, `.claude/gh/rules/mobile/security.md` (OWASP MASVS),
`.claude/gh/rules/mobile/secure-storage.md`. Trust boundary: the device and everything on it; the
backend never trusts the app. Threats: token theft from storage or backups, malicious deep
links, man-in-the-middle, repackaged apps, old vulnerable versions in the field.
