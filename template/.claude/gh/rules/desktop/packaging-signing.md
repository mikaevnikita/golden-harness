# Rule pack: packaging, signing and auto-update

For desktop apps shipped to users. Summarises Apple notarization
(https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution),
Windows Authenticode signing
(https://learn.microsoft.com/windows/win32/seccrypto/cryptography-tools) and the update
frameworks' own guides (Sparkle, Squirrel, electron-updater, Tauri updater); not fetched at run
time.

## Rules
1. **Every shipped binary is signed**: macOS with a Developer ID certificate, hardened runtime
   and notarized (stapled); Windows with an Authenticode certificate (EV or Azure Trusted
   Signing), timestamped; Linux packages signed per format (repository GPG key, AppImage
   signature) where the channel supports it.
2. **Signing keys never in the repository**; they live in CI secrets or a cloud HSM / signing
   service; signing runs only in the release pipeline.
3. **Auto-update is secure**: updates over HTTPS, the update package signed and the signature
   verified by the app before install (Sparkle EdDSA, Tauri updater keys, electron-updater with
   code-signature check); no downgrade to an older version; a failed update keeps the old
   version working.
4. **Packages per OS** as the specs list (`.dmg`/`.pkg`, MSIX/MSI/NSIS, AppImage/deb/rpm/
   Flatpak); each built by CI on its own OS runner.
5. **Reproducible versioning**: one version number across all packages, from the release tag.
6. **Uninstall** removes the app and, when the user asks, its data.
7. **Entitlements and capabilities** are the minimum (macOS sandbox entitlements, Windows
   capabilities).

## Required tests
- `RT:desktop/packaging-signing/signature-verified` — CI verifies each built package's
  signature (`codesign --verify --deep --strict`, `spctl -a`, `signtool verify /pa`).
- `RT:desktop/packaging-signing/update-signature-rejected` — an update package with a wrong
  signature is refused and the installed version keeps running.
- `RT:desktop/packaging-signing/install-smoke` — each package installs, starts and shows its
  first screen on a clean runner of its OS.

## Tooling
- `codesign`, `notarytool`, `spctl`, `signtool`; electron-builder / tauri-bundler / Qt
  installer framework / `dotnet publish` per stack.
- Otherwise review only.

## Review checklist
- No signing secret in the repository or logs.
- Update signature verified in code before install.
- Entitlements are minimal.
