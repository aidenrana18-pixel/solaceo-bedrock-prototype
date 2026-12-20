import * as Crypto from "expo-crypto";
import * as SecureStore from "expo-secure-store";
import * as WebBrowser from "expo-web-browser";
import { Platform } from "react-native";

// Solaceo accounts: Amazon Cognito (the user pool in template.yaml) through its
// managed login pages, with OAuth 2.0 authorization code + PKCE. The app never
// sees a password or a Google/Apple credential: Cognito and the provider handle
// those in a system browser sheet, and the app only receives tokens.
//
// Configure with the stack outputs (both are public values, not secrets):
//   EXPO_PUBLIC_SOLACEO_AUTH_DOMAIN     CognitoHostedDomain
//   EXPO_PUBLIC_SOLACEO_AUTH_CLIENT_ID  CognitoUserPoolClientId

export type AuthMethod = "google" | "apple" | "email";
export type Account = { email: string | null; provider: string | null; expiresAt: number };

type Session = { accessToken: string; idToken: string; refreshToken: string | null; expiresAt: number };

// Defaults: the solaceo-backend stack in account 433403754631, us-east-1.
const DOMAIN = (process.env.EXPO_PUBLIC_SOLACEO_AUTH_DOMAIN || "solaceo-433403754631.auth.us-east-1.amazoncognito.com").trim().replace(/^https?:\/\//, "").replace(/\/+$/, "");
// Public app client ID (no client secret exists for this client), not a credential.
const CLIENT_ID = (process.env.EXPO_PUBLIC_SOLACEO_AUTH_CLIENT_ID || "4fqe2g2afg0uqp5e6k1pnq3dt3").trim(); // gitleaks:allow
const NATIVE_REDIRECT = "com.solaceo.app://auth";
const SESSION_KEY = "solaceo.account.session";
const PROVIDER: Record<AuthMethod, string | null> = { google: "Google", apple: "SignInWithApple", email: null };

let webSession: Session | null = null;

export function authConfigured(): boolean {
  return Boolean(DOMAIN && CLIENT_ID);
}

function redirectUri(): string {
  if (Platform.OS === "web" && typeof window !== "undefined") {
    return (process.env.EXPO_PUBLIC_SOLACEO_AUTH_WEB_REDIRECT || `${window.location.origin}/`).trim();
  }
  return NATIVE_REDIRECT;
}

function base64Url(bytes: Uint8Array): string {
  const abc = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_";
  let out = "";
  for (let i = 0; i < bytes.length; i += 3) {
    const n = (bytes[i] << 16) | ((bytes[i + 1] ?? 0) << 8) | (bytes[i + 2] ?? 0);
    out += abc[(n >> 18) & 63] + abc[(n >> 12) & 63];
    if (i + 1 < bytes.length) out += abc[(n >> 6) & 63];
    if (i + 2 < bytes.length) out += abc[n & 63];
  }
  return out;
}

function decodeJwtPayload(token: string): Record<string, unknown> {
  // Display only (email on the account screen). Never used to decide trust:
  // the server verifies tokens against Cognito's keys.
  try {
    const part = token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    const padded = part + "=".repeat((4 - (part.length % 4)) % 4);
    return JSON.parse(typeof atob === "function" ? atob(padded) : "{}");
  } catch {
    return {};
  }
}

async function saveSession(s: Session | null): Promise<void> {
  if (Platform.OS === "web") {
    webSession = s; // memory only on web
    return;
  }
  if (s) {
    await SecureStore.setItemAsync(SESSION_KEY, JSON.stringify(s), {
      keychainAccessible: SecureStore.WHEN_UNLOCKED_THIS_DEVICE_ONLY,
    });
  } else {
    await SecureStore.deleteItemAsync(SESSION_KEY);
  }
}

async function loadSession(): Promise<Session | null> {
  if (Platform.OS === "web") return webSession;
  const raw = await SecureStore.getItemAsync(SESSION_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as Session;
  } catch {
    return null;
  }
}

function toAccount(s: Session): Account {
  const claims = decodeJwtPayload(s.idToken);
  const identities = Array.isArray(claims.identities) ? (claims.identities as Array<{ providerName?: string }>) : [];
  return {
    email: typeof claims.email === "string" ? claims.email : null,
    provider: identities[0]?.providerName ?? "Email",
    expiresAt: s.expiresAt,
  };
}

function query(params: Record<string, string>): string {
  return Object.entries(params).map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(v)}`).join("&");
}

// React Native's URL class can't read query strings on custom schemes, so parse by hand.
function readQuery(url: string): Record<string, string> {
  const out: Record<string, string> = {};
  const q = url.split("#")[0].split("?")[1] || "";
  for (const pair of q.split("&")) {
    if (!pair) continue;
    const [k, v = ""] = pair.split("=");
    out[decodeURIComponent(k)] = decodeURIComponent(v.replace(/\+/g, " "));
  }
  return out;
}

async function tokenRequest(body: Record<string, string>): Promise<Session> {
  const res = await fetch(`https://${DOMAIN}/oauth2/token`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: query(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok || typeof data.access_token !== "string" || typeof data.id_token !== "string") {
    throw new Error("Sign-in could not be completed. Please try again.");
  }
  return {
    accessToken: data.access_token,
    idToken: data.id_token,
    refreshToken: typeof data.refresh_token === "string" ? data.refresh_token : body.refresh_token ?? null,
    expiresAt: Date.now() + (Number(data.expires_in) || 3600) * 1000,
  };
}

