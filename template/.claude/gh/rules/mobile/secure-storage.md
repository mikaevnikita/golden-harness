# Rule pack: secure storage on device

For mobile and desktop apps that keep tokens, keys or personal data on the device.
Aligned with OWASP MASVS v2 MASVS-STORAGE and MASVS-CRYPTO (https://mas.owasp.org/MASVS/).

## Rules
1. **Tokens, keys and secrets** live only in the Keychain (iOS) / Keystore-backed storage
   (Android: EncryptedSharedPreferences or DataStore with a Keystore key) / the OS credential
   store (desktop: Keychain, Credential Manager, libsecret). Never in plain preferences,
   files, SQLite or logs.
2. **Access class**: the narrowest that works (`kSecAttrAccessibleWhenUnlockedThisDeviceOnly`
   or similar; no iCloud sync of auth tokens unless an ADR says so).
3. **Personal data at rest** in the local database is encrypted when the specs class it as
   sensitive (SQLCipher or the platform's file protection).
4. **Nothing sensitive in** screenshots in the app switcher (blur sensitive screens), the
   clipboard (expire it), backups (exclude), logs, crash reports or analytics events.
5. **Sign-out wipes** tokens and the user's local data.
6. **Biometrics** gate a Keystore/Keychain key (`setUserAuthenticationRequired`,
   `.biometryCurrentSet`), not a boolean in app code.

## Required tests
- `RT:mobile/secure-storage/token-in-keystore` — after sign-in the token is not readable from
  plain preferences or files (instrumented test reading the app sandbox).
- `RT:mobile/secure-storage/signout-wipes` — after sign-out no token or user data remains.
- `RT:mobile/secure-storage/no-secrets-in-logs` — logs and analytics events of the key flows
  hold no token or personal field.

## Tooling
- MobSF static scan in the security step; Android Lint security checks; SwiftLint custom rules
  banning `UserDefaults` for keys named like tokens.
- Otherwise review only.

## Review checklist
- No token or key in preferences, files or logs.
- Sensitive screens hidden in the app switcher.
- Sign-out clears everything.
