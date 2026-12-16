import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

import { setChatContext } from "../config";
import { Region } from "./crisis";
import { loadJson, saveJson } from "./storage";

// "Your space", as on solaceo.com.au: mood check-ins, journal, "what helps me"
// notes and parked worries, kept on this phone only.
export type Mood = { ts: number; mood: number; note: string };
export type JournalEntry = { ts: number; text: string };
export type Worry = { text: string; kind: "" | "act" | "let" };
export type Space = {
  memoryOn: boolean;
  memory: string[];
  moods: Mood[];
  journal: JournalEntry[];
  worries: Worry[];
};
type Settings = {
  region: Region;
  adultConfirmed: boolean;
  noticeClosed: boolean;
  speakReplies: boolean;
  steps: Record<string, boolean>;
};

const EMPTY_SPACE: Space = { memoryOn: false, memory: [], moods: [], journal: [], worries: [] };
const DEFAULT_SETTINGS: Settings = { region: null, adultConfirmed: false, noticeClosed: false, speakReplies: false, steps: {} };

export const MOODS = ["Very low", "Low", "Okay", "Good", "Great"];

type AppStateValue = {
  ready: boolean;
  space: Space;
  settings: Settings;
  updateSpace: (fn: (s: Space) => Space) => void;
  updateSettings: (patch: Partial<Settings>) => void;
  markStep: (step: "chat" | "tool" | "mood" | "voice") => void;
  addJournal: (text: string) => void;
  clearSpace: () => void;
};

const Ctx = createContext<AppStateValue | null>(null);

export function AppStateProvider({ children }: { children: React.ReactNode }) {
  const [ready, setReady] = useState(false);
  const [space, setSpace] = useState<Space>(EMPTY_SPACE);
  const [settings, setSettings] = useState<Settings>(DEFAULT_SETTINGS);

  useEffect(() => {
    void Promise.all([loadJson("space", EMPTY_SPACE), loadJson("settings", DEFAULT_SETTINGS)]).then(([sp, st]) => {
      setSpace(sp);
      setSettings(st);
      setReady(true);
    });
  }, []);

  // Keep what each chat turn carries in step with the person's choices.
  useEffect(() => {
    setChatContext({
      locale: settings.region,
      adultConfirmed: settings.adultConfirmed,
      memoryItems: space.memoryOn ? space.memory.slice(0, 20) : null,
    });
  }, [settings.region, settings.adultConfirmed, space.memoryOn, space.memory]);

  const updateSpace = useCallback((fn: (s: Space) => Space) => {
    setSpace((cur) => {
      const next = fn(cur);
      void saveJson("space", next);
      return next;
    });
  }, []);

  const updateSettings = useCallback((patch: Partial<Settings>) => {
    setSettings((cur) => {
      const next = { ...cur, ...patch };
      void saveJson("settings", next);
      return next;
    });
  }, []);

  const value = useMemo<AppStateValue>(() => ({
    ready,
    space,
    settings,
    updateSpace,
    updateSettings,
    markStep: (step) => {
      if (settings.steps[step]) return;
      updateSettings({ steps: { ...settings.steps, [step]: true } });
    },
    addJournal: (text) => updateSpace((s) => ({ ...s, journal: [{ ts: Date.now(), text }, ...s.journal].slice(0, 500) })),
    clearSpace: () => updateSpace(() => EMPTY_SPACE),
  }), [ready, space, settings, updateSpace, updateSettings]);

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAppState(): AppStateValue {
  const value = useContext(Ctx);
  if (!value) throw new Error("useAppState must be used inside AppStateProvider");
  return value;
}
