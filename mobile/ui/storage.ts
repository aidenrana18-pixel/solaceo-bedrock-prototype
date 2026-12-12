import { Platform } from "react-native";
import { File, Paths } from "expo-file-system";

// Small on-device stores, like the website's localStorage: mood check-ins,
// journal, "what helps me" notes, parked worries and settings. Nothing here is
// sent anywhere unless the person turns memory on, and then only those notes.
// Chat transcripts are never written here.

const memoryFallback = new Map<string, string>();

function fileFor(name: string): File {
  return new File(Paths.document, `solaceo-${name}.json`);
}

async function readRaw(name: string): Promise<string | null> {
  if (Platform.OS === "web") {
    try { return globalThis.localStorage?.getItem(`solaceo.${name}`) ?? null; } catch { return memoryFallback.get(name) ?? null; }
  }
  try {
    const file = fileFor(name);
    return file.exists ? await file.text() : null;
  } catch {
    return memoryFallback.get(name) ?? null;
  }
}

async function writeRaw(name: string, value: string): Promise<void> {
  memoryFallback.set(name, value);
  if (Platform.OS === "web") {
    try { globalThis.localStorage?.setItem(`solaceo.${name}`, value); } catch { /* memory only */ }
    return;
  }
  try {
    const file = fileFor(name);
    if (!file.exists) file.create();
    file.write(value);
  } catch {
    // keep the in-memory copy for this session
  }
}

export async function loadJson<T>(name: string, fallback: T): Promise<T> {
  const raw = await readRaw(name);
  if (!raw) return fallback;
  try { return { ...fallback, ...JSON.parse(raw) }; } catch { return fallback; }
}

export async function saveJson(name: string, value: unknown): Promise<void> {
  await writeRaw(name, JSON.stringify(value));
}

type Prefs = Record<string, string>;

export async function loadPref(key: string): Promise<string | null> {
  const prefs = await loadJson<Prefs>("prefs", {});
  return prefs[key] ?? null;
}

export async function savePref(key: string, value: string): Promise<void> {
  const prefs = await loadJson<Prefs>("prefs", {});
  prefs[key] = value;
  await saveJson("prefs", prefs);
}
