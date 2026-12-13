# Rule pack: web security

For web UI components (SPA, SSR, SSG). Summarises the OWASP Cheat Sheet Series (XSS
Prevention, Content Security Policy, CSRF Prevention, HTML5 Security;
https://cheatsheetseries.owasp.org/), not fetched at run time.

## Rules
1. **No raw HTML from data.** Rely on the framework's escaping; `dangerouslySetInnerHTML`,
   `v-html`, `innerHTML`, `[innerHTML]` only with a sanitiser (DOMPurify) and an ADR.
   No `eval`, `new Function` or string `setTimeout`.
2. **Content Security Policy** without `unsafe-inline` and `unsafe-eval` for scripts (nonces or
   hashes); `frame-ancestors` set; `object-src 'none'`. Plus `Strict-Transport-Security`,
   `X-Content-Type-Options: nosniff`, `Referrer-Policy`.
3. **Token storage**: session tokens in `HttpOnly; Secure; SameSite` cookies, never in
   `localStorage` or `sessionStorage`. If a bearer token is unavoidable (third-party API), keep
   it in memory and refresh through an `HttpOnly` cookie; ADR.
4. **CSRF**: cookie-authenticated state-changing requests carry a CSRF token or rely on
   `SameSite=Lax/Strict` plus an `Origin` check, as design records.
5. **URLs from data** are checked against an allow-list of schemes (`https:`, `mailto:`);
   `javascript:` links are impossible. External links with `target="_blank"` carry
   `rel="noopener noreferrer"`.
6. **No secrets in the bundle**: everything shipped to the browser is public; only
   publishable keys in `NEXT_PUBLIC_*` / `VITE_*` style variables.
7. Third-party scripts are pinned with Subresource Integrity or self-hosted; each one is in
   *Approved stack*.
8. Authorisation lives on the server; hiding a button is not access control.

## Required tests
- `RT:web/web-security/xss-escaped` — user-provided text with HTML and script payloads renders
  as text on every screen that shows it.
- `RT:web/web-security/csp-headers` — responses carry the CSP and security headers design
  names (E2E or a server test).
- `RT:web/web-security/no-token-in-storage` — after login, `localStorage` and
  `sessionStorage` hold no session token (E2E).
- `RT:web/web-security/csrf` — a state-changing request without the CSRF token (or from a
  foreign origin) is refused.

## Tooling
- `eslint-plugin-security`, `eslint-plugin-no-unsanitized`, React's `react/no-danger` rule.
- Semgrep (`static-analysis` plugin) for DOM XSS sinks.
- Secret scanning in `gate-release` covers the bundle sources.
- Rules 2, 4, 7: review only plus the required tests.

## Review checklist
- No new HTML sink without a sanitiser and an ADR.
- No token written to web storage.
- No secret in client environment variables.
