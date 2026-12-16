import React, { useState } from "react";
import { ActivityIndicator, StyleSheet, View } from "react-native";
import { useFonts } from "expo-font";
import { Fraunces_400Regular } from "@expo-google-fonts/fraunces/400Regular";
import { Fraunces_500Medium } from "@expo-google-fonts/fraunces/500Medium";
import { Figtree_400Regular } from "@expo-google-fonts/figtree/400Regular";
import { Figtree_500Medium } from "@expo-google-fonts/figtree/500Medium";
import { Figtree_600SemiBold } from "@expo-google-fonts/figtree/600SemiBold";
import { Figtree_700Bold } from "@expo-google-fonts/figtree/700Bold";

import SolaceoChat, { ChatCommand } from "./App";
import MindScreen from "./autonomous/MindScreen";
import { useNeuralStatus } from "./autonomous/useNeuralStatus";
import { AppStateProvider } from "./ui/appState";
import HelpScreen from "./ui/help";
import Menu, { MenuAction } from "./ui/menu";
import SpaceScreen, { SpaceView } from "./ui/space";
import { ThemeProvider, useTheme } from "./ui/theme";
import ToolScreen, { ToolName } from "./ui/tools";

type Overlay =
  | { kind: "mind" }
  | { kind: "help" }
  | { kind: "tool"; name: ToolName }
  | { kind: "space"; view: SpaceView }
  | null;

// One Solaceo, styled like solaceo.com.au. The chat is the app. The website's
// sidebar is the menu: calming tools, your space, help now, and Solaceo's mind,
// which is Solaceo Autonomous seen from inside Solaceo AI. The chat stays
// mounted under everything, so a conversation in progress is never lost.
export default function Root() {
  const [fontsLoaded] = useFonts({
    Fraunces_400Regular, Fraunces_500Medium,
    Figtree_400Regular, Figtree_500Medium, Figtree_600SemiBold, Figtree_700Bold,
  });
  if (!fontsLoaded) {
    return <View style={[styles.fill, styles.center]}><ActivityIndicator color="#2f6f69" /></View>;
  }
  return (
    <ThemeProvider>
      <AppStateProvider>
        <Shell />
      </AppStateProvider>
    </ThemeProvider>
  );
}

function Shell() {
  const { t } = useTheme();
  const { status, error, refresh } = useNeuralStatus();
  const [overlay, setOverlay] = useState<Overlay>(null);
  const [mindMounted, setMindMounted] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [command, setCommand] = useState<ChatCommand | null>(null);

  const send = (c: Omit<ChatCommand, "n">) => setCommand({ ...(c as ChatCommand), n: Date.now() });
  const open = (o: Overlay) => {
    if (o?.kind === "mind") setMindMounted(true);
    setOverlay(o);
  };

  const onMenu = (a: MenuAction) => {
    switch (a.kind) {
      case "new": case "chat": case "privacy": case "account":
        setOverlay(null);
        send({ kind: a.kind });
        break;
      case "mind": open({ kind: "mind" }); break;
      case "help": open({ kind: "help" }); break;
      case "tool": open({ kind: "tool", name: a.name }); break;
      case "space": open({ kind: "space", view: a.view }); break;
    }
  };

  const mindOpen = overlay?.kind === "mind";
  const close = () => setOverlay(null);

  return (
    <View style={[styles.fill, { backgroundColor: t.bg }]}>
      <View style={[styles.fill, overlay && styles.hidden]}>
        <SolaceoChat
          mindPercent={status?.overall_percent ?? null}
          onOpenMind={() => open({ kind: "mind" })}
          onOpenMenu={() => setMenuOpen(true)}
          onOpenHelp={() => open({ kind: "help" })}
          command={command}
        />
      </View>
      {mindMounted ? (
        <View style={[styles.fill, !mindOpen && styles.hidden]}>
          <MindScreen status={status} error={error} onRefresh={refresh} onClose={close} />
        </View>
      ) : null}
      {overlay?.kind === "help" ? <HelpScreen onClose={close} /> : null}
      {overlay?.kind === "tool" ? (
        <ToolScreen
          name={overlay.name}
          onClose={close}
          onTalk={(text) => { setOverlay(null); send({ kind: "draft", text } as Omit<ChatCommand, "n">); }}
        />
      ) : null}
      {overlay?.kind === "space" ? <SpaceScreen view={overlay.view} onClose={close} /> : null}
      <Menu open={menuOpen} onClose={() => setMenuOpen(false)} onAction={onMenu} mindPercent={status?.overall_percent ?? null} />
    </View>
  );
}

const styles = StyleSheet.create({
  fill: { flex: 1 },
  center: { alignItems: "center", justifyContent: "center", backgroundColor: "#fbf9f5" },
  hidden: { display: "none" },
});
