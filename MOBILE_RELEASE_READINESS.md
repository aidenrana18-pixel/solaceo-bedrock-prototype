# Mobile release readiness

Status: Expo research shell only. No app-store release is authorized.

## Current technical baseline
- Expo SDK 58 / React Native 0.88 / TypeScript.
- Expo Doctor, TypeScript and web export passed in the prior build.
- No real authentication provider, API endpoint or chat connection.
- Native iOS and Android builds/device testing have not been completed.

## Required implementation
OIDC provider selection and registered app clients; secure token storage using iOS Keychain and Android Keystore-backed storage; client-held bounded conversation context; safety metadata continuity backed by authenticated server-side state; session expiry, account switch and logout; network retry/idempotency and duplicate-send prevention; app background privacy, screenshot/app-switcher review and crash-report minimization; accessibility, localization and native-speaker safety review.

## Release testing
Physical iPhone and Android tests; OS-version matrix; low-memory and offline/reconnect tests; token expiry, refresh, logout and account-switch tests; deep-link and clipboard leakage tests; accessibility audits; dependency and binary scanning; app-store privacy declarations reviewed against actual data flows; independent penetration testing and safety review.

## Release gate
Do not submit to app stores or enable public mental-health chat until clinical/safety, privacy, security, legal and operational approvals are documented.
