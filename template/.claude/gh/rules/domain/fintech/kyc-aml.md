# Rule pack: KYC and AML

For components that onboard customers, verify identity, screen against sanctions or monitor
transactions. Summarises the FATF Recommendations (2012, updated 2023,
https://www.fatf-gafi.org/en/publications/Fatfrecommendations/Fatf-recommendations.html) at the
level a product team implements; the legal requirements of the owner's jurisdiction are the
owner's input in shape, not assumed here.

## Rules
1. **Verification states are a state machine** (e.g. `unverified → pending → verified`,
   `rejected`, `needs_more_info`, `expired`), with the allowed transitions in `design.md`; a
   verification has a level (tiers) and an expiry where the specs say.
2. **Limits by verification level** are enforced on the server in the same transaction as the
   operation (per operation, per day, per month), and the limit values are configuration with
   an audit trail.
3. **Sanctions and PEP screening** at onboarding and on every list update (re-screening);
   payments to and from screened parties are screened as the specs say. A potential match
   blocks the operation until a person clears it (four-eyes per `strong-auth.md`).
4. **Immutable audit**: every decision (automatic or by a person) is an append-only record with
   who, when, inputs (or their hash), result and reason; never updated or deleted.
5. **Erasure vs retention**: a right-to-erasure request (GDPR art. 17) conflicts with AML
   record-keeping (typically 5 years after the relationship ends). The resolution is an ADR in
   the first change: what is kept, for how long, where (separate restricted store), and what is
   erased or pseudonymised.
6. **Identity documents and biometrics** live with the vendor or in an encrypted store with
   strict access; only references and results in the main database.
7. **Transaction monitoring rules** (thresholds, velocity, structuring) are versioned
   configuration; an alert creates a case, never an automatic silent block without a reason
   code.
8. **No tipping-off**: the user-facing message for a blocked operation never reveals a
   suspicion or a sanctions hit.

## Required tests
- `RT:domain/fintech/kyc-aml/verification-state-machine` — allowed and refused transitions of
  verification states.
- `RT:domain/fintech/kyc-aml/limits-by-level` — operations at, below and above each level's
  limits, including cumulative daily/monthly limits under concurrency.
- `RT:domain/fintech/kyc-aml/screening-blocks` — a potential sanctions match blocks the
  operation until cleared by a second person.
- `RT:domain/fintech/kyc-aml/audit-immutable` — audit records cannot be updated or deleted
  through the application or the database grants.
- `RT:domain/fintech/kyc-aml/erasure-keeps-retained` — an erasure request removes or
  pseudonymises what the ADR says and keeps what it retains.

## Tooling
Review only, plus the required tests and `security-auditor` (always on with this pack).

## Review checklist
- Limits checked on the server under lock.
- Every decision writes an audit record.
- No user-facing message reveals screening results.
- Erasure follows the ADR.
