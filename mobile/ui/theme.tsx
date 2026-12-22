import React, { createContext, useContext, useEffect, useMemo, useState } from "react";
import { useColorScheme } from "react-native";

import { loadPref, savePref } from "./storage";

// Liquid Glass palette paired with Solaceo's calm accent & safety colors:
// warm cream ivory (#FAF7F4) and stone taupe (#A8A29B / #69625C) in light,
// obsidian studio glass (#0B0C10) in dark; Instrument Serif + Newsreader + Inter.
export type Palette = {
  mode: "light" | "dark";
  bg: string;           // primary canvas (#FAF7F4 light)
  shell: string;        // menus, secondary sheets
  surface: string;      // translucent frosted cards
  surfaceSolid: string; // opaque cards / modals
  surfaceHover: string;
  user: string;         // user message bubble (#171615 light)
  userInk: string;      // text inside user message bubble (#FAF7F4 light)
  border: string;
  borderStrong: string;
  ink: string;          // primary body text (#3A3531 light)
  inkSoft: string;      // warm secondary headline/copy (#69625C light)
  muted: string;        // taupe metadata & placeholders (#A8A29B light)
  accent: string;       // calm tide accent
  accentInk: string;
  accentGlow: string;
  glass: string;        // mint / pearlescent highlight
  butter: string;       // warm gold CTA
  butterInk: string;
  apricot: string;
  danger: string;
  dangerBg: string;
  help: string;         // "Help now"
};

export const LIGHT: Palette = {
  mode: "light",
  bg: "#F7F3EE",
  shell: "#EFE9E1",
  surface: "rgba(255, 255, 255, 0.88)",
  surfaceSolid: "#FFFFFF",
  surfaceHover: "#FAF7F3",
  user: "#252320",
  userInk: "#FAF7F3",
  border: "rgba(168, 162, 155, 0.25)",
  borderStrong: "rgba(168, 162, 155, 0.36)",
  ink: "#252320",
  inkSoft: "#58524C",
  muted: "#7C766F",
  accent: "#4E7A66",
  accentInk: "#FFFFFF",
  accentGlow: "rgba(78, 122, 102, 0.12)",
  glass: "#DFECE5",
  butter: "#FBE6B8",
  butterInk: "#2B2614",
  apricot: "#F2C3AD",
  danger: "#B91C1C",
  dangerBg: "rgba(185, 28, 28, 0.08)",
  help: "#C44D3B",
};

export const DARK: Palette = {
  mode: "dark",
  bg: "#0B0C10",
  shell: "#13151C",
  surface: "rgba(255, 255, 255, 0.08)",
  surfaceSolid: "#171922",
  surfaceHover: "rgba(255, 255, 255, 0.13)",
  user: "#FAF7F3",
  userInk: "#252320",
  border: "rgba(255, 255, 255, 0.12)",
  borderStrong: "rgba(255, 255, 255, 0.22)",
  ink: "#FAF7F3",
  inkSoft: "#C8C1B9",
  muted: "#8E8882",
  accent: "#7FB39A",
  accentInk: "#0B0C10",
  accentGlow: "rgba(127, 179, 154, 0.15)",
  glass: "#263B31",
  butter: "#ECD98D",
  butterInk: "#1F1B0C",
  apricot: "#E9B48D",
  danger: "#F87171",
  dangerBg: "rgba(248, 113, 113, 0.14)",
  help: "#F2A08E",
};

export const FONTS = {
  display: "Newsreader_400Regular",
  displayItalic: "Newsreader_400Regular_Italic",
  displayMedium: "Newsreader_400Regular",
  editorial: "Newsreader_300Light",
  editorialLightItalic: "Newsreader_300Light_Italic",
  editorialRegular: "Newsreader_400Regular",
  editorialItalic: "Newsreader_400Regular_Italic",
  text: "Inter_400Regular",
  textMedium: "Inter_500Medium",
  textSemi: "Inter_600SemiBold",
  textBold: "Inter_600SemiBold",
};

type ThemeValue = { t: Palette; toggle: () => void };
const ThemeContext = createContext<ThemeValue>({ t: LIGHT, toggle: () => {} });

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const system = useColorScheme();
  const [choice, setChoice] = useState<"light" | "dark" | null>("light");

  useEffect(() => {
    void loadPref("theme").then((saved) => {
      if (saved === "light" || saved === "dark") setChoice(saved);
    });
  }, []);

  const mode = choice ?? (system === "dark" ? "dark" : "light");
  const value = useMemo<ThemeValue>(() => ({
    t: mode === "dark" ? DARK : LIGHT,
    toggle: () => {
      const next = mode === "dark" ? "light" : "dark";
      setChoice(next);
      void savePref("theme", next);
    },
  }), [mode]);

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export function useTheme(): ThemeValue {
  return useContext(ThemeContext);
}
