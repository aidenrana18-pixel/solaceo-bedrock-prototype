# Solaceo mobile client foundation

## Status
Private research preview, not a public product. The app supports a manually configured local Mac preview and an optional authenticated cloud API. The server-side stack includes Cognito, but the mobile app does not yet implement interactive OIDC sign-in; a current access token must be entered manually. Local preview credentials are entered manually and held in memory only. Cloud access tokens use platform secure storage. Confirmed text can be sent to the configured service; transcripts are not persisted by the app. The client is not ready for real users.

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
- Cloud multi-turn continuity uses a server-signed history bundle. The client holds that bundle in memory only and must never invent or persist conversation history.
- Local preview sessions are process-local and expire/reset; they are not shared across server workers.
- Any future persistent or multi-instance session design requires a separate privacy, retention, deletion and account-isolation review.

## Build prerequisites
- Select and configure an OIDC provider.
- Register iOS bundle ID and Android application ID.
- Configure redirect URIs and PKCE.
- Complete threat modelling, privacy/legal review, clinical/safety review and penetration testing.
- Obtain Apple and Google developer accounts before store distribution.

## Local research preview
App.tsx provides text chat, connection settings and transcript-confirmed on-device voice interaction. Local mode calls the private Mac preview server; cloud mode calls the configured HTTPS Chat API with a manually supplied access token. This is a synthetic research environment, not a clinical service.

## Native configuration and toolchain verification
The iOS project is checked in and manually maintained rather than regenerated during CI. Expo Doctor's broad app-config-sync check is therefore intentionally disabled; a focused regression test compares the app.json privacy and speech-recognition permission strings with the native Info.plist. Other Expo Doctor checks, TypeScript typecheck, web export and the full npm dependency audit are run in CI. The latest full dependency audit reported zero vulnerabilities. A local unsigned iOS Simulator build also succeeded after installing the locked CocoaPods dependencies. No app was installed on a physical device, and microphone permission, on-device recognition and speech output still require device testing.

## One Solaceo: Solaceo AI with Solaceo Autonomous as its mind
`index.ts` registers `Root.tsx`. The app follows solaceo.com.au: the same warm paper and tide palette in light, sea-glass in dark (`ui/theme.tsx`), Fraunces and Figtree type, the Solaceo mark as logo and app icon, and the same features as solaceo.com.au/ai.

- **Chat** (`App.tsx`) is the app. It signs in to live Solaceo AI with the owner account (Account > Solaceo AI): the app calls the website's `/ai/login`, keeps only the 8-hour session in the iOS Keychain, and sends turns to `/ai/chat` with the signed-history contract, the 18+ confirmation, the crisis region and, only if switched on, memory notes. Local preview and a custom cloud API are still available. Optional spoken replies use on-device speech.
- **Menu** (`ui/menu.tsx`) is the website's sidebar: new chat, Chat & Voice, Solaceo's mind, Privacy & boundaries, Account, the five self-guided tools, Your space, a Get started card, speak replies, light/dark theme and Help now.
- **Self-guided tools** (`ui/tools.tsx`): paced breathing, 5-4-3-2-1 grounding, thought reframe (save to journal or talk it through), worry time and sleep wind-down.
- **Your space** (`ui/space.tsx`): mood check-in, journal and "what helps me" memory. Saved only on the phone (`ui/storage.ts`); free text is checked with the website's crisis filter (`/api/check-safety`) before it is kept.
- **Help now** (`ui/help.tsx`): one-tap crisis lines for Australia and the US, and the crisis region picker. An 18+ research gate comes first, as on the website.
- **Solaceo's mind** (`autonomous/MindScreen.tsx`), opened from the Mind button or the menu, shows the live 3D brain from the Solaceo Autonomous neural site in a locked-down WebView, linked both ways to a native list of every region with the overall score, verified runs and record state.

Hosts: `EXPO_PUBLIC_SOLACEO_LIVE_BASE` (default `https://solaceo-launch-preview.onrender.com`) and `EXPO_PUBLIC_SOLACEO_NEURAL_BASE` (default `https://solaceo-neural.onrender.com`). The neural site only serves aggregate percentages, run ids and timestamps; the app sends nothing to it.

`react-native-webview` is a native module, so build with `npx expo run:ios` (it installs the new pod) rather than reusing an old build or Expo Go.

## Solaceo accounts (sign up / sign in)
`ui/SignUpScreen.tsx` (Menu > Create account) signs people up and in through the Cognito user pool in `template.yaml`, using its managed login pages with authorization code + PKCE (`auth.ts`, opened in a system browser sheet via `expo-web-browser`). Google and Apple go straight to that provider; email opens Cognito's sign-up or sign-in page, which verifies the address by code. Tokens are kept in the iOS Keychain (memory only on web); sign-out revokes the refresh token. Phone and QR code sign-in have no backend yet and say so.

To switch it on:
1. Deploy the stack with `AllowPublicSignUp=true` and, for social sign-in, `GoogleClientId`/`GoogleClientSecret` and `AppleServicesId`/`AppleTeamId`/`AppleKeyId`/`ApplePrivateKey`. Each provider's redirect URL is `https://<CognitoHostedDomain>/oauth2/idpresponse`.
2. Build the app with `EXPO_PUBLIC_SOLACEO_AUTH_DOMAIN` = the `CognitoHostedDomain` output and `EXPO_PUBLIC_SOLACEO_AUTH_CLIENT_ID` = `CognitoUserPoolClientId` (public values, not secrets).
Both default to the live `solaceo-backend` stack (account 433403754631, us-east-1), deployed 2026-12-20 with email sign-up on.
