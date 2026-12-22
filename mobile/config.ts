import * as SecureStore from "expo-secure-store";
import * as Crypto from "expo-crypto";
import { Platform } from "react-native";

type ConnectionMode = "local" | "cloud";
type SignedBundle = {
  session_id: string;
  history: Array<{ role: "user" | "assistant"; content: string }>;
  history_version: number;
  safety_category: string | null;
  history_signature: string;
  preferences?: string;
};

let runtimeMode: ConnectionMode =
  process.env.EXPO_PUBLIC_SOLACEO_MODE === "cloud" ? "cloud" : "local";
let runtimeApiBase =
  (process.env.EXPO_PUBLIC_SOLACEO_API_BASE || "http://127.0.0.1:8765").replace(/\/+$/, "");
// Preview credentials are entered in Server settings and held in memory only.
// Never read secrets from EXPO_PUBLIC_* variables because Expo embeds them in client bundles.
let runtimePreviewToken = "";
let runtimeCloudApiUrl = (process.env.EXPO_PUBLIC_SOLACEO_CLOUD_API_URL || "").trim();
let webMemoryToken = "";
const CLOUD_TOKEN_KEY = "solaceo.oidc.access-token";
const CLOUD_API_URL_KEY = "solaceo.cloud-api-url";
const CONNECTION_MODE_KEY = "solaceo.connection-mode";
type CachedCloudSession = {
  bundle: SignedBundle;
  createdAt: number;
  lastSeen: number;
  stale: boolean;
};

// Mirror the server's short-lived preview limits on the client. This cache
// contains signed conversation bundles only, never raw audio or access tokens.
const MAX_CLOUD_SESSIONS = 20;
const CLOUD_SESSION_IDLE_TTL_MS = 15 * 60 * 1000;
const CLOUD_SESSION_ABSOLUTE_TTL_MS = 2 * 60 * 60 * 1000;
const cloudSessions = new Map<string, CachedCloudSession>();

function pruneCloudSessions(now = Date.now()): void {
  for (const [sessionId, entry] of cloudSessions) {
    if (
      now - entry.lastSeen >= CLOUD_SESSION_IDLE_TTL_MS ||
      now - entry.createdAt >= CLOUD_SESSION_ABSOLUTE_TTL_MS
    ) {
      cloudSessions.delete(sessionId);
    }
  }
}

// Live Solaceo AI: the Solaceo website relays chat to the Solaceo chat service with
// its own service credential. The app signs in as the owner and holds only the
// short-lived (8 hour) session the site issues, in the platform secure store.
export const SOLACEO_LIVE_BASE = (
  process.env.EXPO_PUBLIC_SOLACEO_LIVE_BASE || "https://solaceo-launch-preview.onrender.com"
).replace(/\/+$/, "");
export const SOLACEO_LIVE_CHAT_URL = `${SOLACEO_LIVE_BASE}/ai/chat`;

export function isLiveSolaceo(apiUrl: string): boolean {
  return apiUrl.replace(/\/+$/, "") === SOLACEO_LIVE_CHAT_URL;
}

