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

## Required tests
- `RT:backend/http-api/contract-conformance` — every endpoint's status codes and bodies match
  the contract, including error bodies.
- `RT:backend/http-api/malformed-input` — malformed JSON, wrong types, `null`, missing and
  unknown fields, size limits.

## Tooling
- Rule 1–2: the contract linter (`make -f .claude/gh/gh.mk contract`) and contract tests (e.g. Schemathesis, or
  response validation against `api/openapi.yaml` in the interface tests).
- Rule 3: the `insecure-defaults` audit in the security step.
- Rule 4: Semgrep SQL-injection rules (`static-analysis` plugin), the linter's security rules
  (ruff `S608`, gosec `G201/G202`); otherwise review only.

## Review checklist
- Every new endpoint is in `api/openapi.yaml` and its handler validates per the contract.
- Error mapping is central; no exception text in a response.
- No SQL string built from input.
