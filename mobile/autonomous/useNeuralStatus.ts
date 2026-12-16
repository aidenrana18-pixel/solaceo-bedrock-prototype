import { useCallback, useEffect, useRef, useState } from "react";
import { AppState } from "react-native";

import { NeuralStatus, REFRESH_MS, fetchNeuralStatus } from "./status";

// One shared reading of Solaceo Autonomous for the whole app. Polls every
// minute while the app is in the foreground; the free host may take a moment
// to wake, so the last good reading is kept when a refresh fails.
export function useNeuralStatus() {
  const [status, setStatus] = useState<NeuralStatus | null>(null);
  const [error, setError] = useState("");
  const inFlight = useRef<AbortController | null>(null);

  const refresh = useCallback(async () => {
    inFlight.current?.abort();
    const controller = new AbortController();
    inFlight.current = controller;
    try {
      setStatus(await fetchNeuralStatus(controller.signal));
      setError("");
    } catch (cause) {
      if (controller.signal.aborted) return;
      setError(cause instanceof Error ? cause.message : "Live state unavailable.");
    }
  }, []);

  useEffect(() => {
    void refresh();
    let timer: ReturnType<typeof setInterval> | null = setInterval(() => void refresh(), REFRESH_MS);
    const sub = AppState.addEventListener("change", (state) => {
      if (state === "active") {
        void refresh();
        if (!timer) timer = setInterval(() => void refresh(), REFRESH_MS);
      } else if (timer) {
        clearInterval(timer);
        timer = null;
      }
    });
    return () => {
      if (timer) clearInterval(timer);
      sub.remove();
      inFlight.current?.abort();
    };
  }, [refresh]);

  return { status, error, refresh };
}
