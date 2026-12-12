// Read-only client for the public Solaceo Autonomous neural page.
// status.json holds aggregate percentages, run ids and timestamps only
// (see solaceo-autonomous docs/NEURAL_PAGE.md). Nothing is sent from the app.

export type NeuralRegion = {
  id: string;
  label: string;
  area: string;
  meaning: string;
  percent: number | null;
  detail?: string;
  run_id?: string | null;
  as_of?: string | null;
};

export type NeuralStatus = {
  schema: string;
  generated_utc: string;
  overall_percent: number | null;
  registry: {
    intact: boolean;
    records: number;
    verified_runs: number;
    datasets: number;
    last_run_utc: string | null;
  };
  regions: NeuralRegion[];
  note?: string;
};

export const NEURAL_BASE = (
  process.env.EXPO_PUBLIC_SOLACEO_NEURAL_BASE || "https://solaceo-neural.onrender.com"
).replace(/\/+$/, "");

export const NEURAL_PAGE_URL = `${NEURAL_BASE}/neural/`;
export const NEURAL_STATUS_URL = `${NEURAL_BASE}/neural/status.json`;
export const REFRESH_MS = 60_000;

export async function fetchNeuralStatus(signal?: AbortSignal): Promise<NeuralStatus> {
  const response = await fetch(`${NEURAL_STATUS_URL}?t=${Date.now()}`, {
    cache: "no-store",
    signal,
  });
  if (!response.ok) throw new Error(`Live status unavailable (HTTP ${response.status}).`);
  const data = await response.json();
  if (!data || !Array.isArray(data.regions) || !data.registry) {
    throw new Error("Live status returned an unexpected format.");
  }
  return data as NeuralStatus;
}

export function pctText(value: number | null | undefined): string {
  return typeof value === "number" ? `${value.toFixed(1)}%` : "—";
}

export function ago(iso: string | null | undefined, now = Date.now()): string {
  if (!iso) return "—";
  const then = Date.parse(iso);
  if (Number.isNaN(then)) return "—";
  const minutes = Math.max(0, Math.round((now - then) / 60_000));
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 48) return `${hours}h ago`;
  return `${Math.round(hours / 24)}d ago`;
}

// Same idea as the web page: dim when there is no evidence, warmer as the score rises.
export function regionColor(percent: number | null | undefined): string {
  if (typeof percent !== "number") return "#4b5262";
  if (percent >= 90) return "#4fd1c5";
  if (percent >= 75) return "#60a5fa";
  if (percent >= 50) return "#fbbf24";
  return "#f87171";
}
