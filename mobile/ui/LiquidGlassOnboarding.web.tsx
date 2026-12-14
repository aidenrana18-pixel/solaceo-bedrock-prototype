import React, { useEffect, useMemo, useRef, useState } from "react";
import { Animated, Easing, Pressable, StyleSheet, Text, View } from "react-native";

import { buildLiquidGlassHtml } from "./liquidGlassHtml";
import { FONTS, useTheme } from "./theme";
import type { AuthProviderChoice, LiquidGlassOnboardingProps } from "./LiquidGlassOnboarding";

type OnboardingEvent = {
  type?: string;
  provider?: AuthProviderChoice;
};

export default function LiquidGlassOnboarding({
  visible,
  dark = false,
  replayNonce,
  onComplete,
}: LiquidGlassOnboardingProps) {
  const { t } = useTheme();
  const [mounted, setMounted] = useState(visible);
  const fade = useRef(new Animated.Value(visible ? 1 : 0)).current;
  const iframeRef = useRef<HTMLIFrameElement | null>(null);
  const completedRef = useRef(false);

  const html = useMemo(() => buildLiquidGlassHtml({ dark }), [dark]);

  useEffect(() => {
    if (visible) {
      completedRef.current = false;
      setMounted(true);
      Animated.timing(fade, {
        toValue: 1,
        duration: 240,
        easing: Easing.out(Easing.cubic),
        useNativeDriver: false,
      }).start();
      if (replayNonce > 0) {
        try {
          const win = iframeRef.current?.contentWindow as { __solaceoReplay?: () => void } | null;
          win?.__solaceoReplay?.();
        } catch {
          // Safe fallback: key change remounts iframe cleanly
        }
      }
      return;
    }

    Animated.timing(fade, {
      toValue: 0,
      duration: 340,
      easing: Easing.out(Easing.cubic),
      useNativeDriver: false,
    }).start(({ finished }) => {
      if (finished) setMounted(false);
    });
  }, [fade, replayNonce, visible]);

  useEffect(() => {
    if (!mounted) return;
    const onMessage = (event: MessageEvent) => {
      if (iframeRef.current?.contentWindow && event.source !== iframeRef.current.contentWindow) return;
      const data = event.data as OnboardingEvent | null;
      if (!data || typeof data !== "object") return;
      if (data.type === "enter" && !completedRef.current) {
        completedRef.current = true;
        onComplete(data.provider ?? "solaceo");
      }
    };
    window.addEventListener("message", onMessage);
    return () => window.removeEventListener("message", onMessage);
  }, [mounted, onComplete]);

  if (!mounted) return null;

  const skip = () => {
    if (completedRef.current) return;
    completedRef.current = true;
    onComplete("solaceo");
  };

  return (
    <Animated.View
      pointerEvents={visible ? "auto" : "none"}
      style={[
        styles.overlay,
        {
          backgroundColor: t.bg,
          opacity: fade,
        },
      ]}
    >
      <iframe
        ref={iframeRef}
        key={`${dark ? "dark" : "light"}-${replayNonce}`}
        title="Solaceo Liquid Glass Onboarding"
        srcDoc={html}
        style={{
          width: "100%",
          height: "100%",
          border: "none",
          display: "block",
          backgroundColor: t.bg,
        }}
      />
      <View pointerEvents="box-none" style={styles.topBar}>
        <Pressable
          onPress={skip}
          style={({ pressed }) => [
            styles.skipPill,
            {
              backgroundColor: dark ? "rgba(255,255,255,0.12)" : "rgba(255,255,255,0.78)",
              borderColor: t.borderStrong,
              transform: [{ scale: pressed ? 0.96 : 1 }],
            },
          ]}
          accessibilityRole="button"
          accessibilityLabel="Skip Liquid Glass intro"
        >
          <Text style={[styles.skipText, { color: t.inkSoft }]}>Skip</Text>
        </Pressable>
      </View>
    </Animated.View>
  );
}

const styles = StyleSheet.create({
  overlay: {
    position: "absolute",
    top: 0,
    left: 0,
    right: 0,
    bottom: 0,
    zIndex: 40,
  },
  topBar: {
    position: "absolute",
    top: 16,
    right: 18,
    zIndex: 50,
  },
  skipPill: {
    paddingHorizontal: 13,
    paddingVertical: 7,
    borderRadius: 999,
    borderWidth: 1,
  },
  skipText: {
    fontFamily: FONTS.textMedium,
    fontSize: 12,
    letterSpacing: 0.2,
  },
});
