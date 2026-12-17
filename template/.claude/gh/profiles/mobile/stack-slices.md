# Profile mobile: Stack slices

Round 1 is **native or cross-platform**, then language: native (Swift for iOS, Kotlin for
Android, two codebases) vs cross-platform (React Native with TypeScript, Flutter with Dart,
Kotlin Multiplatform with shared logic). Then, in this order:
1. UI toolkit (SwiftUI / UIKit; Jetpack Compose / Views; RN with Expo or bare; Flutter);
2. minimum OS versions (iOS, Android API level) and supported devices (phone, tablet);
3. architecture pattern and state (MVVM, TCA, MVI, Redux/Zustand, Riverpod/Bloc);
4. navigation and deep links / universal links / app links;
5. networking and the client generated from `api/openapi.yaml` (openapi-generator,
   swift-openapi-generator, orval for RN);
6. offline and sync: local database (SwiftData/Core Data/GRDB, Room, SQLDelight, WatermelonDB,
   Drift) and the sync approach;
7. secure storage (Keychain, Keystore/EncryptedSharedPreferences, `expo-secure-store`,
   `flutter_secure_storage`);
8. permissions handling and the app lifecycle (background tasks, state restoration);
9. push notifications (APNs, FCM, a provider);
10. i18n and accessibility;
11. test runner and unit tests (XCTest/Swift Testing, JUnit + Robolectric, Jest, `flutter
    test`);
12. UI/E2E tests (XCUITest, Espresso/Compose test, Maestro, Detox, `integration_test`/Patrol);
13. snapshot tests (swift-snapshot-testing, Paparazzi, Roborazzi, golden tests in Flutter);
14. lint, format, types (SwiftLint/SwiftFormat, ktlint/detekt, ESLint+tsc, `dart analyze`),
    architecture checks, dependency audit;
15. crash reporting and analytics (Crashlytics, Sentry, Bugsnag; none);
16. feature flags and remote config (Firebase Remote Config, OpenFeature, LaunchDarkly);
17. build, signing and store release (Xcode Cloud, fastlane, Gradle Play Publisher, EAS);
18. CI runners (macOS for iOS).
