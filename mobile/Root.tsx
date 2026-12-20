import React, { useState } from "react";
import { ActivityIndicator, StyleSheet, View } from "react-native";
import { useFonts } from "expo-font";
import { InstrumentSerif_400Regular } from "@expo-google-fonts/instrument-serif/400Regular";
import { InstrumentSerif_400Regular_Italic } from "@expo-google-fonts/instrument-serif/400Regular_Italic";
import { Newsreader_300Light } from "@expo-google-fonts/newsreader/300Light";
import { Newsreader_300Light_Italic } from "@expo-google-fonts/newsreader/300Light_Italic";
import { Newsreader_400Regular } from "@expo-google-fonts/newsreader/400Regular";
import { Newsreader_400Regular_Italic } from "@expo-google-fonts/newsreader/400Regular_Italic";
import { Inter_400Regular } from "@expo-google-fonts/inter/400Regular";
import { Inter_500Medium } from "@expo-google-fonts/inter/500Medium";
import { Inter_600SemiBold } from "@expo-google-fonts/inter/600SemiBold";

import SolaceoChat, { ChatCommand } from "./App";
import MindScreen from "./autonomous/MindScreen";
import { useNeuralStatus } from "./autonomous/useNeuralStatus";
import { AppStateProvider } from "./ui/appState";
import HelpScreen from "./ui/help";
import LiquidGlassOnboarding, { AuthProviderChoice } from "./ui/LiquidGlassOnboarding";
import Menu, { MenuAction } from "./ui/menu";
import SignUpScreen from "./ui/SignUpScreen";
import SpaceScreen, { SpaceView } from "./ui/space";
import { ThemeProvider, useTheme } from "./ui/theme";
import ToolScreen, { ToolName } from "./ui/tools";

type Overlay =
  | { kind: "mind" }
  | { kind: "help" }
  | { kind: "tool"; name: ToolName }
  | { kind: "space"; view: SpaceView }
  | { kind: "signup" }
  | null;

// One Solaceo, styled like solaceo.com.au. The chat is the app. The website's
// sidebar is the menu: calming tools, your space, help now, and Solaceo's mind,
// which is Solaceo Autonomous seen from inside Solaceo AI. The chat stays
// mounted under everything, so a conversation in progress is never lost.
export default function Root() {
  const [fontsLoaded] = useFonts({
    InstrumentSerif_400Regular,
    InstrumentSerif_400Regular_Italic,
    Newsreader_300Light,
    Newsreader_300Light_Italic,
    Newsreader_400Regular,
    Newsreader_400Regular_Italic,
    Inter_400Regular,
    Inter_500Medium,
    Inter_600SemiBold,
  });
  if (!fontsLoaded) {
    return <View style={[styles.fill, styles.center]}><ActivityIndicator color="#A8A29B" /></View>;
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
  const [showOnboarding, setShowOnboarding] = useState(true);
  const [startMode, setStartMode] = useState<"login" | "companion">("login");
  const [replayNonce, setReplayNonce] = useState(0);
  const [authProvider, setAuthProvider] = useState<AuthProviderChoice | null>(null);

  const send = (c: Omit<ChatCommand, "n">) => setCommand({ ...(c as ChatCommand), n: Date.now() });
  const open = (o: Overlay) => {
    if (o?.kind === "mind") setMindMounted(true);
    setOverlay(o);
  };
  const openLoginView = () => {
    setOverlay(null);
    setStartMode("login");
    setReplayNonce((n) => n + 1);
    setShowOnboarding(true);
  };
  const replayIntro = () => {
    setOverlay(null);
    setStartMode("companion");
    setReplayNonce((n) => n + 1);
    setShowOnboarding(true);
  };

  const onMenu = (a: MenuAction) => {
    switch (a.kind) {
      case "new": case "chat": case "privacy": case "account":
        setOverlay(null);
        send({ kind: a.kind });
        break;
      case "mind": open({ kind: "mind" }); break;
      case "help": open({ kind: "help" }); break;
      case "replay": replayIntro(); break;
      case "tool": open({ kind: "tool", name: a.name }); break;
      case "space": open({ kind: "space", view: a.view }); break;
      case "signup": open({ kind: "signup" }); break;
    }
  };

  const mindOpen = overlay?.kind === "mind";
  const close = () => setOverlay(null);

  return (
    <View style={[styles.fill, { backgroundColor: t.bg }]}>
      <View style={[styles.fill, overlay && overlay.kind !== "signup" && styles.hidden]}>
        <SolaceoChat
          mindPercent={status?.overall_percent ?? null}
          authProvider={authProvider}
          onOpenMind={() => open({ kind: "mind" })}
          onOpenMenu={() => setMenuOpen(true)}
          onOpenHelp={() => open({ kind: "help" })}
          onOpenLoginView={openLoginView}
          onReplayIntro={replayIntro}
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
      {overlay?.kind === "signup" ? (
        <SignUpScreen
          onClose={close}
          onChoose={(choice) => {
            // UI only for now: remember Google/Apple like the intro does; no account is created.
            if (choice === "google" || choice === "apple") setAuthProvider(choice);
            close();
          }}
        />
      ) : null}
      <Menu open={menuOpen} onClose={() => setMenuOpen(false)} onAction={onMenu} mindPercent={status?.overall_percent ?? null} />
      <LiquidGlassOnboarding
        visible={showOnboarding}
        dark={t.mode === "dark"}
        startMode={startMode}
        replayNonce={replayNonce}
        onComplete={(provider) => {
          setAuthProvider(provider);
          setShowOnboarding(false);
        }}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  fill: { flex: 1 },
  center: { alignItems: "center", justifyContent: "center", backgroundColor: "#F7F3EE" },
  hidden: { display: "none" },
});
