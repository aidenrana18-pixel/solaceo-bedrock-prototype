import React, { useEffect, useMemo, useRef } from "react";
import { StyleSheet, View } from "react-native";
import { WebView } from "react-native-webview";

import { hapticSelection } from "./haptics";
import { buildOrbArcHtml } from "./orbArcHtml";
import type { OrbId } from "./orbArtworkJs";
import { useTheme } from "./theme";

export type OrbArcCarouselProps = {
  activeOrbId: OrbId;
  onFocusOrb: (id: OrbId) => void;
};

const NativeWebView = WebView as unknown as React.ComponentType<Record<string, unknown>>;

export default function OrbArcCarousel({ activeOrbId, onFocusOrb }: OrbArcCarouselProps) {
  const { t } = useTheme();
  const webRef = useRef<{ injectJavaScript?: (script: string) => void } | null>(null);
  const lastReportedRef = useRef<OrbId>(activeOrbId);

  const html = useMemo(
    () => buildOrbArcHtml({ dark: t.mode === "dark", initialOrb: activeOrbId }),
    [t.mode] // eslint-disable-line react-hooks/exhaustive-deps
  );

  useEffect(() => {
    if (activeOrbId !== lastReportedRef.current) {
      lastReportedRef.current = activeOrbId;
      webRef.current?.injectJavaScript?.(
        `window.__solaceoFocusOrb && window.__solaceoFocusOrb(${JSON.stringify(activeOrbId)}); true;`
      );
    }
  }, [activeOrbId]);

  const handleMessage = (raw: string) => {
    try {
      const msg = JSON.parse(raw) as { type?: string; id?: OrbId };
      if (msg.type === "focus" && msg.id) {
        lastReportedRef.current = msg.id;
        hapticSelection();
        onFocusOrb(msg.id);
      }
    } catch {
      // Ignore malformed messages
    }
  };

  return (
    <View style={[styles.wrap, { backgroundColor: t.bg }]}>
      <NativeWebView
        ref={webRef}
        key={t.mode}
        source={{ html }}
        style={[styles.webview, { backgroundColor: t.bg }]}
        originWhitelist={["*"]}
        javaScriptEnabled
        domStorageEnabled={false}
        allowFileAccess={false}
        allowUniversalAccessFromFileURLs={false}
        scrollEnabled={false}
        bounces={false}
        overScrollMode="never"
        showsHorizontalScrollIndicator={false}
        showsVerticalScrollIndicator={false}
        onShouldStartLoadWithRequest={(req: { url?: string }) =>
          !req.url || req.url === "about:blank" || req.url.startsWith("about:") || req.url.startsWith("data:")
        }
        onMessage={(e: { nativeEvent?: { data?: string } }) => {
          if (e.nativeEvent?.data) handleMessage(e.nativeEvent.data);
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
  webview: {
    flex: 1,
  },
});
