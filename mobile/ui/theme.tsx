import React, { createContext, useContext, useEffect, useMemo, useState } from "react";
import { useColorScheme } from "react-native";

import { loadPref, savePref } from "./storage";

// Colours and type from solaceo.com.au (harbor/templates.py and static/ai/styles.css):
// warm paper and deep tide ink in light, deep sea-glass in dark, Fraunces for
// headings and Solaceo's voice, Figtree for everything else.
export type Palette = {
  mode: "light" | "dark";
  bg: string;         // page
  shell: string;      // menus, sheets
  surface: string;    // cards
  surfaceHover: string;
  user: string;       // your chat bubble
  border: string;
  borderStrong: string;
  ink: string;
  inkSoft: string;
  muted: string;
  accent: string;     // tide
  accentInk: string;
  accentGlow: string;
  glass: string;      // mint notice
  butter: string;     // primary call to action
  butterInk: string;
  apricot: string;
  danger: string;
  dangerBg: string;
  help: string;       // "Help now"
};

export const LIGHT: Palette = {
  mode: "light",
  bg: "#fbf9f5",
  shell: "#f2ede5",
  surface: "#ffffff",
  surfaceHover: "#f2ede5",
  user: "#eef5f1",
  border: "#e6e0d6",
  borderStrong: "#d6cec1",
  ink: "#10262b",
  inkSoft: "#3d5257",
  muted: "#687a7d",
  accent: "#2f6f69",
  accentInk: "#ffffff",
  accentGlow: "rgba(47, 111, 105, 0.10)",
  glass: "#c8ebd8",
  butter: "#f7e7a6",
  butterInk: "#2b2614",
  apricot: "#f5c8a4",
  danger: "#b91c1c",
  dangerBg: "rgba(185, 28, 28, 0.08)",
  help: "#b3412e",
};

export const DARK: Palette = {
  mode: "dark",
  bg: "#0e1d21",
  shell: "#13262b",
  surface: "#172c31",
  surfaceHover: "#1e363c",
  user: "#1e363c",
  border: "rgba(234, 242, 239, 0.09)",
  borderStrong: "rgba(234, 242, 239, 0.18)",
  ink: "#eaf2ef",
  inkSoft: "#b5c4c1",
  muted: "#8a9c99",
  accent: "#8fd1c4",
  accentInk: "#0e1d21",
  accentGlow: "rgba(143, 209, 196, 0.14)",
  glass: "#9fd8bc",
  butter: "#ecd98d",
  butterInk: "#1f1b0c",
  apricot: "#e9b48d",
  danger: "#f87171",
  dangerBg: "rgba(248, 113, 113, 0.12)",
  help: "#f2a08e",
};

export const FONTS = {
  display: "Fraunces_400Regular",
  displayMedium: "Fraunces_500Medium",
  text: "Figtree_400Regular",
  textMedium: "Figtree_500Medium",
  textSemi: "Figtree_600SemiBold",
  textBold: "Figtree_700Bold",
};

type ThemeValue = { t: Palette; toggle: () => void };
const ThemeContext = createContext<ThemeValue>({ t: LIGHT, toggle: () => {} });

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const system = useColorScheme();
  const [choice, setChoice] = useState<"light" | "dark" | null>(null);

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
