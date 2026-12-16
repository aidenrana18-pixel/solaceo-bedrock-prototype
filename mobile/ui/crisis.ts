import { SOLACEO_LIVE_BASE } from "../config";

// Same regions, lines and wording as solaceo.com.au/ai.
export type Region = "AU" | "US" | null;

export const REGIONS: Array<{ code: Exclude<Region, null>; name: string }> = [
  { code: "AU", name: "Australia" },
  { code: "US", name: "United States" },
];

export function crisisText(region: Region): string {
  if (region === "AU") return "If you are not safe right now, call 000. Lifeline is on 13 11 14, 24/7.";
  if (region === "US") return "If you are not safe right now, call 911. You can call or text 988 any time.";
  return "If you are not safe right now, contact your local emergency number or a crisis line. Choose your country in the menu for local numbers.";
}

export function regionStatus(region: Region): string {
  if (region === "AU") return "Australia selected. Verified resources: Lifeline 13 11 14 and emergency 000.";
  if (region === "US") return "United States selected. Verified resources: 988 Suicide & Crisis Lifeline (call or text 988) and emergency 911.";
  return "No region-specific crisis resources will be shown until you select an approved region.";
}

export type HelpLine = { number: string; label: string; tel: string };

export const HELP_LINES: Record<"AU" | "US", HelpLine[]> = {
  AU: [
    { number: "000", label: "If you're in danger", tel: "000" },
    { number: "13 11 14", label: "Lifeline, 24/7", tel: "131114" },
    { number: "1300 22 4636", label: "Beyond Blue", tel: "1300224636" },
    { number: "1800 55 1800", label: "Kids Helpline, ages 5 to 25", tel: "1800551800" },
  ],
  US: [
    { number: "911", label: "If you're in danger", tel: "911" },
    { number: "988", label: "Suicide & Crisis Lifeline, call or text", tel: "988" },
  ],
};

export const HELP_ELSEWHERE =
  "Outside Australia: 988 in the US and Canada, 116 123 in the UK, or findahelpline.com.";

// The website's own crisis filter (harbor/safety.py). Only crisis language
// changes what happens; if the check cannot run, nothing is blocked.
export async function crisisCheck(text: string): Promise<boolean> {
  if (!text.trim()) return false;
  try {
    const response = await fetch(`${SOLACEO_LIVE_BASE}/api/check-safety`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    });
    const data = await response.json();
    return Boolean(data?.crisis_detected);
  } catch {
    return false;
  }
}
