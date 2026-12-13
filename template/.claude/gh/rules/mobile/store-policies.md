# Rule pack: app store policies

For mobile apps published to the App Store or Google Play (and desktop apps in the Mac App
Store or Microsoft Store). Summarises App Store Review Guidelines
(https://developer.apple.com/app-store/review/guidelines/) and Google Play Developer Policy
(https://play.google.com/about/developer-content-policy/), as of 2025; not fetched at run time.

## Rules
1. **Permissions** are asked in context, at the moment of use, with a purpose string that says
   why; the app works (degraded) when the user refuses.
2. **Privacy declarations** (App Privacy details / Privacy Manifest `PrivacyInfo.xcprivacy`,
   Google Play Data safety) list every data type collected, including by SDKs; updated in the
   same change that adds collection.
3. **Account deletion** is offered in the app when sign-up is.
4. **Payments for digital goods** go through the store's in-app purchase unless an exemption
   applies and an ADR records it.
5. **Target API level / SDK** meets the store's current minimum before release.
6. **Signing keys** stay in CI secrets or the store's key management (Play App Signing); never
   in the repository.
7. Release notes and screenshots are part of the release step.

## Required tests
- `RT:mobile/store-policies/permission-refused` — each permission refused: the flow continues
  in its degraded form with an explanation.
- `RT:mobile/store-policies/account-deletion` — when sign-up exists, deletion from the app
  works end to end.

## Tooling
- Xcode privacy report; Play Console pre-launch report; `fastlane precheck`.
- Otherwise review only, plus the release checklist in the profile.

## Review checklist
- New permission or data collection: purpose string and privacy declaration updated.
- No signing material in the repository.
