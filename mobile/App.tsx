import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  SafeAreaView, ScrollView, StatusBar, StyleSheet, Text, View,
  Pressable, TextInput, KeyboardAvoidingView, Platform, Animated, Easing
} from "react-native";
import { BlurView } from "expo-blur";
import * as Speech from "expo-speech";

import VoicePanel from "./VoicePanel";
import {
  getPreviewConfig,
  newSessionId,
  postPreviewJson,
  setPreviewConfig,
  streamPreviewChat,
  postChatTurn,
  saveCloudConfig,
  clearCloudConfig,
  clearCloudSession,
  loadSavedCloudConfig,
  signInToSolaceo,
  isLiveSolaceo,
} from "./config";
import {
  DailyCheckInModule,
  GratitudeVaultModule,
  GroundingModule,
  INITIAL_PEER_POSTS,
  INITIAL_WINDDOWN,
  PeerCirclesModule,
  PeerPost,
  SleepWindDownModule,
  CrisisCareModule,
  WindDownItem,
} from "./ui/CompanionModules";
import { useAppState } from "./ui/appState";
import { crisisText, REGIONS } from "./ui/crisis";
import { hapticLight, hapticMedium, hapticSelection, hapticSuccess } from "./ui/haptics";
import type { AuthProviderChoice } from "./ui/LiquidGlassOnboarding";
import OrbArcCarousel from "./ui/OrbArcCarousel";
import { COMPANION_ORBS, OrbId } from "./ui/orbArtworkJs";
import PastelOrb from "./ui/PastelOrb";
import { FONTS, Palette, useTheme } from "./ui/theme";

type Screen = "home" | "privacy";
type Message = { role: "user" | "assistant"; text: string };

// Things the menu asks the chat to do. `n` changes on every request.
export type ChatCommand =
  | { n: number; kind: "new" | "chat" | "privacy" | "account" }
  | { n: number; kind: "draft"; text: string };

const MOOD_CHIPS = ["Overwhelmed", "Anxious", "Low Energy", "Reflective", "Hopeful"] as const;

const PROMPT_CHIPS: Array<{ action: "spiral" | "breath" | "peers" | "reframe"; label: string }> = [
  { action: "spiral", label: "Help me untangle a spiral" },
  { action: "breath", label: "Guide a 60s breath reset" },
  { action: "peers", label: "Browse peer circles" },
  { action: "reframe", label: "Reframe a tough thought" },
];

type ChatProps = {
  // Solaceo Autonomous's overall score, shown on the Mind button in the header.
  mindPercent?: number | null;
  authProvider?: AuthProviderChoice | null;
  onOpenMind?: () => void;
  onOpenMenu?: () => void;
  onOpenHelp?: () => void;
  onOpenLoginView?: () => void;
  onReplayIntro?: () => void;
  command?: ChatCommand | null;
};

