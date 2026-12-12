import React, { useState } from "react";
import { Pressable, SafeAreaView, StyleSheet, Text, View } from "react-native";

import SolaceoChat from "./App";
import AutonomousScreen from "./autonomous/AutonomousScreen";
import NeuralMapScreen from "./autonomous/NeuralMapScreen";

type Tab = "ai" | "autonomous" | "neural";

const TABS: Array<{ id: Tab; label: string; glyph: string }> = [
  { id: "ai", label: "Solaceo AI", glyph: "◐" },
  { id: "autonomous", label: "Autonomous", glyph: "◈" },
  { id: "neural", label: "Neural map", glyph: "✺" },
];

// One app, three tabs. Screens stay mounted once opened so a chat in progress,
// or the neural map's loaded scene, survives switching tabs.
export default function Root() {
  const [tab, setTab] = useState<Tab>("ai");
  const [opened, setOpened] = useState<Record<Tab, boolean>>({ ai: true, autonomous: false, neural: false });

  const go = (next: Tab) => {
    setOpened((cur) => (cur[next] ? cur : { ...cur, [next]: true }));
    setTab(next);
  };

  return (
    <View style={styles.root}>
      <View style={[styles.screen, tab !== "ai" && styles.hidden]}>
        <SolaceoChat />
      </View>
      {opened.autonomous ? (
        <View style={[styles.screen, tab !== "autonomous" && styles.hidden]}>
          <AutonomousScreen active={tab === "autonomous"} onOpenMap={() => go("neural")} />
        </View>
      ) : null}
      {opened.neural ? (
        <View style={[styles.screen, tab !== "neural" && styles.hidden]}>
          <NeuralMapScreen />
        </View>
      ) : null}

      <SafeAreaView style={styles.tabBarSafe}>
        <View style={styles.tabBar} accessibilityRole="tablist">
          {TABS.map((t) => {
            const active = t.id === tab;
            return (
              <Pressable
                key={t.id}
                onPress={() => go(t.id)}
                style={styles.tab}
                accessibilityRole="tab"
                accessibilityState={{ selected: active }}
                accessibilityLabel={t.label}
              >
                <Text style={[styles.glyph, active && styles.active]}>{t.glyph}</Text>
                <Text style={[styles.label, active && styles.active]}>{t.label}</Text>
              </Pressable>
            );
          })}
        </View>
      </SafeAreaView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: "#0d0e11" },
  screen: { flex: 1 },
  hidden: { display: "none" },
  tabBarSafe: { backgroundColor: "#0b0c10", borderTopWidth: StyleSheet.hairlineWidth, borderTopColor: "#262a35" },
  tabBar: { flexDirection: "row", paddingTop: 6, paddingBottom: 4 },
  tab: { flex: 1, alignItems: "center", paddingVertical: 4, minHeight: 44, justifyContent: "center" },
  glyph: { color: "#6b7385", fontSize: 18, lineHeight: 20 },
  label: { color: "#6b7385", fontSize: 11, fontWeight: "600", marginTop: 2 },
  active: { color: "#4fd1c5" },
});
