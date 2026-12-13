# Rule pack: mobile security (OWASP MASVS)

For mobile apps. Summarises OWASP MASVS v2.1 (https://mas.owasp.org/MASVS/) at the level of
MAS-L1 plus the network and platform controls; the standard is not fetched at run time. Storage
is in `secure-storage.md`.

## Rules
1. **MASVS-NETWORK**: TLS only; no cleartext (ATS on; `usesCleartextTraffic=false`); no custom
   trust managers that accept everything. Certificate pinning only with an ADR and a rotation
   plan.
2. **MASVS-AUTH**: the server decides authentication and authorisation; tokens are short-lived
   with refresh; local biometrics unlock a key, not a flag.
3. **MASVS-PLATFORM**: exported components, deep links and universal/app links validate their
   input like any external input; WebViews have JavaScript off unless needed and never load
   untrusted content with a JS bridge.
4. **MASVS-CODE**: dependencies from the approved stack, audited; the app checks a minimum
   supported version from the server and can force an update.
5. **MASVS-RESILIENCE** (only when the specs ask: fintech, anti-cheat): root/jailbreak and
   tamper detection, Play Integrity / App Attest; never the only defence.
6. **MASVS-PRIVACY**: collect the minimum; analytics without personal data unless consented.

## Required tests
- `RT:mobile/security/deep-link-validation` — a deep link with malformed or hostile
  parameters is rejected and opens nothing sensitive.
- `RT:mobile/security/no-cleartext` — the build's network config forbids cleartext (a
  configuration test or a lint rule in CI).
- `RT:mobile/security/force-update` — an app below the server's minimum version is blocked
  with an update prompt.

## Tooling
- MobSF static scan; Android Lint security rules; Semgrep mobile rules.
- Otherwise review only.

## Review checklist
- Deep link and exported component inputs validated.
- No cleartext exceptions, no trust-all code.
- WebView settings minimal.
