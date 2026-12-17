# Profile backend: Security

`.claude/gh/rules/common/security-baseline.md` plus `.claude/gh/rules/backend/http-api.md`. Trust boundary: every
HTTP request. Threats to name in the model: injection (SQL, header), broken object-level
authorisation (one user's id in another's request), mass assignment, missing rate limits,
SSRF in outgoing calls.