export async function signInToSolaceo(username: string, password: string): Promise<void> {
  if (!username.trim() || !password) throw new Error("Enter your Solaceo username and password.");
  let response: Response;
  try {
    response = await fetch(`${SOLACEO_LIVE_BASE}/ai/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username: username.trim(), password }),
    });
  } catch {
    throw new Error("Solaceo could not be reached. It can take a minute to wake up; try again.");
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok || typeof data.token !== "string") {
    throw new Error(data.error || "Sign-in failed. Try again.");
  }
  await saveCloudConfig(SOLACEO_LIVE_CHAT_URL, data.token);
}

// Set by the app: the crisis region the person picked, and their "what helps me"
// notes when they have switched memory on. Sent with each cloud turn, as the
// website does. adult_confirmed is only sent after the 18+ gate is accepted.
let chatContext: { locale: string | null; memoryItems: string[] | null; adultConfirmed: boolean } = {
  locale: null,
  memoryItems: null,
  adultConfirmed: false,
};

export function setChatContext(next: Partial<typeof chatContext>): void {
  chatContext = { ...chatContext, ...next };
}

export function getPreviewConfig(): {
  mode: ConnectionMode;
  apiBase: string;
  previewToken: string;
  cloudApiUrl: string;
} {
  return {
    mode: runtimeMode,
    apiBase: runtimeApiBase,
    previewToken: runtimePreviewToken,
    cloudApiUrl: runtimeCloudApiUrl,
  };
}

export async function setPreviewConfig(apiBase: string, previewToken: string): Promise<void> {
  const cleanBase = apiBase.trim().replace(/\/+$/, "");
  if (cleanBase) runtimeApiBase = cleanBase;
  runtimePreviewToken = previewToken.trim();
  cloudSessions.clear();
  runtimeMode = "local";
  if (Platform.OS !== "web") {
    await SecureStore.setItemAsync(CONNECTION_MODE_KEY, "local");
  }
}

async function readCloudToken(): Promise<string | null> {
  return Platform.OS === "web" ? webMemoryToken || null : SecureStore.getItemAsync(CLOUD_TOKEN_KEY);
}

export async function loadSavedCloudConfig(): Promise<{ apiUrl: string; hasToken: boolean; mode: ConnectionMode }> {
  if (Platform.OS === "web") {
    return { apiUrl: runtimeCloudApiUrl, hasToken: Boolean(webMemoryToken), mode: runtimeMode };
  }
  const [savedUrl, savedToken, savedMode] = await Promise.all([
    SecureStore.getItemAsync(CLOUD_API_URL_KEY),
    SecureStore.getItemAsync(CLOUD_TOKEN_KEY),
    SecureStore.getItemAsync(CONNECTION_MODE_KEY),
  ]);
  if (savedUrl) runtimeCloudApiUrl = savedUrl;
  if ((savedMode === "cloud" || (!savedMode && savedToken)) && savedUrl) runtimeMode = "cloud";
  else if (savedMode === "local") runtimeMode = "local";
  return { apiUrl: runtimeCloudApiUrl, hasToken: Boolean(savedToken), mode: runtimeMode };
}

export async function saveCloudConfig(apiUrl: string, accessToken: string): Promise<void> {
  const cleanUrl = apiUrl.trim().replace(/\/+$/, "");
  if (!/^https:\/\//i.test(cleanUrl) || !cleanUrl.endsWith("/chat")) {
    throw new Error("Enter the full HTTPS Chat API URL ending in /chat.");
  }
  const cleanToken = accessToken.trim();
  if (cleanToken) {
    if (cleanToken.split(".").length !== 3) {
      throw new Error("Enter a valid access token. The token is stored in device secure storage.");
    }
    if (Platform.OS === "web") {
      webMemoryToken = cleanToken;
    } else {
      await SecureStore.setItemAsync(CLOUD_TOKEN_KEY, cleanToken, {
        keychainAccessible: SecureStore.WHEN_UNLOCKED_THIS_DEVICE_ONLY,
      });
    }
  } else if (!(await readCloudToken())) {
    throw new Error("Paste a current OIDC access token before connecting to the cloud API.");
  }
  if (Platform.OS !== "web") {
    await Promise.all([
      SecureStore.setItemAsync(CLOUD_API_URL_KEY, cleanUrl),
      SecureStore.setItemAsync(CONNECTION_MODE_KEY, "cloud"),
    ]);
  }
  cloudSessions.clear();
  runtimeCloudApiUrl = cleanUrl;
  runtimeMode = "cloud";
}

export async function clearCloudConfig(): Promise<void> {
  if (Platform.OS === "web") {
    webMemoryToken = "";
  } else {
    await Promise.all([
      SecureStore.deleteItemAsync(CLOUD_TOKEN_KEY),
      SecureStore.deleteItemAsync(CLOUD_API_URL_KEY),
      SecureStore.deleteItemAsync(CONNECTION_MODE_KEY),
    ]);
  }
  cloudSessions.clear();
  runtimeCloudApiUrl = "";
  runtimeMode = "local";
}

export function clearCloudSession(sessionId: string): void {
  cloudSessions.delete(sessionId);
}

export function newSessionId(): string {
  // Preserve all 256 random bits by encoding every byte as two hex characters.
  return Array.from(Crypto.getRandomBytes(32))
    .map((value) => value.toString(16).padStart(2, "0"))
    .join("");
}

function requirePreviewToken(): void {
  if (!runtimePreviewToken) {
    throw new Error("Set your local preview token in Server settings first.");
  }
}

export async function postPreviewJson<T = any>(
  path: string,
  body: object
): Promise<T> {
  requirePreviewToken();
  const response = await fetch(`${runtimeApiBase}${path}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Solaceo-Preview": runtimePreviewToken,
    },
    body: JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Local preview service unavailable.");
  return data as T;
}

export async function postChatTurn(
  message: string,
  sessionId: string
): Promise<{ reply: string; safety_state?: string }> {
  if (runtimeMode === "local") {
    return postPreviewJson("/api/mobile-chat", { message, session_id: sessionId });
  }
  if (!runtimeCloudApiUrl) throw new Error("Set the deployed Chat API URL in Server settings.");
  const accessToken = await readCloudToken();
  if (!accessToken) throw new Error("Add a current OIDC access token in Server settings.");
  pruneCloudSessions();
  const cached = cloudSessions.get(sessionId);
  const now = Date.now();
  if (cached) {
    cached.lastSeen = now;
    if (cached.stale) {
      throw new Error("This cloud conversation is out of date. Start a new conversation before sending another message.");
    }
  } else if (cloudSessions.size >= MAX_CLOUD_SESSIONS) {
    throw new Error("The temporary cloud-session cache is full. Clear an old conversation or restart the app before starting another.");
  }
  const previous = cached?.bundle;
  const payload: Record<string, unknown> = { message, session_id: sessionId, supports_preferences: true, supports_memory: true };
  if (chatContext.adultConfirmed) payload.adult_confirmed = true;
  if (chatContext.locale) payload.locale = chatContext.locale;
  if (chatContext.memoryItems && chatContext.memoryItems.length) payload.memory_items = chatContext.memoryItems.slice(0, 20);
  if (previous) {
    payload.preferences = previous.preferences;
    payload.history = previous.history;
    payload.history_version = previous.history_version;
    payload.safety_category = previous.safety_category;
    payload.history_signature = previous.history_signature;
  }
  const response = await fetch(runtimeCloudApiUrl, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify(payload),
  });
  const data = await response.json().catch(() => ({}));
  if (response.status === 409) {
    if (cached) cached.stale = true;
    throw new Error("This cloud conversation is out of date. Start a new conversation before sending another message.");
  }
  if (response.status === 403 && typeof data.error === "string" && data.error.trim()) {
    throw new Error(data.error.trim().slice(0, 240));
  }
  if (response.status === 401 || response.status === 403) {
    throw new Error(
      isLiveSolaceo(runtimeCloudApiUrl)
        ? "Your Solaceo sign-in has expired. Sign in again from the account settings."
        : "Cloud sign-in expired or was rejected. Paste a fresh OIDC access token in Server settings."
    );
  }
  if (!response.ok) throw new Error(data.error || "Cloud Solaceo API unavailable.");
  if (
    data.session_id !== sessionId ||
    (data.preferences !== undefined && (typeof data.preferences !== "string" || data.preferences.length > 2400 || !/^(?:v1:[01]{2}|v2:[01]{2}:\{.*\})$/.test(data.preferences))) ||
    !Array.isArray(data.history) ||
    !Number.isInteger(data.history_version) ||
    typeof data.history_signature !== "string" ||
    typeof data.reply !== "string"
  ) {
    throw new Error("The cloud API returned an invalid signed-session response. This conversation was not continued.");
  }
  const bundle: SignedBundle = {
    session_id: data.session_id,
    preferences: data.preferences,
    history: data.history,
    history_version: data.history_version,
    safety_category: typeof data.safety_category === "string" ? data.safety_category : null,
    history_signature: data.history_signature,
  };
  cloudSessions.set(sessionId, {
    bundle,
    createdAt: cached?.createdAt ?? now,
    lastSeen: now,
    stale: false,
  });
  return {
    reply: data.reply,
    safety_state: bundle.safety_category ? "active" : "clear",
  };
}

export async function streamPreviewChat(
  body: object,
  onEvent: (event: { type: string; text?: string; safety_state?: string; error?: string }) => void
): Promise<boolean> {
  if (runtimeMode === "cloud") return false;
  requirePreviewToken();
  const response = await fetch(`${runtimeApiBase}/api/mobile-chat-stream`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Solaceo-Preview": runtimePreviewToken,
    },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const data = await response.json();
    throw new Error(data.error || "Local preview service unavailable.");
  }
  const reader = response.body?.getReader?.();
  if (!reader) return false;
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const frames = buffer.split("\n\n");
    buffer = frames.pop() || "";
    for (const frame of frames) {
      const line = frame.split("\n").find((l) => l.startsWith("data:"));
      if (!line) continue;
      const evt = JSON.parse(line.slice(5).trim());
      if (evt.type === "error") throw new Error(evt.error || "Local preview service unavailable.");
      onEvent(evt);
    }
  }
  return true;
}
