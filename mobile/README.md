# Solaceo mobile client foundation

## Status
Architecture and starter screen only. No identity provider is selected, no credentials are embedded, and no live API call is enabled. The mobile client is not ready for real users.

## Target stack
- React Native 0.88 + Expo SDK 58 + TypeScript for shared iOS/Android application code.
- Native secure storage for provider-issued refresh/session credentials, never chat transcripts.
- OIDC Authorization Code with PKCE using the provider's supported native SDK/browser flow.
- Backend-only token verification. The client must never decide that a JWT is trusted.
- Accessibility-first components, reduced-motion support, dynamic type, and localization-ready strings.

## Required screens
1. Welcome and clear product boundary.
2. Age eligibility and jurisdiction/legal onboarding after legal review.
3. Consent and privacy summary.
4. Sign in / account recovery through selected OIDC provider.
5. New conversation and chat.
6. Privacy, data controls, export/deletion requests if/when persistence is introduced.
7. Help and verified human/crisis resources by confirmed jurisdiction.
8. Logout and revoke active sessions.

## Session and data rules
- No chat transcript persistence in the current prototype.
- Session tokens must be short-lived, unique, backend-verified, rotated on authentication, and revocable.
- Use OS secure storage for authentication material. Never place tokens in URLs or logs.
- Do not store mental-health text in analytics, crash reports, notifications, or device logs.
- The API currently supports single-turn chat only. Do not simulate multi-turn continuity by trusting client-submitted history.
- Multi-turn sessions require an explicit privacy design and storage decision before implementation.

## Build prerequisites
- Select and configure an OIDC provider.
- Register iOS bundle ID and Android application ID.
- Configure redirect URIs and PKCE.
- Complete threat modelling, privacy/legal review, clinical/safety review and penetration testing.
- Obtain Apple and Google developer accounts before store distribution.

## Local starter
App.tsx is a static presentation shell. It deliberately does not collect or send messages.

## Toolchain verification
This starter was installed and checked on the development Mac with Expo Doctor (20/20 checks), TypeScript typecheck, web export and production dependency audit (0 vulnerabilities). These checks do not replace iOS/Android native builds or device testing.