/**
 * Opens Cognito's managed login in a secure browser sheet and completes the
 * code + PKCE exchange. Google and Apple go straight to that provider; email
 * opens Solaceo's own sign-up (or sign-in) page with email verification.
 * Resolves to null if the person closes the sheet.
 */
export async function signIn(method: AuthMethod, opts: { signUp: boolean; email?: string }): Promise<Account | null> {
  if (!authConfigured()) {
    throw new Error("Accounts aren't switched on in this build yet.");
  }
  const verifier = base64Url(Crypto.getRandomBytes(32));
  const challenge = base64Url(new Uint8Array(await Crypto.digest(Crypto.CryptoDigestAlgorithm.SHA256, new TextEncoder().encode(verifier))));
  const state = base64Url(Crypto.getRandomBytes(16));
  const redirect = redirectUri();

  const params: Record<string, string> = {
    response_type: "code",
    client_id: CLIENT_ID,
    redirect_uri: redirect,
    scope: "openid email",
    code_challenge: challenge,
    code_challenge_method: "S256",
    state,
  };
  const idp = PROVIDER[method];
  if (idp) params.identity_provider = idp;
  if (opts.email) params.login_hint = opts.email;
  const path = !idp && opts.signUp ? "signup" : "oauth2/authorize";
  const url = `https://${DOMAIN}/${path}?${query(params)}`;

  const result = await WebBrowser.openAuthSessionAsync(url, redirect);
  if (result.type !== "success") return null;

  const back = readQuery(result.url);
  if (back.state !== state) throw new Error("Sign-in was interrupted. Please try again.");
  const err = back.error_description || back.error;
  if (err) throw new Error(err);
  const code = back.code;
  if (!code) throw new Error("Sign-in was cancelled.");

  const session = await tokenRequest({
    grant_type: "authorization_code",
    client_id: CLIENT_ID,
    code,
    redirect_uri: redirect,
    code_verifier: verifier,
  });
  await saveSession(session);
  return toAccount(session);
}

/** The signed-in account, refreshing the session when it has expired. */
export async function currentAccount(): Promise<Account | null> {
  if (!authConfigured()) return null;
  const s = await loadSession();
  if (!s) return null;
  if (s.expiresAt > Date.now() + 60_000) return toAccount(s);
  if (!s.refreshToken) {
    await saveSession(null);
    return null;
  }
  try {
    const next = await tokenRequest({ grant_type: "refresh_token", client_id: CLIENT_ID, refresh_token: s.refreshToken });
    await saveSession(next);
    return toAccount(next);
  } catch {
    await saveSession(null);
    return null;
  }
}

/** Access token for calls to Solaceo's API, or null when signed out. */
export async function accessToken(): Promise<string | null> {
  return (await currentAccount()) ? (await loadSession())?.accessToken ?? null : null;
}

/** Signs out on this device and revokes the refresh token with Cognito. */
export async function signOut(): Promise<void> {
  const s = await loadSession();
  await saveSession(null);
  if (s?.refreshToken && authConfigured()) {
    await fetch(`https://${DOMAIN}/oauth2/revoke`, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: query({ token: s.refreshToken, client_id: CLIENT_ID }),
    }).catch(() => undefined);
  }
}
