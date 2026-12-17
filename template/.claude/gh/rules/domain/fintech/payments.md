# Rule pack: payments

For components that accept, send, refund or track payments through a provider (card acquirer,
bank transfer, wallet). Requires `money-ledger.md` and `common/external-integrations.md`.
Enabling any `domain/fintech` pack makes `stages.security = yes` mandatory (`gate-quality`).

## Rules
1. **An explicit payment state machine** in the domain: the states (e.g. `created →
   authorised → captured → settled`, plus `failed`, `cancelled`, `refunded`,
   `partially_refunded`, `charged_back`) and the allowed transitions are listed in `design.md`
   and enforced in one place. A disallowed transition is refused and logged, never applied.
2. **Idempotency end to end**: every payment request from the client carries an idempotency
   key, stored with a unique constraint; the same key returns the first result. The key is
   passed to the provider. It comes from the payment's meaning (the order or payout id), not
   the attempt; the same key with another amount, currency or payee is refused; a duplicate
   while the first is in flight never creates a second payment; keys are kept at least as
   long as a retry or a dead-letter replay can resend the request (`backend/http-api.md`
   rules 5–8).
3. **Provider webhooks** follow `external-integrations.md` (signature, replay,
   out-of-order). The final state comes from the provider's confirmed event or a status query,
   never from the client's redirect alone.
4. **Reconciliation with provider statements**: a scheduled job matches our payments and ledger
   to the provider's settlement report daily; every mismatch is recorded as a break with a
   reason and is visible to operations. Breaks are never auto-"fixed" by editing history.
5. **Refunds and chargebacks** are new ledger transactions linked to the original payment;
   the refunded total never exceeds the captured amount; chargeback disputes have their own
   states and deadlines.
6. **Amounts and currency** are fixed at creation; a later step never changes them silently.
   Currency rules come from `fx-precision.md`.
7. **Timeouts are unknown outcomes**, not failures: a timed-out call is resolved by a status
   query or the webhook before the payment is retried or shown as failed.
8. Every state change writes an audit record (who or what, when, from, to, why).

## Required tests
- `RT:domain/fintech/payments/state-machine` — every allowed transition succeeds; every other
  transition is refused (table-driven over all state pairs).
- `RT:domain/fintech/payments/idempotent-request` — the same idempotency key twice creates one
  payment and returns the same result, also when sent in parallel.
- `RT:domain/fintech/payments/webhook-final-state` — the redirect alone does not mark a
  payment paid; the signed webhook or status query does.
- `RT:domain/fintech/payments/timeout-unknown` — a provider timeout leaves the payment pending
  and is resolved by the status query, not retried blindly.
- `RT:domain/fintech/payments/reconciliation-breaks` — a provider statement with a missing,
  extra and different-amount line produces three breaks and changes no ledger row.
- `RT:domain/fintech/payments/refund-bounds` — refunds above the captured amount are refused;
  partial refunds add up.

## Tooling
Review only, plus the required tests and the provider sandbox contract tests from
`external-integrations.md`.

## Review checklist
- Transitions only through the state machine.
- Idempotency key stored with a unique constraint and passed to the provider.
- Final state never from the client redirect.
- Reconciliation job exists and reports breaks.