export default function SolaceoChat({
  mindPercent = null,
  authProvider = null,
  onOpenMind,
  onOpenMenu,
  onOpenHelp,
  onOpenLoginView,
  onReplayIntro,
  command,
}: ChatProps = {}) {
  const { t } = useTheme();
  const styles = useMemo(() => makeStyles(t), [t]);
  const { settings, updateSettings, markStep, addJournal } = useAppState();
  const initialConfig = getPreviewConfig();
  const [screen, setScreen] = useState<Screen>("home");
  const [activeOrbId, setActiveOrbId] = useState<OrbId>("empathetic-chat");
  const [selectedMood, setSelectedMood] = useState<string>("Reflective");
  const [peerPosts, setPeerPosts] = useState<PeerPost[]>(INITIAL_PEER_POSTS);
  const [activePeerTopic, setActivePeerTopic] = useState<string>("All");
  const [winddownItems, setWinddownItems] = useState<WindDownItem[]>(INITIAL_WINDDOWN);
  const [messages, setMessages] = useState<Message[]>([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [safetyLocked, setSafetyLocked] = useState(false);
  const [resetSignal, setResetSignal] = useState(0);
  const [error, setError] = useState("");
  const [showVoice, setShowVoice] = useState(false);
  const [adultChecked, setAdultChecked] = useState(false);
  const [showServerPanel, setShowServerPanel] = useState(false);
  const [connectionMode, setConnectionMode] = useState<"solaceo" | "local" | "cloud">(
    initialConfig.mode === "cloud" && !isLiveSolaceo(initialConfig.cloudApiUrl) ? "cloud" : "solaceo"
  );
  const [signedIn, setSignedIn] = useState(false);
  const [accountUser, setAccountUser] = useState("");
  const [accountPassword, setAccountPassword] = useState("");
  const [signingIn, setSigningIn] = useState(false);
  const [serverUrl, setServerUrl] = useState(initialConfig.apiBase);
  const [serverToken, setServerToken] = useState(initialConfig.previewToken);
  const [cloudApiUrl, setCloudApiUrl] = useState(initialConfig.cloudApiUrl);
  const [cloudAccessToken, setCloudAccessToken] = useState("");
  const [inputHeight, setInputHeight] = useState(44);
  const inputHeightRef = useRef(44);
  const inputRef = useRef<React.ComponentRef<typeof TextInput>>(null);
  const pulse = useRef(new Animated.Value(0)).current;

  useEffect(() => {
    if (!busy) {
      pulse.stopAnimation();
      pulse.setValue(0);
      return;
    }
    const animation = Animated.loop(
      Animated.sequence([
        Animated.timing(pulse, { toValue: 1, duration: 620, easing: Easing.inOut(Easing.ease), useNativeDriver: true }),
        Animated.timing(pulse, { toValue: 0, duration: 620, easing: Easing.inOut(Easing.ease), useNativeDriver: true })
      ])
    );
    animation.start();
    return () => animation.stop();
  }, [busy, pulse]);

  const [sessionId, setSessionId] = useState(() => newSessionId());

  useEffect(() => {
    void loadSavedCloudConfig().then((saved) => {
      const live = saved.mode === "cloud" && isLiveSolaceo(saved.apiUrl);
      if (saved.apiUrl && !live) setCloudApiUrl(saved.apiUrl);
      setConnectionMode(saved.mode === "cloud" && !live ? "cloud" : "solaceo");
      setSignedIn(live && saved.hasToken);
    }).catch(() => {
      setError("Could not read saved cloud connection settings from secure storage.");
    });
  }, []);

  // Requests from the menu.
  useEffect(() => {
    if (!command) return;
    if (command.kind === "new") void reset();
    if (command.kind === "chat") setScreen("home");
    if (command.kind === "privacy") setScreen("privacy");
    if (command.kind === "account") { setScreen("home"); setShowServerPanel(true); }
    if (command.kind === "draft") {
      setScreen("home");
      setDraft(command.text);
      setTimeout(() => inputRef.current?.focus(), 150);
    }
  }, [command?.n]); // eslint-disable-line react-hooks/exhaustive-deps

  const saveServerConfig = async () => {
    try {
      if (connectionMode === "solaceo") {
        setSigningIn(true);
        try {
          await signInToSolaceo(accountUser, accountPassword);
        } finally {
          setSigningIn(false);
        }
        setAccountPassword("");
        setSignedIn(true);
      } else if (connectionMode === "cloud") {
        await saveCloudConfig(cloudApiUrl, cloudAccessToken);
        setSignedIn(false);
        setCloudAccessToken("");
        setServerToken("");
      } else {
        await setPreviewConfig(serverUrl, serverToken);
        setSignedIn(false);
      }
      setSessionId(newSessionId());
      setMessages([]);
      setSafetyLocked(false);
      setResetSignal((n) => n + 1);
      setShowServerPanel(false);
      setError("");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not save connection settings.");
    }
  };

  const speak = (reply: string) => {
    if (settings.speakReplies && reply) Speech.speak(reply, { rate: 0.95 });
  };

  const sendMessage = async (rawText: string) => {
    const text = rawText.trim();
    if (!text || busy || safetyLocked || !settings.adultConfirmed) return;
    hapticLight();
    setError("");
    setDraft("");
    setMessages((old) => [...old, { role: "user", text }]);
    setBusy(true);
    markStep("chat");
    let streamedIndex = -1;
    try {
      if (getPreviewConfig().mode === "cloud") {
        const data = await postChatTurn(text, sessionId);
        const reply = data.reply || "I couldn't prepare a response.";
        setMessages((old) => [...old, { role: "assistant", text: reply }]);
        speak(data.reply);
        if (data.safety_state === "active") {
          setSafetyLocked(true);
          hapticMedium();
        }
        return;
      }
      let finalReply = "";
      const usedStream = await streamPreviewChat(
        { message: text, session_id: sessionId },
        (evt) => {
          if (evt.type === "delta" && evt.text) {
            setMessages((old) => {
              if (streamedIndex < 0) {
                streamedIndex = old.length;
                return [...old, { role: "assistant", text: evt.text || "" }];
              }
              return old.map((m, idx) =>
                idx === streamedIndex ? { ...m, text: m.text + (evt.text || "") } : m
              );
            });
          } else if (evt.type === "replace" || evt.type === "done") {
            const finalText = evt.text || "";
            finalReply = finalText;
            setMessages((old) => {
              if (streamedIndex < 0) {
                streamedIndex = old.length;
                return [...old, { role: "assistant", text: finalText }];
              }
              return old.map((m, idx) =>
                idx === streamedIndex ? { ...m, text: finalText } : m
              );
            });
            if (evt.safety_state === "active") {
              setSafetyLocked(true);
              hapticMedium();
            }
          }
        }
      );
      if (usedStream) speak(finalReply);
      if (!usedStream) {
        const data = await postChatTurn(text, sessionId);
        setMessages((old) => [...old, { role: "assistant", text: data.reply || "I couldn't prepare a response." }]);
        speak(data.reply);
        if (data.safety_state === "active") {
          setSafetyLocked(true);
          hapticMedium();
        }
      }
    } catch (e) {
      const message = e instanceof Error ? e.message : "Connection failed.";
      setError(message.includes("Network request failed")
        ? (getPreviewConfig().mode === "cloud"
          ? "Can't reach Solaceo right now. It may be waking up; try again in a minute."
          : "Can't reach your Mac. Keep it awake, on the same hotspot or Wi-Fi, and start the Solaceo local server.")
        : message);
    } finally {
      setBusy(false);
    }
  };

  const reset = async () => {
    if (busy) return;
    if (getPreviewConfig().mode === "local") {
      try {
        await postPreviewJson("/api/mobile-reset", { session_id: sessionId });
      } catch {}
    } else {
      clearCloudSession(sessionId);
    }
    Speech.stop();
    setSessionId(newSessionId());
    setMessages([]);
    setDraft("");
    setError("");
    setSafetyLocked(false);
    setResetSignal((n) => n + 1);
  };

  const gateOpen = !settings.adultConfirmed;
  const activeOrb = useMemo(
    () => COMPANION_ORBS.find((o) => o.id === activeOrbId) ?? COMPANION_ORBS[1],
    [activeOrbId]
  );

  const handleSanctuarySubmit = (rawText: string) => {
    const text = rawText.trim();
    if (!text) return;
    if (activeOrbId === "peer-circles") {
      hapticSuccess();
      setDraft("");
      setPeerPosts((prev) => [
        {
          id: Date.now(),
          topic: activePeerTopic === "All" ? "Quiet Wins This Week" : activePeerTopic,
          handle: "You (Anonymous) · Just now",
          text,
          hearts: 1,
          hearted: true,
        },
        ...prev,
      ]);
      return;
    }
    if (activeOrbId === "gratitude-vault") {
      hapticSuccess();
      setDraft("");
      addJournal(text);
      return;
    }
    if (activeOrbId !== "empathetic-chat" && activeOrbId !== "thought-reframe") {
      setActiveOrbId("empathetic-chat");
    }
    if (gateOpen) {
      hapticSelection();
      return;
    }
    void sendMessage(text);
  };

  const handleQuickPrompt = (action: "spiral" | "breath" | "peers" | "reframe") => {
    hapticSelection();
    if (action === "breath") {
      setActiveOrbId("grounding");
      return;
    }
    if (action === "peers") {
      setActiveOrbId("peer-circles");
      return;
    }
    const targetOrb: OrbId = action === "reframe" ? "thought-reframe" : "empathetic-chat";
    const prompt =
      action === "reframe"
        ? "Can you help me gently CBT-reframe a tough thought without judgment?"
        : "Help me untangle a spiral and find one steady next step.";
    setActiveOrbId(targetOrb);
    if (gateOpen) {
      setDraft(prompt);
    } else {
      void sendMessage(prompt);
    }
  };

  const composerDisabled =
    (activeOrbId === "empathetic-chat" || activeOrbId === "thought-reframe")
      ? (busy || safetyLocked || gateOpen)
      : false;

  const composerPlaceholder =
    activeOrbId === "peer-circles"
      ? "Share a reflection with Peer Circles..."
      : activeOrbId === "gratitude-vault"
        ? "Add a small win to your Gratitude Vault..."
        : gateOpen
          ? "Confirm 18+ inside chat to start..."
          : safetyLocked
            ? "Session paused. Tap New conversation."
            : "Share what's on your mind...";

  return (
    <SafeAreaView style={styles.safe}>
      <StatusBar barStyle={t.mode === "dark" ? "light-content" : "dark-content"} />
      <BlurView intensity={t.mode === "dark" ? 48 : 65} tint={t.mode === "dark" ? "dark" : "light"} style={styles.headerShell}>
        <View style={styles.topStrip}>
          <Pressable
            onPress={() => { hapticSelection(); onOpenMenu?.(); }}
            style={({ pressed }) => [styles.hudPillBtn, pressed && styles.pillPressed]}
            accessibilityRole="button"
            accessibilityLabel="Open menu"
          >
            <View style={styles.burger}><View style={styles.burgerLine} /><View style={styles.burgerLine} /><View style={styles.burgerLine} /></View>
          </Pressable>

          <View style={styles.glassSwitcher}>
            <Pressable
              onPress={() => { hapticSelection(); onOpenLoginView?.(); }}
              style={styles.switchBtn}
              accessibilityRole="button"
              accessibilityLabel="Switch to Liquid Glass Login View"
            >
              <Text style={styles.switchBtnText}>Login</Text>
            </Pressable>
            <Pressable
              onPress={() => { hapticSelection(); setScreen("home"); }}
              style={[styles.switchBtn, screen === "home" && styles.switchBtnActive]}
              accessibilityRole="button"
            >
              <Text style={[styles.switchBtnText, screen === "home" && styles.switchBtnTextActive]}>Companion</Text>
            </Pressable>
            <Pressable
              onPress={() => { hapticSelection(); onReplayIntro?.(); }}
              style={styles.switchBtn}
              accessibilityRole="button"
              accessibilityLabel="Replay Stage B Companion choreography"
            >
              <Text style={styles.switchBtnText}>Replay</Text>
            </Pressable>
          </View>

          <View style={styles.topRightRow}>
            {onOpenMind ? (
              <Pressable
                onPress={() => { hapticSelection(); onOpenMind(); }}
                style={({ pressed }) => [styles.hudPillBtn, pressed && styles.pillPressed]}
                accessibilityRole="button"
                accessibilityLabel="Open Solaceo's mind, live Solaceo Autonomous"
              >
                <View style={styles.mindDot} />
                <Text style={styles.mindText}>{typeof mindPercent === "number" ? `${Math.round(mindPercent)}%` : "Mind"}</Text>
              </Pressable>
            ) : null}
          </View>
        </View>
      </BlurView>

      {screen === "home" ? (
        <KeyboardAvoidingView style={styles.flex} behavior={Platform.OS === "ios" ? "padding" : undefined} keyboardVerticalOffset={6}>
          <OrbArcCarousel activeOrbId={activeOrbId} onFocusOrb={setActiveOrbId} />

          <View style={styles.workspaceOuter}>
            <View style={styles.companionCard}>
              <View style={styles.cardHeaderRow}>
                <View style={styles.cardHeaderCopy}>
                  <Text style={styles.orbBadgeTag}>{activeOrb.tag}</Text>
                  <Text accessibilityRole="header" style={styles.orbHeroTitle}>{activeOrb.title}</Text>
                  <Text style={styles.orbHeroSub}>{activeOrb.subtitle}</Text>
                </View>
                <View style={styles.cardHeaderRight}>
                  <Pressable
                    onPress={() => { hapticSelection(); setScreen("privacy"); }}
                    style={[styles.sanctuaryStatusPill, safetyLocked && styles.statusPillPaused]}
                    accessibilityRole="button"
                    accessibilityLabel="Safe space status and privacy boundaries"
                  >
                    <View style={[styles.sanctuaryDot, safetyLocked && styles.sanctuaryDotPaused]} />
                    <Text style={[styles.sanctuaryStatusText, safetyLocked && styles.statusPillTextPaused]}>
                      {safetyLocked ? "Paused" : "Safe Space"}
                    </Text>
                  </Pressable>
                  <View style={styles.miniLinksRow}>
                    <Pressable onPress={() => { hapticSelection(); setShowServerPanel((v) => !v); }} hitSlop={6}>
                      <Text style={[styles.miniLink, showServerPanel && styles.miniLinkActive]}>Account</Text>
                    </Pressable>
                    <Pressable onPress={() => { hapticSelection(); onOpenHelp?.(); }} hitSlop={6}>
                      <Text style={[styles.miniLink, { color: t.help }]}>Help</Text>
                    </Pressable>
                  </View>
                </View>
              </View>

              <ScrollView
                horizontal
                showsHorizontalScrollIndicator={false}
                contentContainerStyle={styles.moodStrip}
                style={styles.moodStripWrap}
              >
                {MOOD_CHIPS.map((mood) => {
                  const selected = selectedMood === mood;
                  return (
                    <Pressable
                      key={mood}
                      onPress={() => {
                        hapticSelection();
                        setSelectedMood(mood);
                      }}
                      style={[styles.moodPill, selected && styles.moodPillSelected]}
                    >
                      <Text style={[styles.moodPillText, selected && styles.moodPillTextSelected]}>{mood}</Text>
                    </Pressable>
                  );
                })}
              </ScrollView>

              <ScrollView
                style={styles.featureBody}
                contentContainerStyle={styles.featureBodyContent}
                keyboardShouldPersistTaps="handled"
                showsVerticalScrollIndicator={false}
              >
                {showServerPanel && (
                  <View style={styles.inlineCard}>
                    <View style={styles.cardTopRow}>
                      <Text style={styles.cardHeading}>Connect to Solaceo</Text>
                      <Pressable onPress={() => { hapticSelection(); setShowServerPanel(false); }} hitSlop={10} accessibilityRole="button" accessibilityLabel="Close account panel">
                        <Text style={styles.noticeClose}>✕</Text>
                      </Pressable>
                    </View>
                    <Text style={styles.cardBody}>Sign in to live Solaceo AI, or use the local research preview or your own cloud API.</Text>
                    {(authProvider === "google" || authProvider === "apple") && connectionMode === "solaceo" && !signedIn ? (
                      <Text style={styles.oauthNote}>
                        Selected {authProvider === "apple" ? "Continue with Apple" : "Continue with Google"} during intro. Native OAuth lands in production; sign in with your Solaceo account or Mac preview below.
                      </Text>
                    ) : null}
                    <View style={styles.connectionModes}>
                      <Pressable onPress={() => setConnectionMode("solaceo")} style={[styles.modeButton, connectionMode === "solaceo" && styles.modeButtonActive]}>
                        <Text style={[styles.modeButtonText, connectionMode === "solaceo" && styles.modeButtonTextActive]}>Solaceo AI</Text>
                      </Pressable>
                      <Pressable onPress={() => setConnectionMode("local")} style={[styles.modeButton, connectionMode === "local" && styles.modeButtonActive]}>
                        <Text style={[styles.modeButtonText, connectionMode === "local" && styles.modeButtonTextActive]}>Local preview</Text>
                      </Pressable>
                      <Pressable onPress={() => setConnectionMode("cloud")} style={[styles.modeButton, connectionMode === "cloud" && styles.modeButtonActive]}>
                        <Text style={[styles.modeButtonText, connectionMode === "cloud" && styles.modeButtonTextActive]}>Cloud API</Text>
                      </Pressable>
                    </View>
                    {connectionMode === "solaceo" ? (
                      <>
                        <Text style={styles.cardBody}>
                          {signedIn
                            ? "Signed in to live Solaceo AI (8-hour session stored in iOS Keychain)."
                            : "Sign in with your Solaceo owner account or switch to Local preview."}
                        </Text>
                        {!signedIn ? (
                          <>
                            <TextInput
                              value={accountUser}
                              onChangeText={setAccountUser}
                              placeholder="Username"
                              placeholderTextColor={t.muted}
                              autoCapitalize="none"
                              autoCorrect={false}
                              textContentType="username"
                              style={styles.serverInput}
                            />
                            <TextInput
                              value={accountPassword}
                              onChangeText={setAccountPassword}
                              placeholder="Password"
                              placeholderTextColor={t.muted}
                              secureTextEntry
                              autoCapitalize="none"
                              autoCorrect={false}
                              textContentType="password"
                              style={styles.serverInput}
                            />
                          </>
                        ) : (
                          <Pressable onPress={() => { void clearCloudConfig().then(() => {
                            setSignedIn(false);
                            setSessionId(newSessionId());
                            setMessages([]);
                            setSafetyLocked(false);
                            setResetSignal((n) => n + 1);
                          }); }} style={styles.modeButton}>
                            <Text style={styles.modeButtonText}>Sign out</Text>
                          </Pressable>
                        )}
                      </>
                    ) : connectionMode === "local" ? (
                      <>
                        <Text style={styles.cardBody}>Enter your Mac URL and local preview token (kept in memory only).</Text>
                        <TextInput
                          value={serverUrl}
                          onChangeText={setServerUrl}
                          placeholder="http://127.0.0.1:8765"
                          placeholderTextColor={t.muted}
                          autoCapitalize="none"
                          autoCorrect={false}
                          style={styles.serverInput}
                        />
                        <TextInput
                          value={serverToken}
                          onChangeText={setServerToken}
                          placeholder="Preview token"
                          placeholderTextColor={t.muted}
                          secureTextEntry
                          autoCapitalize="none"
                          autoCorrect={false}
                          style={styles.serverInput}
                        />
                      </>
                    ) : (
                      <>
                        <Text style={styles.cardBody}>Full HTTPS Chat API URL and access token (stored in iOS Keychain).</Text>
                        <TextInput
                          value={cloudApiUrl}
                          onChangeText={setCloudApiUrl}
                          placeholder="https://...execute-api.../Prod/chat"
                          placeholderTextColor={t.muted}
                          autoCapitalize="none"
                          autoCorrect={false}
                          keyboardType="url"
                          style={styles.serverInput}
                        />
                        <TextInput
                          value={cloudAccessToken}
                          onChangeText={setCloudAccessToken}
                          placeholder="Access token (leave blank to keep saved token)"
                          placeholderTextColor={t.muted}
                          secureTextEntry
                          autoCapitalize="none"
                          autoCorrect={false}
                          style={styles.serverInput}
                        />
                        <Pressable onPress={() => { void clearCloudConfig().then(() => {
                          setConnectionMode("solaceo");
                          setCloudAccessToken("");
                          setCloudApiUrl("");
                          setSessionId(newSessionId());
                          setMessages([]);
                          setSafetyLocked(false);
                          setResetSignal((n) => n + 1);
                        }); }} style={styles.modeButton}>
                          <Text style={styles.modeButtonText}>Remove saved cloud credentials</Text>
                        </Pressable>
                      </>
                    )}
                    {!(connectionMode === "solaceo" && signedIn) ? (
                      <Pressable onPress={() => { hapticSelection(); void saveServerConfig(); }} disabled={signingIn} style={[styles.primaryBtn, signingIn && styles.disabled]}>
                        <Text style={styles.primaryBtnText}>
                          {connectionMode === "solaceo" ? (signingIn ? "Signing in…" : "Sign in") : "Use connection"}
                        </Text>
                      </Pressable>
                    ) : null}
                  </View>
                )}

                {activeOrbId === "daily-checkin" ? (
                  <DailyCheckInModule t={t} selectedMood={selectedMood} />
                ) : activeOrbId === "grounding" ? (
                  <GroundingModule t={t} />
                ) : activeOrbId === "peer-circles" ? (
                  <PeerCirclesModule
                    t={t}
                    posts={peerPosts}
                    activeTopic={activePeerTopic}
                    onSelectTopic={setActivePeerTopic}
                    onToggleHeart={(id) =>
                      setPeerPosts((prev) =>
                        prev.map((p) => (p.id === id ? { ...p, hearted: !p.hearted, hearts: p.hearts + (p.hearted ? -1 : 1) } : p))
                      )
                    }
                  />
                ) : activeOrbId === "gratitude-vault" ? (
                  <GratitudeVaultModule t={t} />
                ) : activeOrbId === "sleep-winddown" ? (
                  <SleepWindDownModule
                    t={t}
                    items={winddownItems}
                    onToggle={(id) => setWinddownItems((prev) => prev.map((w) => (w.id === id ? { ...w, done: !w.done } : w)))}
                  />
                ) : activeOrbId === "crisis-care" ? (
                  <CrisisCareModule t={t} onFocusOrb={setActiveOrbId} onOpenHelp={onOpenHelp} />
                ) : (
                  <>
                    {activeOrbId === "thought-reframe" ? (
                      <View style={styles.assistantBubble}>
                        <Text style={styles.chatMeta}>GENTLE CBT REFRAMING · {selectedMood.toUpperCase()} MODE</Text>
                        <Text style={styles.aiText}>
                          Share a sticky or self-critical thought below, and we'll gently unpack the evidence together without judgment.
                        </Text>
                      </View>
                    ) : null}

                    {messages.length === 0 ? (
                      <View style={styles.assistantBubble}>
                        <View style={styles.welcomeHeader}>
                          <PastelOrb size={20} float={false} />
                          <Text style={styles.chatMeta}>SOLACEO AI · {selectedMood.toUpperCase()}</Text>
                        </View>
                        <Text style={styles.aiText}>
                          Welcome to your private Solaceo sanctuary. Whether you want to untangle a heavy thought, ground your breath, or read from a peer circle, we can move at whatever pace feels gentle right now.
                        </Text>
                      </View>
                    ) : (
                      messages.map((m, i) => (
                        <View key={i} style={[styles.bubble, m.role === "user" ? styles.userBubble : styles.assistantBubble]}>
                          {m.role === "assistant" ? (
                            <Text style={styles.chatMeta}>SOLACEO AI · {selectedMood.toUpperCase()}</Text>
                          ) : null}
                          <Text style={m.role === "user" ? styles.userText : styles.aiText}>{m.text}</Text>
                        </View>
                      ))
                    )}

                    {gateOpen ? (
                      <View style={styles.inlineCard}>
                        <Text style={styles.cardHeading}>Research preview · Adults 18+</Text>
                        <Text style={styles.cardBody}>
                          Experimental AI prototype — not therapy, not clinical care, and not monitored by a human. Use synthetic test content only.
                        </Text>
                        <Pressable
                          onPress={() => { hapticSelection(); setAdultChecked((v) => !v); }}
                          accessibilityRole="checkbox"
                          accessibilityState={{ checked: adultChecked }}
                          style={styles.checkRow}
                        >
                          <View style={[styles.checkBox, adultChecked && styles.checkBoxOn]}>
                            {adultChecked ? <Text style={styles.checkMark}>✓</Text> : null}
                          </View>
                          <Text style={[styles.cardBody, styles.flex]}>I confirm I am 18 or older and will use synthetic test content only.</Text>
                        </Pressable>
                        <Pressable
                          onPress={() => { hapticSuccess(); updateSettings({ adultConfirmed: true }); }}
                          disabled={!adultChecked}
                          style={[styles.primaryBtn, !adultChecked && styles.disabled]}
                          accessibilityRole="button"
                        >
                          <Text style={styles.primaryBtnText}>Enter research preview</Text>
                        </Pressable>
                      </View>
                    ) : null}

                    {busy && (
                      <View style={styles.loading}>
                        <Animated.View style={[styles.thinkingMark, {
                          transform: [{ scale: pulse.interpolate({ inputRange: [0, 1], outputRange: [0.82, 1.12] }) }],
                          opacity: pulse.interpolate({ inputRange: [0, 1], outputRange: [0.65, 1] })
                        }]} />
                        <Text style={styles.loadingText}>Solaceo is listening…</Text>
                      </View>
                    )}
                    {safetyLocked ? (
                      <View style={styles.crisisCard}>
                        <Text style={styles.crisisText}>{crisisText(settings.region)}</Text>
                        <Pressable onPress={onOpenHelp} style={styles.crisisBtn} accessibilityRole="button">
                          <Text style={styles.crisisBtnText}>Talk to a person now</Text>
                        </Pressable>
                      </View>
                    ) : null}
                    {error ? <Text accessibilityRole="alert" style={styles.error}>{error}</Text> : null}
                    {messages.length > 0 && (
                      <Pressable onPress={() => { hapticSelection(); void reset(); }} style={styles.reset}>
                        <Text style={styles.resetText}>New conversation</Text>
                      </Pressable>
                    )}
                  </>
                )}
              </ScrollView>

              {showVoice && (
                <VoicePanel
                  sessionId={sessionId}
                  safetyLocked={safetyLocked}
                  resetSignal={resetSignal}
                  onMessage={(role, text) => setMessages((old) => [...old, { role, text }])}
                  onSafetyLock={() => setSafetyLocked(true)}
                  onClose={() => setShowVoice(false)}
                />
              )}

              <ScrollView
                horizontal
                showsHorizontalScrollIndicator={false}
                contentContainerStyle={styles.promptChipRow}
                style={styles.promptChipWrap}
              >
                {PROMPT_CHIPS.map((chip) => (
                  <Pressable
                    key={chip.action}
                    onPress={() => handleQuickPrompt(chip.action)}
                    style={({ pressed }) => [styles.promptChip, pressed && styles.chipPressed]}
                  >
                    <Text style={styles.promptChipText}>{chip.label}</Text>
                  </Pressable>
                ))}
              </ScrollView>

              <View style={styles.sanctuaryInputBar}>
                <TextInput
                  ref={inputRef}
                  value={draft}
                  onChangeText={(value) => {
                    setDraft(value);
                    if (!value.trim()) {
                      inputHeightRef.current = 38;
                      setInputHeight(38);
                    }
                  }}
                  placeholder={composerPlaceholder}
                  placeholderTextColor={t.muted}
                  multiline
                  scrollEnabled={inputHeight >= 96}
                  maxLength={4000}
                  editable={!composerDisabled}
                  onContentSizeChange={(event) => {
                    if (!draft.trim()) {
                      inputHeightRef.current = 38;
                      if (inputHeight !== 38) setInputHeight(38);
                      return;
                    }
                    const measured = Math.ceil(event.nativeEvent.contentSize.height + 14);
                    const nextHeight = Math.max(38, Math.min(96, measured));
                    if (Math.abs(nextHeight - inputHeightRef.current) > 1) {
                      inputHeightRef.current = nextHeight;
                      setInputHeight(nextHeight);
                    }
                  }}
                  style={[styles.input, { height: draft.trim() ? inputHeight : 38 }]}
                  accessibilityLabel="Share what's on your mind"
                  returnKeyType="default"
                />
                <Pressable
                  onPress={() => { hapticSelection(); setShowVoice((v) => !v); markStep("voice"); }}
                  disabled={gateOpen}
                  accessibilityRole="button"
                  accessibilityLabel="Toggle voice conversation"
                  style={[styles.micPill, showVoice && styles.micPillActive]}
                >
                  <View style={styles.micIcon}>
                    <View style={[styles.micCapsule, showVoice && styles.micActiveInk]} />
                    <View style={[styles.micStem, showVoice && styles.micActiveBg]} />
                    <View style={[styles.micBase, showVoice && styles.micActiveBg]} />
                  </View>
                </Pressable>
                <Pressable
                  onPress={() => handleSanctuarySubmit(draft)}
                  disabled={!draft.trim() || composerDisabled}
                  accessibilityRole="button"
                  accessibilityLabel="Send to Solaceo AI"
                  style={[styles.sendButton, (!draft.trim() || composerDisabled) && styles.sendDisabled]}
                >
                  <Text style={styles.sendArrow}>↑</Text>
                </Pressable>
              </View>
            </View>
          </View>
        </KeyboardAvoidingView>
      ) : (
        <ScrollView contentContainerStyle={styles.container}>
          <Text style={styles.eyebrow}>BOUNDARIES & ARCHITECTURE</Text>
          <Text accessibilityRole="header" style={styles.privacyHeading}>Privacy & safety commitments</Text>
          <Text style={styles.body}>Private research test, using local or optional cloud processing. Not a clinical service or security certification.</Text>
          {[
            ["Connection mode", "Solaceo AI mode sends confirmed text to the Solaceo website, which relays it to the Solaceo chat service. Local preview connects over private Wi-Fi to your Mac. Signed conversation history stays in device memory and is never saved."],
            ["Credentials", "Your Solaceo password is never stored. The app keeps only the 8-hour session (or a cloud access token) in the platform secure store."],
            ["Your space", "Mood check-ins, journal entries, worries and memory notes are saved only on this phone. Memory notes are sent with messages only if you switch memory on."],
            ["Voice processing", "Speech recognition must be available on-device. Review and correct the transcript before sending. Solaceo receives confirmed text only, and device speech reads the checked reply."],
            ["Unified safety gates", "Text and voice share one session and deterministic pre/post safety checks."],
            ["Solaceo's mind", "The live brain shows aggregate scores from Solaceo Autonomous. The app only reads it and sends nothing to it."],
            ["Safety limitations", "English-only experimental checks; not clinically validated or monitored."]
          ].map(([title, description]) => (
            <View key={title} style={styles.card}>
              <Text style={styles.cardHeading}>{title}</Text>
              <Text style={styles.cardBody}>{description}</Text>
            </View>
          ))}
          <View style={styles.card}>
            <Text style={styles.cardHeading}>Crisis resources</Text>
            <View style={styles.connectionModes}>
              {REGIONS.map((r) => (
                <Pressable key={r.code} onPress={() => updateSettings({ region: r.code })} style={[styles.modeButton, settings.region === r.code && styles.modeButtonActive]}>
                  <Text style={[styles.modeButtonText, settings.region === r.code && styles.modeButtonTextActive]}>{r.name}</Text>
                </Pressable>
              ))}
            </View>
            <Text style={styles.cardBody}>{crisisText(settings.region)}</Text>
          </View>
        </ScrollView>
      )}
    </SafeAreaView>
  );
}

function makeStyles(t: Palette) {
  const onGlass = t.mode === "dark" ? t.bg : t.ink;
  return StyleSheet.create({
    safe: { flex: 1, backgroundColor: t.bg },
    flex: { flex: 1 },
    headerShell: {
      backgroundColor: t.mode === "dark" ? "rgba(11, 12, 16, 0.72)" : "rgba(247, 243, 238, 0.82)",
      borderBottomWidth: StyleSheet.hairlineWidth,
      borderBottomColor: t.border,
      paddingHorizontal: 14,
      paddingTop: 8,
      paddingBottom: 8,
    },
    topStrip: {
      flexDirection: "row",
      alignItems: "center",
      justifyContent: "space-between",
      gap: 6,
    },
    hudPillBtn: {
      height: 32,
      minWidth: 34,
      paddingHorizontal: 10,
      borderRadius: 999,
      backgroundColor: t.surface,
      borderWidth: 1,
      borderColor: t.border,
      flexDirection: "row",
      alignItems: "center",
      justifyContent: "center",
      gap: 5,
    },
    pillPressed: { opacity: 0.78, transform: [{ scale: 0.96 }] },
    burger: { width: 15, gap: 3.5 },
    burgerLine: { height: 1.6, borderRadius: 2, backgroundColor: t.ink },
    glassSwitcher: {
      flexDirection: "row",
      alignItems: "center",
      padding: 3,
      borderRadius: 999,
      backgroundColor: t.surface,
      borderWidth: 1,
      borderColor: t.border,
    },
    switchBtn: {
      height: 26,
      paddingHorizontal: 10,
      borderRadius: 999,
      alignItems: "center",
      justifyContent: "center",
    },
    switchBtnActive: {
      backgroundColor: t.user,
    },
    switchBtnText: {
      fontFamily: FONTS.textMedium,
      fontSize: 11.5,
      color: t.muted,
    },
    switchBtnTextActive: {
      color: t.userInk,
    },
    topRightRow: { flexDirection: "row", alignItems: "center", gap: 6 },
    mindDot: { width: 6.5, height: 6.5, borderRadius: 4, backgroundColor: t.accent },
    mindText: { color: t.ink, fontSize: 11.5, fontFamily: FONTS.textSemi },
    workspaceOuter: {
      flex: 1,
      paddingHorizontal: 12,
      paddingBottom: 10,
      marginTop: -4,
    },
    companionCard: {
      flex: 1,
      borderRadius: 28,
      backgroundColor: t.surface,
      borderWidth: 1,
      borderColor: t.border,
      paddingHorizontal: 15,
      paddingTop: 14,
      paddingBottom: 10,
      gap: 9,
      shadowColor: "#252320",
      shadowOpacity: t.mode === "light" ? 0.065 : 0,
      shadowRadius: 24,
      shadowOffset: { width: 0, height: 10 },
    },
    cardHeaderRow: {
      flexDirection: "row",
      alignItems: "flex-start",
      justifyContent: "space-between",
      gap: 8,
    },
    cardHeaderCopy: { flex: 1 },
    orbBadgeTag: {
      fontFamily: FONTS.textSemi,
      fontSize: 10,
      letterSpacing: 0.9,
      color: t.muted,
    },
    orbHeroTitle: {
      fontFamily: FONTS.display,
      fontSize: 25,
      lineHeight: 28,
      color: t.ink,
      marginTop: 2,
    },
    orbHeroSub: {
      fontFamily: FONTS.text,
      fontSize: 12,
      color: t.muted,
      marginTop: 1,
    },
    cardHeaderRight: { alignItems: "flex-end", gap: 5 },
    sanctuaryStatusPill: {
      flexDirection: "row",
      alignItems: "center",
      gap: 5,
      paddingHorizontal: 9,
      paddingVertical: 5,
      borderRadius: 999,
      backgroundColor: t.accentGlow,
    },
    statusPillPaused: { backgroundColor: t.dangerBg },
    sanctuaryDot: { width: 6, height: 6, borderRadius: 3, backgroundColor: "#34C759" },
    sanctuaryDotPaused: { backgroundColor: t.danger },
    sanctuaryStatusText: { fontFamily: FONTS.textMedium, fontSize: 10.5, color: t.accent },
    statusPillTextPaused: { color: t.danger },
    miniLinksRow: { flexDirection: "row", gap: 10, paddingRight: 4 },
    miniLink: { fontFamily: FONTS.textMedium, fontSize: 11, color: t.muted },
    miniLinkActive: { color: t.ink },
    moodStripWrap: { flexGrow: 0 },
    moodStrip: { flexDirection: "row", gap: 6, paddingBottom: 1 },
    moodPill: {
      paddingHorizontal: 11,
      paddingVertical: 5,
      borderRadius: 999,
      backgroundColor: t.bg,
      borderWidth: 1,
      borderColor: t.border,
    },
    moodPillSelected: { backgroundColor: t.user, borderColor: t.user },
    moodPillText: { fontFamily: FONTS.textMedium, fontSize: 11, color: t.inkSoft },
    moodPillTextSelected: { color: t.userInk },
    featureBody: { flex: 1 },
    featureBodyContent: { gap: 9, paddingBottom: 6 },
    container: { padding: 18, paddingBottom: 32 },
    card: {
      backgroundColor: t.surface, borderColor: t.border, borderWidth: 1, borderRadius: 20, padding: 16, marginBottom: 12,
    },
    inlineCard: {
      backgroundColor: t.surfaceHover, borderColor: t.border, borderWidth: 1, borderRadius: 18, padding: 14, marginBottom: 4,
    },
    cardTopRow: { flexDirection: "row", alignItems: "center", justifyContent: "space-between" },
    cardHeading: { color: t.ink, fontSize: 19, lineHeight: 23, fontFamily: FONTS.display, marginBottom: 4 },
    cardBody: { color: t.inkSoft, fontSize: 13.5, lineHeight: 19.5, fontFamily: FONTS.text, marginTop: 4 },
    noticeClose: { color: t.muted, fontSize: 14, padding: 2 },
    oauthNote: {
      color: t.inkSoft, fontSize: 12.5, lineHeight: 18, fontFamily: FONTS.textMedium,
      backgroundColor: t.surfaceSolid, padding: 10, borderRadius: 12, marginTop: 8,
    },
    checkRow: { flexDirection: "row", gap: 10, alignItems: "flex-start", marginTop: 10 },
    checkBox: { width: 20, height: 20, borderRadius: 6, borderWidth: 1.5, borderColor: t.borderStrong, marginTop: 3, alignItems: "center", justifyContent: "center" },
    checkBoxOn: { backgroundColor: t.user, borderColor: t.user },
    checkMark: { color: t.userInk, fontSize: 12, fontFamily: FONTS.textSemi },
    primaryBtn: { backgroundColor: t.user, borderRadius: 999, paddingVertical: 10, paddingHorizontal: 18, alignItems: "center", marginTop: 12, alignSelf: "flex-start" },
    primaryBtnText: { color: t.userInk, fontSize: 13.5, fontFamily: FONTS.textMedium },
    disabled: { opacity: 0.35 },
    connectionModes: { flexDirection: "row", flexWrap: "wrap", gap: 7, marginTop: 8 },
    modeButton: { borderWidth: 1, borderColor: t.border, backgroundColor: t.surfaceSolid, borderRadius: 999, paddingHorizontal: 12, paddingVertical: 7, marginTop: 6, alignSelf: "flex-start" },
    modeButtonActive: { borderColor: t.user, backgroundColor: t.user },
    modeButtonText: { color: t.inkSoft, fontSize: 12.5, fontFamily: FONTS.textMedium },
    modeButtonTextActive: { color: t.userInk },
    serverInput: {
      backgroundColor: t.surfaceSolid, borderColor: t.borderStrong, borderWidth: 1, borderRadius: 12,
      color: t.ink, paddingHorizontal: 12, paddingVertical: 9, fontSize: 14, fontFamily: FONTS.text, marginTop: 8,
    },
    bubble: { maxWidth: "92%" },
    welcomeHeader: { flexDirection: "row", alignItems: "center", gap: 6, marginBottom: 4 },
    chatMeta: {
      fontFamily: FONTS.textSemi,
      fontSize: 10,
      letterSpacing: 0.4,
      color: t.muted,
      marginBottom: 3,
    },
    userBubble: {
      alignSelf: "flex-end", backgroundColor: t.user, borderRadius: 18, borderBottomRightRadius: 6,
      paddingHorizontal: 13, paddingVertical: 10,
    },
    assistantBubble: {
      alignSelf: "flex-start", backgroundColor: t.surfaceHover, borderColor: t.border, borderWidth: 1,
      borderRadius: 18, borderBottomLeftRadius: 6, paddingHorizontal: 13, paddingVertical: 10, maxWidth: "94%",
    },
    userText: { color: t.userInk, fontSize: 13.5, lineHeight: 19.5, fontFamily: FONTS.text },
    aiText: { color: t.ink, fontSize: 13.5, lineHeight: 20, fontFamily: FONTS.text },
    loading: { flexDirection: "row", alignItems: "center", gap: 10, paddingVertical: 6 },
    thinkingMark: { width: 12, height: 12, borderRadius: 6, backgroundColor: t.glass },
    loadingText: { color: t.muted, fontSize: 12.5, fontFamily: FONTS.textMedium },
    crisisCard: { backgroundColor: t.dangerBg, borderRadius: 16, padding: 12, gap: 8 },
    crisisText: { color: t.danger, fontSize: 13.5, lineHeight: 19.5, fontFamily: FONTS.textMedium },
    crisisBtn: { backgroundColor: t.help, borderRadius: 999, paddingVertical: 8, paddingHorizontal: 14, alignSelf: "flex-start" },
    crisisBtnText: { color: "#ffffff", fontSize: 12.5, fontFamily: FONTS.textSemi },
    error: { color: t.danger, fontSize: 13, lineHeight: 18, fontFamily: FONTS.text },
    reset: { alignSelf: "center", marginTop: 4, paddingVertical: 6, paddingHorizontal: 14, borderRadius: 999, borderWidth: 1, borderColor: t.border, backgroundColor: t.surfaceSolid },
    resetText: { color: t.inkSoft, fontSize: 12, fontFamily: FONTS.textSemi },
    promptChipWrap: { flexGrow: 0 },
    promptChipRow: { flexDirection: "row", gap: 6 },
    promptChip: {
      paddingHorizontal: 11,
      paddingVertical: 5.5,
      borderRadius: 999,
      backgroundColor: t.surfaceSolid,
      borderWidth: 1,
      borderColor: t.borderStrong,
    },
    chipPressed: { opacity: 0.75, transform: [{ scale: 0.97 }] },
    promptChipText: { fontFamily: FONTS.textMedium, fontSize: 11, color: t.inkSoft },
    sanctuaryInputBar: {
      flexDirection: "row",
      alignItems: "flex-end",
      gap: 7,
      backgroundColor: t.surfaceSolid,
      borderRadius: 24,
      borderWidth: 1,
      borderColor: t.borderStrong,
      paddingVertical: 4,
      paddingLeft: 13,
      paddingRight: 5,
    },
    input: { flex: 1, color: t.ink, fontSize: 13.5, fontFamily: FONTS.text, paddingTop: 8, paddingBottom: 8 },
    micPill: {
      width: 32, height: 32, borderRadius: 16, alignItems: "center", justifyContent: "center",
      backgroundColor: t.bg, borderWidth: 1, borderColor: t.border,
    },
    micPillActive: { backgroundColor: t.glass, borderColor: t.accent },
    micIcon: { width: 12, height: 18, alignItems: "center" },
    micCapsule: { width: 8, height: 10, borderRadius: 4, borderWidth: 1.6, borderColor: t.ink },
    micStem: { width: 1.6, height: 3.5, backgroundColor: t.ink },
    micBase: { width: 8, height: 1.6, borderRadius: 1, backgroundColor: t.ink },
    micActiveInk: { borderColor: onGlass },
    micActiveBg: { backgroundColor: onGlass },
    sendButton: { width: 32, height: 32, borderRadius: 16, backgroundColor: t.user, alignItems: "center", justifyContent: "center" },
    sendDisabled: { opacity: 0.25 },
    sendArrow: { color: t.userInk, fontSize: 16, fontFamily: FONTS.textSemi, marginTop: -2 },
    eyebrow: { color: t.accent, fontSize: 11, fontFamily: FONTS.textSemi, letterSpacing: 1.2 },
    privacyHeading: { color: t.ink, fontSize: 30, lineHeight: 34, fontFamily: FONTS.display, marginTop: 8, marginBottom: 8 },
    body: { color: t.inkSoft, fontSize: 15, lineHeight: 22, marginBottom: 18, fontFamily: FONTS.text },
  });
}
