# Rule pack: mobile platform guidelines

For mobile UI components. Summarises Apple Human Interface Guidelines
(https://developer.apple.com/design/human-interface-guidelines/, as of iOS 18) and Material
Design 3 (https://m3.material.io/), not fetched at run time.

## Rules
1. **Native navigation patterns**: back behaviour as the platform expects (Android system back
   and predictive back, iOS swipe back); tab bars and navigation bars per platform; no web-style
   navigation in a native app.
2. **Touch targets** at least 44 × 44 pt (iOS) / 48 × 48 dp (Android).
3. **Dynamic Type / font scaling** up to the largest accessibility size without clipped text;
   layouts reflow.
4. **Screen readers**: every control has a label (VoiceOver `accessibilityLabel`, TalkBack
   `contentDescription`), a role and a sensible order; decorative images are hidden.
5. **Safe areas, notches, rotation and split screen / foldables** handled where the app
   supports them (the specs say which orientations and form factors).
6. **Dark mode** and system contrast settings respected when the design system supports them.
7. **System dialogs** (permissions, share, pickers) used instead of imitations.
8. **Haptics and motion** follow the platform and honour reduce-motion.

## Required tests
- `RT:mobile/platform-guidelines/large-text` — snapshot tests of key screens at the largest
  font scale show no clipped text.
- `RT:mobile/platform-guidelines/screen-reader-labels` — UI tests find every control by its
  accessibility label (XCUITest / Espresso / Maestro / Detox by id or label).
- `RT:mobile/platform-guidelines/back-navigation` — system back from every screen in the key
  flows goes where the screen list says.

## Tooling
- Xcode Accessibility Inspector audit (`XCUIApplication().performAccessibilityAudit()`, iOS
  17+); Android Accessibility Test Framework checks in Espresso; Android Lint accessibility
  rules.
- Snapshot tests (swift-snapshot-testing, Paparazzi, Roborazzi) at several font scales.
- `ui-reviewer` for touch targets and safe areas; otherwise review only.

## Review checklist
- Targets meet the minimum size; labels on all controls.
- No hard-coded font sizes that ignore scaling.
- Back behaviour matches the platform.
