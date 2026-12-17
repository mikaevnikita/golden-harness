# Profile web: Security

`.claude/gh/rules/common/security-baseline.md` plus `.claude/gh/rules/web/web-security.md`. Trust boundary: the
browser is the user's machine, so nothing in it is secret. Threats to name: XSS, CSRF, token
theft, open redirects, clickjacking, supply-chain scripts.
