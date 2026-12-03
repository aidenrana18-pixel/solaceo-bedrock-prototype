let runtimeApiBase =
  (process.env.EXPO_PUBLIC_SOLACEO_API_BASE || "http://127.0.0.1:8765").replace(/\/+$/, "");

let runtimePreviewToken = process.env.EXPO_PUBLIC_SOLACEO_PREVIEW_TOKEN || "";

export function getPreviewConfig(): { apiBase: string; previewToken: string } {
  return { apiBase: runtimeApiBase, previewToken: runtimePreviewToken };
}

export function setPreviewConfig(apiBase: string, previewToken: string): void {
  const cleanBase = apiBase.trim().replace(/\/+$/, "");
  if (cleanBase) runtimeApiBase = cleanBase;
  runtimePreviewToken = previewToken.trim();
}

const SESSION_CHARS =
  "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-";

export function newSessionId(): string {
  return Array.from(
    { length: 43 },
    () => SESSION_CHARS.charAt(Math.floor(Math.random() * SESSION_CHARS.length))
  ).join("");
}

export async function postPreviewJson<T = any>(
  path: string,
  body: object
): Promise<T> {
  if (!runtimePreviewToken) {
    throw new Error("Set your local preview token in Server settings (or EXPO_PUBLIC_SOLACEO_PREVIEW_TOKEN) first.");
  }
  const response = await fetch(`${runtimeApiBase}${path}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Solaceo-Preview": runtimePreviewToken,
    },
    body: JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.error || "Local preview service unavailable.");
  }
  return data as T;
}

export async function streamPreviewChat(
  body: object,
  onEvent: (event: { type: string; text?: string; safety_state?: string; error?: string }) => void
): Promise<boolean> {
  if (!runtimePreviewToken) {
    throw new Error("Set your local preview token in Server settings (or EXPO_PUBLIC_SOLACEO_PREVIEW_TOKEN) first.");
  }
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
  if (!reader) {
    return false;
  }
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
      if (evt.type === "error") {
        throw new Error(evt.error || "Local preview service unavailable.");
      }
      onEvent(evt);
    }
  }
  return true;
}
