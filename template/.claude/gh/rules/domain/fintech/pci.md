# Rule pack: card data (PCI DSS)

For components that touch payment cards. Summarises PCI DSS v4.0.1
(https://www.pcisecuritystandards.org/document_library/), not fetched at run time; the
compliance level and the assessor are the owner's input.

## Rules
1. **Never store the CVV/CVC** or full track / PIN data, not even encrypted, not even
   temporarily in logs or queues.
2. **Do not store the PAN.** Use the provider's tokenisation (hosted fields, payment page,
   SDK) so the card number never reaches our servers; keep only the token, the last four
   digits, brand and expiry month/year.
3. **Minimal scope**: the components that could see card data are listed in
   `openspec/security-model.md`; everything else is designed to stay out of PCI scope (no
   card fields in our forms, no proxying of card data).
4. **If a PAN must pass through** (an ADR and the owner's explicit decision): encrypted in
   transit and at rest with keys in a KMS/HSM, masked when shown (first 6 / last 4 at most),
   in a segmented environment, and the scope grows accordingly.
5. **Logs, analytics, error reports and test fixtures** never contain card numbers; use the
   providers' test card numbers only.
6. **Third-party scripts on payment pages** are inventoried and integrity-checked (PCI DSS
   6.4.3, 11.6.1).

## Required tests
- `RT:domain/fintech/pci/no-pan-stored` — after a payment, no column, log line or message
  contains a PAN pattern (Luhn-valid 13–19 digit sequence) or a CVV field.
- `RT:domain/fintech/pci/tokenised-flow` — the payment flow sends only the provider token to
  our API (E2E or contract test against the provider sandbox).

## Tooling
- A PAN detector in secret scanning (`gate-release`) and log tests; Semgrep rule for card
  field names in server-side models.
- Otherwise review only; `security-auditor` always on.

## Review checklist
- No card number or CVV field in any model, log or fixture.
- Card input only in the provider's hosted fields or SDK.
- New payment-page scripts inventoried.
