# Rule pack: security baseline

For every component. The short list every project follows; profile and domain packs add to it.
Summarises OWASP ASVS 4.0.3 level 1 (https://owasp.org/www-project-application-security-verification-standard/)
in the parts that apply to most code; the standard itself is not fetched at run time.

## Rules
1. **Secrets never in code, logs, tests or the repository.** They come from the environment or
   the approved secret store; a missing secret fails start-up (no fallback default).
2. **Validate all input from outside** (requests, files, messages, deep links, IPC) at the
   boundary, by allow-list: type, length, range, format. Reject, do not repair.
3. **Deny by default.** Every operation checks who may do it (authorisation) on the server
   side; a client-side check is only for the user's convenience.
4. **Fail closed.** An error in a security check refuses the operation; no catch-all that
   continues.
5. **Use the platform's crypto and auth libraries.** No hand-written crypto, token formats or
   password hashing; passwords with an approved slow hash (Argon2id, bcrypt, scrypt).
6. **Dependencies** come from the approved stack, pinned with a lock file, and pass the
   dependency audit.
7. **Least privilege** for service accounts, database users, tokens and app permissions.
8. **Errors shown to users carry no internals** (stack traces, SQL, file paths, versions).

## Required tests
- `RT:common/security-baseline/input-rejected` — malformed, oversized and unexpected input is
  rejected at the boundary and changes nothing.
- `RT:common/security-baseline/authz-denied` — every protected operation refuses a caller
  without the right, and the refusal changes nothing.
- `RT:common/security-baseline/missing-secret-fails` — a missing required secret stops
  start-up with a clear error.

## Tooling
- Rule 1: secret scanning in `gate-release` (`release_clean.py check`) and the Trail of Bits
  `insecure-defaults` audit in the security step.
- Rule 5: Semgrep (`static-analysis` plugin) and the `sharp-edges` skill on the change.
- Rule 6: the dependency audit tool of the stack (`pip-audit`, `govulncheck`, `npm audit`,
  `cargo audit`, OWASP Dependency-Check).
- Rules 2–4, 7–8: review only (`reviewer`, `security-auditor`).

## Review checklist
- No secret, key or token literal in the diff (tests use obviously fake values).
- Every new input path validates at the boundary.
- Every new operation names who may do it, checked on the server.
- No new dependency outside *Approved stack*.
