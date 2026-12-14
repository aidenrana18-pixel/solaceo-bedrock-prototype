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
  bg: "#FAF7F4",
  shell: "#F4EFE9",
  surface: "rgba(255, 255, 255, 0.88)",
  surfaceSolid: "#FFFFFF",
  surfaceHover: "#F3ECE5",
  user: "#171615",
  userInk: "#FAF7F4",
  border: "rgba(168, 162, 155, 0.22)",
  borderStrong: "rgba(168, 162, 155, 0.38)",
  ink: "#3A3531",
  inkSoft: "#69625C",
  muted: "#A8A29B",
  accent: "#2F6F69",
  accentInk: "#FFFFFF",
  accentGlow: "rgba(47, 111, 105, 0.10)",
  glass: "#C8EBD8",
  butter: "#F7E7A6",
  butterInk: "#2B2614",
  apricot: "#F5C8A4",
  danger: "#B91C1C",
  dangerBg: "rgba(185, 28, 28, 0.08)",
  help: "#B3412E",
};

export const DARK: Palette = {
  mode: "dark",
  bg: "#0B0C10",
  shell: "#13151C",
  surface: "rgba(255, 255, 255, 0.07)",
  surfaceSolid: "#171922",
  surfaceHover: "rgba(255, 255, 255, 0.12)",
  user: "#FAF7F4",
  userInk: "#171615",
  border: "rgba(255, 255, 255, 0.12)",
  borderStrong: "rgba(255, 255, 255, 0.22)",
  ink: "#FAF7F4",
  inkSoft: "#C8C1B9",
  muted: "#8E8882",
  accent: "#8FD1C4",
  accentInk: "#0B0C10",
  accentGlow: "rgba(143, 209, 196, 0.14)",
  glass: "#9FD8BC",
  butter: "#ECD98D",
  butterInk: "#1F1B0C",
  apricot: "#E9B48D",
  danger: "#F87171",
  dangerBg: "rgba(248, 113, 113, 0.14)",
  help: "#F2A08E",
};

export const FONTS = {
  display: "InstrumentSerif_400Regular",
  displayItalic: "InstrumentSerif_400Regular_Italic",
  displayMedium: "InstrumentSerif_400Regular",
  editorial: "Newsreader_300Light",
  editorialRegular: "Newsreader_400Regular",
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
