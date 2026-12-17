# Rule pack: external integrations

For components that call third-party services (payment providers, KYC vendors, email, maps,
chain nodes) or receive their webhooks. Concurrency and retries use library mechanisms
(WORKFLOW.md rule 6): never hand-rolled sleep loops.

## Rules

### Calls out
1. **Every call has a timeout** (connect and total), set explicitly; no library default of
   "forever".
2. **Retries through the library, with backoff and jitter**, a maximum number of attempts and
   only for errors that are safe to retry (timeouts, 5xx, 429 with `Retry-After`). Never retry
   a 4xx that means "your request is wrong".
3. **Idempotent calls.** A call that changes state at the provider carries an idempotency key
   (the provider's header or our own request id) so a retry cannot do it twice. The key is
   built from the operation (`charge:<order id>`), not the attempt: every retry of one
   operation sends the same key, two operations never share one. If the
   provider has no idempotency, design says how a duplicate is detected (ADR).
4. **Circuit breaker** (library) around a provider whose outage must not exhaust our workers;
   what the user sees while it is open is in the specs.
5. **One adapter per provider** in infrastructure behind a port; the provider's types never
   leak into the domain.
6. The provider's base URL, credentials and timeouts come from configuration; sandbox and
   production are separate configurations.

### Webhooks in
7. **Verify the signature** (HMAC or the provider's scheme) over the raw body, with a
   constant-time compare, before parsing; reject unsigned or badly signed calls.
8. **Replay protection**: reject a timestamp older than the provider's tolerance and a
   webhook id already processed (stored id, unique constraint).
9. **Out-of-order delivery**: a webhook may arrive before the call that caused it returns, or
   after a later event. The state machine accepts only allowed transitions and ignores (logs)
   stale ones; it never goes backwards.
10. Acknowledge quickly (2xx after the event is stored), process asynchronously; a failed
    processing is retried from our store, not by asking the provider to resend.

## Required tests
- `RT:common/external-integrations/timeout` — a provider that does not answer makes the call
  fail after the configured timeout, with the error the specs name.
- `RT:common/external-integrations/retry-idempotent` — a retried state-changing call sends the
  same idempotency key and causes one effect.
- `RT:common/external-integrations/no-retry-on-4xx` — a "bad request" answer is not retried.
- `RT:common/external-integrations/contract-sandbox` — contract tests against the provider's
  sandbox (or its recorded, versioned contract) for every call the adapter makes; run in CI on
  a schedule, not on every commit, when the sandbox is slow.
- `RT:common/external-integrations/webhook-signature` — an unsigned or wrongly signed webhook
  is rejected and changes nothing.
- `RT:common/external-integrations/webhook-replay` — the same webhook delivered twice is
  processed once.
- `RT:common/external-integrations/webhook-out-of-order` — an older event after a newer one
  does not move the state backwards.

## Tooling
- Rules 1–2: Semgrep rules for HTTP clients without a timeout (`static-analysis` plugin);
  otherwise review only.
- Rule 7: Semgrep for non-constant-time compares of signatures; review.
- Rules 3–6, 8–10: review only.

## Review checklist
- Every outgoing call: timeout, retry policy through the library, idempotency key where it
  changes state.
- Provider types stay in the adapter.
- Webhook handler: signature first, then replay check, then the state transition check.
