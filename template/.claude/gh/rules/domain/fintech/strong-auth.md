# Rule pack: strong authentication

For components with user accounts that control money or sensitive data. Summarises NIST SP
800-63B (rev. 4 draft / 2017 final, https://pages.nist.gov/800-63-4/) and the PSD2 Regulatory
Technical Standards on strong customer authentication (EU 2018/389), not fetched at run time.

## Rules
1. **Second factor** (TOTP, WebAuthn/passkeys, push in the app) for sign-in where the specs
   ask, and always for sensitive operations; SMS only as a fallback with an ADR.
2. **SCA for payments** where PSD2 applies: two independent factors and dynamic linking (the
   code is bound to the amount and the payee); exemptions are an ADR.
3. **Step-up for sensitive operations**: changing the password, e-mail, phone or 2FA device,
   adding a payee, raising a limit, withdrawing — re-authentication within a short window, even
   in an active session.
4. **Rate limits and lockout** on sign-in, code entry, password reset and step-up, per account
   and per source; with a delay or temporary lock, not a permanent one an attacker can trigger.
5. **Four-eyes for critical settings**: changing limits, fee tables, sanctions clearance, admin
   roles or payout destinations needs a second authorised person to approve; the requester
   cannot approve their own request.
6. **Sessions**: short-lived, rotated on privilege change, revocable (sign out everywhere);
   a new device or location is notified.
7. **Recovery** is as strong as sign-in (no "security questions"); it notifies the user and may
   delay sensitive operations.

## Required tests
- `RT:domain/fintech/strong-auth/step-up-required` — each sensitive operation without fresh
  re-authentication is refused.
- `RT:domain/fintech/strong-auth/rate-limit` — repeated wrong codes or passwords hit the limit
  and are delayed or locked as the specs say.
- `RT:domain/fintech/strong-auth/four-eyes` — a critical setting change takes effect only after
  a second person approves; self-approval is refused.
- `RT:domain/fintech/strong-auth/dynamic-linking` — when SCA applies, a code for one amount or
  payee does not authorise another.
- `RT:domain/fintech/strong-auth/session-rotation` — the session id changes after sign-in and
  privilege change; revoked sessions are refused.

## Tooling
Review only, plus the required tests and `security-auditor` (always on with this pack).

## Review checklist
- Every sensitive operation names its step-up.
- Rate limits on every authentication input.
- Critical settings go through the approval flow.
