import React, { useEffect, useMemo, useRef, useState } from "react";
import { Animated, Easing, Pressable, SafeAreaView, StatusBar, StyleSheet, Text, View } from "react-native";
import { WebView } from "react-native-webview";

import { hapticLight, hapticMedium, hapticSelection, hapticSuccess } from "./haptics";
import { buildLiquidGlassHtml } from "./liquidGlassHtml";
import { FONTS, useTheme } from "./theme";

export type AuthProviderChoice = "google" | "apple" | "solaceo";

export type LiquidGlassOnboardingProps = {
  visible: boolean;
  dark?: boolean;
  startMode?: "login" | "companion";
  replayNonce: number;
  onComplete: (provider: AuthProviderChoice) => void;
};

type OnboardingEvent =
  | { type: "haptic"; style?: "light" | "medium" | "selection" | "success" }
  | { type: "auth"; provider?: AuthProviderChoice }
  | { type: "enter"; provider?: AuthProviderChoice };

const NativeWebView = WebView as unknown as React.ComponentType<Record<string, unknown>>;

export default function LiquidGlassOnboarding({
  visible,
  dark = false,
  startMode = "login",
  replayNonce,
  onComplete,
}: LiquidGlassOnboardingProps) {
  const { t } = useTheme();
  const [mounted, setMounted] = useState(visible);
  const fade = useRef(new Animated.Value(visible ? 1 : 0)).current;
  const webRef = useRef<{ injectJavaScript?: (script: string) => void } | null>(null);
  const completedRef = useRef(false);

  const html = useMemo(() => buildLiquidGlassHtml({ dark, startMode }), [dark, startMode]);

  useEffect(() => {
    if (visible) {
      completedRef.current = false;
      setMounted(true);
      Animated.timing(fade, {
        toValue: 1,
        duration: 240,
        easing: Easing.out(Easing.cubic),
        useNativeDriver: true,
      }).start();
      if (replayNonce > 0) {
        webRef.current?.injectJavaScript?.(
          `window.__solaceoStage && window.__solaceoStage(${JSON.stringify(startMode)}); true;`
        );
      }
      return;
    }

    Animated.timing(fade, {
      toValue: 0,
      duration: 340,
      easing: Easing.out(Easing.cubic),
      useNativeDriver: true,
    }).start(({ finished }) => {
      if (finished) setMounted(false);
    });
  }, [fade, replayNonce, startMode, visible]);

  if (!mounted) return null;

  const finish = (provider: AuthProviderChoice) => {
    if (completedRef.current) return;
    completedRef.current = true;
    onComplete(provider);
  };

  const handleMessage = (raw: string) => {
    let msg: OnboardingEvent | null = null;
    try {
      msg = JSON.parse(raw) as OnboardingEvent;
    } catch {
      return;
    }
    if (!msg) return;
    if (msg.type === "haptic") {
      if (msg.style === "success") hapticSuccess();
      else if (msg.style === "selection") hapticSelection();
      else if (msg.style === "medium") hapticMedium();
      else hapticLight();
      return;
    }
    if (msg.type === "enter") {
      finish(msg.provider ?? "solaceo");
    }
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
      <StatusBar barStyle={dark ? "light-content" : "dark-content"} />
      <NativeWebView
        ref={webRef}
        key={`${dark ? "dark" : "light"}-${startMode}-${replayNonce}`}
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
      <SafeAreaView pointerEvents="box-none" style={styles.topBarWrap}>
        <View pointerEvents="box-none" style={styles.topBar}>
          <Pressable
            onPress={() => {
              hapticSelection();
              finish("solaceo");
            }}
            style={({ pressed }) => [
              styles.skipPill,
              {
                backgroundColor: dark ? "rgba(255,255,255,0.12)" : "rgba(255,255,255,0.82)",
                borderColor: t.borderStrong,
                transform: [{ scale: pressed ? 0.96 : 1 }],
              },
            ]}
            accessibilityRole="button"
            accessibilityLabel="Skip to Companion sanctuary"
          >
            <Text style={[styles.skipText, { color: t.inkSoft }]}>Skip</Text>
          </Pressable>
        </View>
      </SafeAreaView>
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
  webview: {
    flex: 1,
  },
  topBarWrap: {
    position: "absolute",
    top: 0,
    left: 0,
    right: 0,
    zIndex: 70,
  },
  topBar: {
    flexDirection: "row",
    justifyContent: "flex-end",
    paddingHorizontal: 14,
    paddingTop: 10,
  },
  skipPill: {
    height: 32,
    paddingHorizontal: 13,
    borderRadius: 999,
    borderWidth: 1,
    alignItems: "center",
    justifyContent: "center",
  },
  skipText: {
    fontFamily: FONTS.textMedium,
    fontSize: 12,
  },
});
