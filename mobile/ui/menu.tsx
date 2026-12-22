import React, { useEffect, useRef } from "react";
import { Animated, Dimensions, Pressable, SafeAreaView, ScrollView, Switch, Text, View } from "react-native";

import { useAppState } from "./appState";
import { hapticSelection } from "./haptics";
import PastelOrb from "./PastelOrb";
import { SpaceView } from "./space";
import { FONTS, useTheme } from "./theme";
import { TOOLS, ToolName } from "./tools";

export type MenuAction =
  | { kind: "new" }
  | { kind: "chat" }
  | { kind: "privacy" }
  | { kind: "account" }
  | { kind: "signup" }
  | { kind: "mind" }
  | { kind: "help" }
  | { kind: "replay" }
  | { kind: "tool"; name: ToolName }
  | { kind: "space"; view: SpaceView };

const STEPS: Array<[string, string]> = [
  ["chat", "Send your first message"],
  ["tool", "Try a calming tool"],
  ["mood", "Do a mood check-in"],
  ["voice", "Try voice"],
];

// The website's sidebar, as a slide-in menu.
export default function Menu({ open, onClose, onAction, mindPercent }: {
  open: boolean; onClose: () => void; onAction: (a: MenuAction) => void; mindPercent: number | null;
}) {
  const { t, toggle } = useTheme();
  const { settings, updateSettings } = useAppState();
  const width = Math.min(320, Dimensions.get("window").width * 0.86);
  const x = useRef(new Animated.Value(-width)).current;

  useEffect(() => {
    Animated.timing(x, { toValue: open ? 0 : -width, duration: 220, useNativeDriver: true }).start();
  }, [open, width, x]);

  const go = (a: MenuAction) => { hapticSelection(); onClose(); onAction(a); };
  const doneCount = STEPS.filter(([k]) => settings.steps[k]).length;

  const Item = ({ title, onPress, glyph, right, color }: { title: string; onPress: () => void; glyph?: string; right?: string; color?: string }) => (
    <Pressable
      onPress={onPress}
      accessibilityRole="button"
      style={({ pressed }) => ({ flexDirection: "row", alignItems: "center", gap: 10, paddingVertical: 10, paddingHorizontal: 12, borderRadius: 12, backgroundColor: pressed ? t.surface : "transparent" })}
    >
      {glyph ? <Text style={{ width: 22, textAlign: "center", fontSize: 15, color: color || t.inkSoft }}>{glyph}</Text> : null}
      <Text style={{ flex: 1, fontFamily: FONTS.textMedium, fontSize: 15, color: color || t.ink }}>{title}</Text>
      {right ? <Text style={{ fontFamily: FONTS.textSemi, fontSize: 12, color: t.accent }}>{right}</Text> : null}
    </Pressable>
  );
  const Section = ({ children }: { children: string }) => (
    <Text style={{ fontFamily: FONTS.textSemi, fontSize: 12, color: t.muted, marginTop: 18, marginBottom: 4, marginLeft: 12 }}>{children}</Text>
  );

  return (
    <View pointerEvents={open ? "auto" : "none"} style={{ position: "absolute", top: 0, bottom: 0, left: 0, right: 0, zIndex: 20 }}>
      <Pressable
        onPress={onClose}
        accessibilityLabel="Close menu"
        style={{ position: "absolute", top: 0, bottom: 0, left: 0, right: 0, backgroundColor: open ? (t.mode === "dark" ? "rgba(0,0,0,0.52)" : "rgba(23,22,21,0.22)") : "transparent" }}
      />
      <Animated.View style={{ position: "absolute", top: 0, bottom: 0, left: 0, width, backgroundColor: t.shell, transform: [{ translateX: x }], borderRightWidth: 1, borderColor: t.border }}>
        <SafeAreaView style={{ flex: 1 }}>
          <ScrollView contentContainerStyle={{ padding: 14, paddingBottom: 30 }}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 10, paddingHorizontal: 6, marginBottom: 14 }}>
              <PastelOrb size={30} float={false} />
              <Text style={{ fontFamily: FONTS.displayMedium, fontSize: 25, color: t.ink, letterSpacing: -0.3 }}>Solaceo</Text>
            </View>
            <Pressable
              onPress={() => go({ kind: "new" })}
              accessibilityRole="button"
              style={{ flexDirection: "row", alignItems: "center", gap: 8, backgroundColor: t.surface, borderColor: t.border, borderWidth: 1, borderRadius: 12, paddingVertical: 11, paddingHorizontal: 14 }}
            >
              <Text style={{ fontSize: 18, color: t.ink }}>+</Text>
              <Text style={{ fontFamily: FONTS.textSemi, fontSize: 15, color: t.ink }}>New chat</Text>
            </Pressable>

            <Section>Workspace</Section>
            <Item glyph="💬" title="Chat & Voice" onPress={() => go({ kind: "chat" })} />
            <Item glyph="✺" title="Solaceo's mind" right={typeof mindPercent === "number" ? `${Math.round(mindPercent)}%` : undefined} onPress={() => go({ kind: "mind" })} />
            <Item glyph="🛡" title="Privacy & boundaries" onPress={() => go({ kind: "privacy" })} />
            <Item glyph="👤" title="Account" onPress={() => go({ kind: "account" })} />
            <Item glyph="✚" title="Create account" onPress={() => go({ kind: "signup" })} />

            <Section>Self-guided tools</Section>
            {(Object.keys(TOOLS) as ToolName[]).map((name) => (
              <Item key={name} glyph={TOOLS[name].glyph} title={TOOLS[name].title} onPress={() => go({ kind: "tool", name })} />
            ))}

            <Section>Your space</Section>
            <Item glyph="◐" title="Mood check-in" onPress={() => go({ kind: "space", view: "mood" })} />
            <Item glyph="✎" title="Journal" onPress={() => go({ kind: "space", view: "journal" })} />
            <Item glyph="❀" title="What helps me (memory)" onPress={() => go({ kind: "space", view: "memory" })} />

            {doneCount < STEPS.length ? (
              <View style={{ marginTop: 18, padding: 14, borderRadius: 14, backgroundColor: t.surface, borderWidth: 1, borderColor: t.border }}>
                <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "baseline" }}>
                  <Text style={{ fontFamily: FONTS.displayMedium, fontSize: 16, color: t.ink }}>Get started</Text>
                  <Text style={{ fontFamily: FONTS.text, fontSize: 12, color: t.muted }}>{`${doneCount} of ${STEPS.length}`}</Text>
                </View>
                <View style={{ height: 5, borderRadius: 5, backgroundColor: t.border, marginVertical: 10, overflow: "hidden" }}>
                  <View style={{ height: 5, width: `${(doneCount / STEPS.length) * 100}%`, backgroundColor: t.accent }} />
                </View>
                {STEPS.map(([k, label]) => (
                  <View key={k} style={{ flexDirection: "row", alignItems: "center", gap: 8, marginTop: 4 }}>
                    <View style={{ width: 14, height: 14, borderRadius: 7, borderWidth: 1.5, borderColor: settings.steps[k] ? t.accent : t.borderStrong, backgroundColor: settings.steps[k] ? t.accent : "transparent" }} />
                    <Text style={{ fontFamily: FONTS.text, fontSize: 13, color: settings.steps[k] ? t.muted : t.inkSoft, textDecorationLine: settings.steps[k] ? "line-through" : "none" }}>{label}</Text>
                  </View>
                ))}
              </View>
            ) : null}

            <View style={{ marginTop: 18, gap: 4 }}>
              <View style={{ flexDirection: "row", alignItems: "center", paddingHorizontal: 12, paddingVertical: 6 }}>
                <Text style={{ flex: 1, fontFamily: FONTS.textMedium, fontSize: 14, color: t.ink }}>Speak text replies</Text>
                <Switch
                  value={settings.speakReplies}
                  onValueChange={(v) => updateSettings({ speakReplies: v })}
                  trackColor={{ true: t.accent, false: t.borderStrong }}
                  accessibilityLabel="Speak text replies"
                />
              </View>
              <Item glyph={t.mode === "dark" ? "☀" : "☾"} title={t.mode === "dark" ? "Switch to light theme" : "Switch to dark theme"} onPress={() => { hapticSelection(); toggle(); }} />
              <Item glyph="↺" title="Replay Liquid Glass intro" onPress={() => go({ kind: "replay" })} />
              <Item glyph="☎" title="Help now" color={t.help} onPress={() => go({ kind: "help" })} />
            </View>
            <Text style={{ fontFamily: FONTS.text, fontSize: 12, color: t.muted, marginTop: 14, marginLeft: 12 }}>Research preview. Synthetic test content only.</Text>
          </ScrollView>
        </SafeAreaView>
      </Animated.View>
    </View>
  );
}
