import React, { useEffect, useMemo, useRef } from "react";
import { StyleSheet, View } from "react-native";

import type { OrbArcCarouselProps } from "./OrbArcCarousel";
import { buildOrbArcHtml } from "./orbArcHtml";
import type { OrbId } from "./orbArtworkJs";
import { useTheme } from "./theme";

export default function OrbArcCarousel({ activeOrbId, onFocusOrb }: OrbArcCarouselProps) {
  const { t } = useTheme();
  const iframeRef = useRef<HTMLIFrameElement | null>(null);
  const lastReportedRef = useRef<OrbId>(activeOrbId);

  const html = useMemo(
    () => buildOrbArcHtml({ dark: t.mode === "dark", initialOrb: activeOrbId }),
    [t.mode] // eslint-disable-line react-hooks/exhaustive-deps
  );

  useEffect(() => {
    if (activeOrbId !== lastReportedRef.current) {
      lastReportedRef.current = activeOrbId;
      try {
        const win = iframeRef.current?.contentWindow as { __solaceoFocusOrb?: (id: string) => void } | null;
        win?.__solaceoFocusOrb?.(activeOrbId);
      } catch {
        // Ignore cross-origin edge cases
      }
    }
  }, [activeOrbId]);

  useEffect(() => {
    const onMessage = (event: MessageEvent) => {
      if (iframeRef.current?.contentWindow && event.source !== iframeRef.current.contentWindow) return;
      const data = event.data as { type?: string; id?: OrbId } | null;
      if (data?.type === "focus" && data.id) {
        lastReportedRef.current = data.id;
        onFocusOrb(data.id);
      }
    };
    window.addEventListener("message", onMessage);
    return () => window.removeEventListener("message", onMessage);
  }, [onFocusOrb]);

  return (
    <View style={[styles.wrap, { backgroundColor: t.bg }]}>
      <iframe
        ref={iframeRef}
        key={t.mode}
        title="Solaceo Companion Orb Carousel"
        srcDoc={html}
        style={{
          width: "100%",
          height: "100%",
          border: "none",
          display: "block",
          backgroundColor: t.bg,
        }}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: {
    height: 148,
    width: "100%",
  },
});
