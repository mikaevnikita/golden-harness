# Rule pack: forms

For UI components with forms (web; mobile and desktop list it too when they have forms).

## Rules
1. **Validation mirrors the contract**: the client schema is generated from, or checked
   against, `api/openapi.yaml` (same required fields, lengths, formats, enums). The server
   still validates; client validation is a convenience.
2. **One schema library** (approved stack: e.g. Zod, Valibot, Yup) for client validation; no
   ad hoc checks scattered in components.
3. **Errors at the field**: shown next to the field, linked with `aria-describedby`, announced;
   a summary at the top for long forms; focus moves to the first error on submit.
4. **Server errors map to fields** when the contract's error body names the field; otherwise a
   form-level message.
5. **Validate on blur and on submit**, not on every keystroke for fields still being typed.
6. **Input types and autocomplete** attributes are correct (`email`, `tel`, `one-time-code`,
   `current-password`), so mobile keyboards and password managers work.
7. **Amounts, dates and numbers** are parsed by the same rules as the server (strings in, no
   float for money; `domain/fintech/money-ledger.md` when enabled); formatting follows the
   user's locale.
8. Unsaved changes are not lost silently: leaving a dirty form warns, or the draft is kept.

## Required tests
- `RT:web/forms/contract-validation` — for every field: the contract's limits accepted at the
  edge, rejected one past it, with the field's message.
- `RT:web/forms/server-error-mapping` — a server validation error appears at the field it
  names.
- `RT:web/forms/focus-first-error` — submit with errors moves focus to the first one.

## Tooling
- The generated client or schema (openapi-typescript, orval, openapi-zod-client) keeps the
  form schema in step with the contract; a contract change fails type checking.
- `eslint-plugin-jsx-a11y` `label-has-associated-control`.
- Rules 5–8: review only.

## Review checklist
- Form schema comes from or matches the contract.
- Every field has a label, an error slot and the right input type.
- No money parsed with `parseFloat`.
