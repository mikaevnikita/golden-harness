# Rule pack: HTTP API

For services exposing an HTTP API (profile `backend`, and a `worker` that serves an admin API).

## Rules
1. Strict request validation per the contract: required fields, types, `null`, unknown fields
   (policy decided in design), size limits (body size, number of items, string lengths).
2. Errors map centrally to status codes and a stable error body. Responses never contain
   tracebacks, exception text, SQL or driver messages.
3. Required configuration (DB URL, credentials) is read without fallback defaults and fails fast
   when missing; no hardcoded credentials outside clearly marked local-dev files.
4. Database access only with bound parameters; no SQL built from input with string formatting.

### Idempotency keys (an endpoint that changes state and may be retried)
5. The key names the operation, not the attempt (`refund:<order id>`, not a new random value
   per retry), and the server claims it atomically with a unique constraint.
6. The server stores a hash of the request body with the key; the same key with a different
   body is refused with the error the contract names and changes nothing.
7. A duplicate that arrives while the first is still running gets the answer design chose
   (409, wait, or 202), never a second run of the operation.
8. A key is kept at least as long as the longest path that can resend the request: client
   retries, queue redelivery, a dead-letter replay.

## Required tests
- `RT:backend/http-api/contract-conformance` — every endpoint's status codes and bodies match
  the contract, including error bodies.
- `RT:backend/http-api/malformed-input` — malformed JSON, wrong types, `null`, missing and
  unknown fields, size limits.
- `RT:backend/http-api/idempotency-key-reuse` — the same idempotency key with a different body
  is refused and changes nothing.
- `RT:backend/http-api/idempotency-in-flight` — two requests with one key sent in parallel run
  the operation once; the second gets the answer design chose.

## Tooling
- Rule 1–2: the contract linter (`make -f .claude/gh/gh.mk contract`) and contract tests (e.g. Schemathesis, or
  response validation against `api/openapi.yaml` in the interface tests).
- Rule 3: the `insecure-defaults` audit in the security step.
- Rule 4: Semgrep SQL-injection rules (`static-analysis` plugin), the linter's security rules
  (ruff `S608`, gosec `G201/G202`); otherwise review only.
- Rules 5–8: review only.

## Review checklist
- Every new endpoint is in `api/openapi.yaml` and its handler validates per the contract.
- Error mapping is central; no exception text in a response.
- No SQL string built from input.
- Idempotency key: built from the operation, claimed by a unique constraint, body hash
  compared, an in-flight duplicate answered as design says, retention covers the retry window.
