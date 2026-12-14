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
import { useAppState } from "./ui/appState";
import { crisisText, REGIONS } from "./ui/crisis";
import { hapticLight, hapticMedium, hapticSelection, hapticSuccess } from "./ui/haptics";
import type { AuthProviderChoice } from "./ui/LiquidGlassOnboarding";
import PastelOrb from "./ui/PastelOrb";
import { FONTS, Palette, useTheme } from "./ui/theme";

type Screen = "home" | "privacy";
type Message = { role: "user" | "assistant"; text: string };

// Things the menu asks the chat to do. `n` changes on every request.
export type ChatCommand =
  | { n: number; kind: "new" | "chat" | "privacy" | "account" }
  | { n: number; kind: "draft"; text: string };

const STARTER_CHIPS = [
  {
    title: "Summarize my day",
    prompt: "Help me summarize my day and find what mattered most.",
  },
  {
    title: "Draft a calm note",
    prompt: "Help me draft a calm, thoughtful message without overthinking it.",
  },
  {
    title: "Spark a new idea",
    prompt: "Help me think through a fresh idea calmly and clearly.",
  },
  {
    title: "Plan my week",
    prompt: "Help me organize my week into calm, realistic priorities.",
  },
  {
    title: "Just listen",
    prompt: "I don't want solutions right now. I just need a calm space to put something into words.",
  },
];

function getTimeGreeting(): string {
  const hour = new Date().getHours();
  if (hour < 12) return "Good morning.";
  if (hour < 18) return "Good afternoon.";
  return "Good evening.";
}

type ChatProps = {
  // Solaceo Autonomous's overall score, shown on the Mind button in the header.
  mindPercent?: number | null;
  authProvider?: AuthProviderChoice | null;
  onOpenMind?: () => void;
  onOpenMenu?: () => void;
  onOpenHelp?: () => void;
  onReplayIntro?: () => void;
  command?: ChatCommand | null;
};

export default function SolaceoChat({
  mindPercent = null,
  authProvider = null,
  onOpenMind,
  onOpenMenu,
  onOpenHelp,
  onReplayIntro,
  command,
}: ChatProps = {}) {
  const { t } = useTheme();
  const styles = useMemo(() => makeStyles(t), [t]);
  const { settings, updateSettings, markStep } = useAppState();
  const initialConfig = getPreviewConfig();
  const [screen, setScreen] = useState<Screen>("home");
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
  const heroGreeting = getTimeGreeting();

  return (
    <SafeAreaView style={styles.safe}>
      <StatusBar barStyle={t.mode === "dark" ? "light-content" : "dark-content"} />
      <BlurView intensity={t.mode === "dark" ? 48 : 65} tint={t.mode === "dark" ? "dark" : "light"} style={styles.headerShell}>
        <View style={styles.header}>
          <Pressable
            onPress={() => { hapticSelection(); onOpenMenu?.(); }}
            style={styles.iconBtn}
            accessibilityRole="button"
            accessibilityLabel="Open menu"
          >
            <View style={styles.burger}><View style={styles.burgerLine} /><View style={styles.burgerLine} /><View style={styles.burgerLine} /></View>
          </Pressable>
          <View style={styles.brandRow}>
            <PastelOrb size={24} float={false} />
            <Text style={styles.brand}>Solaceo</Text>
          </View>
          <View style={styles.headerRight}>
            {onOpenMind ? (
              <Pressable
                onPress={() => { hapticSelection(); onOpenMind(); }}
                style={({ pressed }) => [styles.mindPill, pressed && styles.pillPressed]}
                accessibilityRole="button"
                accessibilityLabel="Open Solaceo's mind, the live Solaceo Autonomous brain"
              >
                <View style={styles.mindDot} />
                <Text style={styles.mindText}>
                  Mind{typeof mindPercent === "number" ? ` ${Math.round(mindPercent)}%` : ""}
                </Text>
              </Pressable>
            ) : null}
            <Pressable
              onPress={() => { hapticSelection(); onOpenHelp?.(); }}
              style={({ pressed }) => [styles.helpBtn, pressed && styles.pillPressed]}
              accessibilityRole="button"
              accessibilityLabel="Help now: talk to a person"
            >
              <Text style={styles.helpText}>Help</Text>
            </Pressable>
            {onReplayIntro ? (
              <Pressable
                onPress={() => { hapticSelection(); onReplayIntro(); }}
                style={({ pressed }) => [styles.replayPill, pressed && styles.pillPressed]}
                accessibilityRole="button"
                accessibilityLabel="Replay Liquid Glass intro"
              >
                <Text style={styles.replayText}>↺</Text>
              </Pressable>
            ) : null}
          </View>
        </View>
        <View style={styles.subbar}>
          <View style={[styles.statusPill, safetyLocked && styles.statusPillPaused]}>
            <Text style={[styles.statusPillText, safetyLocked && styles.statusPillTextPaused]}>
              {safetyLocked ? "Session: Paused" : "Session: Clear"}
            </Text>
          </View>
          <View style={styles.subbarActions}>
            <Pressable onPress={() => { hapticSelection(); setScreen(screen === "privacy" ? "home" : "privacy"); }} accessibilityRole="button">
              <Text style={[styles.subLink, screen === "privacy" && styles.subLinkActive]}>Privacy</Text>
            </Pressable>
            <Pressable onPress={() => { hapticSelection(); setScreen("home"); setShowServerPanel((v) => !v); }} accessibilityRole="button">
              <Text style={[styles.subLink, showServerPanel && styles.subLinkActive]}>Account</Text>
            </Pressable>
            <Pressable onPress={() => { hapticSelection(); void reset(); }} accessibilityRole="button">
              <Text style={styles.subLink}>Reset session</Text>
            </Pressable>
          </View>
        </View>
      </BlurView>

      {screen === "home" ? (
        <KeyboardAvoidingView style={styles.flex} behavior={Platform.OS === "ios" ? "padding" : undefined} keyboardVerticalOffset={8}>
          <ScrollView style={styles.flex} contentContainerStyle={styles.container} keyboardShouldPersistTaps="handled">
            {showServerPanel && (
              <View style={styles.card}>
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
                        ? "You are signed in to live Solaceo AI. Sign-in lasts 8 hours and is kept in the iOS Keychain."
                        : "Sign in with your Solaceo owner account. Your password is sent once over HTTPS and is never stored; the app keeps only an 8-hour session in the iOS Keychain."}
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
                    <Text style={styles.cardBody}>Enter your Mac URL and local preview token. The token stays in memory only.</Text>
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
                    <Text style={styles.cardBody}>Use the full HTTPS Chat API URL. Paste a current access token. It is stored in iOS Keychain / Android Keystore and is never written to app storage or logs.</Text>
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
                      {connectionMode === "solaceo" ? (signingIn ? "Signing in… (Solaceo may take a minute to wake)" : "Sign in") : "Use connection"}
                    </Text>
                  </Pressable>
                ) : null}
              </View>
            )}

            {messages.length === 0 ? (
              <View style={styles.emptyHero}>
                {!settings.noticeClosed ? (
                  <View style={styles.notice}>
                    <Text style={styles.noticeIcon}>ⓘ</Text>
                    <Text style={styles.noticeText}>
                      <Text style={styles.noticeStrong}>Solaceo research preview · </Text>
                      Safety-checked AI, not therapy or emergency care. Use test content only.
                    </Text>
                    <Pressable onPress={() => { hapticSelection(); updateSettings({ noticeClosed: true }); }} accessibilityRole="button" accessibilityLabel="Dismiss notice" hitSlop={10}>
                      <Text style={styles.noticeClose}>✕</Text>
                    </Pressable>
                  </View>
                ) : null}
                <View style={styles.heroOrbWrap}>
                  <PastelOrb size={56} float />
                </View>
                <Text accessibilityRole="header" style={styles.heading}>{heroGreeting}</Text>
                <Text style={styles.headingItalic}>How can Solaceo help?</Text>
                <Text style={styles.heroSub}>Quiet, thoughtful support calibrated around how you feel right now.</Text>
                <View style={styles.chipsWrap}>
                  {STARTER_CHIPS.map((chip) => (
                    <Pressable
                      key={chip.title}
                      onPress={() => {
                        hapticSelection();
                        if (gateOpen) {
                          setDraft(chip.prompt);
                        } else {
                          void sendMessage(chip.prompt);
                        }
                      }}
                      disabled={busy || safetyLocked}
                      style={({ pressed }) => [styles.chip, pressed && styles.chipPressed]}
                    >
                      <Text style={styles.chipTitle}>{chip.title}</Text>
                    </Pressable>
                  ))}
                </View>
                {!signedIn && !getPreviewConfig().previewToken && !showServerPanel ? (
                  <Pressable
                    onPress={() => { hapticSelection(); setShowServerPanel(true); }}
                    style={({ pressed }) => [styles.connectHint, pressed && styles.pillPressed]}
                    accessibilityRole="button"
                  >
                    <Text style={styles.connectHintText}>Connect Solaceo AI or Mac preview →</Text>
                  </Pressable>
                ) : null}
              </View>
            ) : (
              messages.map((m, i) => (
                <View key={i} style={[styles.bubble, m.role === "user" ? styles.userBubble : styles.assistantBubble]}>
                  <Text style={m.role === "user" ? styles.userText : styles.aiText}>{m.text}</Text>
                </View>
              ))
            )}

            {gateOpen ? (
              <View style={[styles.card, styles.gateCard]}>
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
                <Text style={styles.loadingText}>Solaceo is thinking…</Text>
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
              <Pressable onPress={reset} style={styles.reset}>
                <Text style={styles.resetText}>New conversation</Text>
              </Pressable>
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

          <View style={styles.composerDock}>
            <View style={styles.composerShadow}>
              <BlurView intensity={t.mode === "dark" ? 48 : 72} tint={t.mode === "dark" ? "dark" : "light"} style={styles.composer}>
                <TextInput
                  ref={inputRef}
                  value={draft}
                  onChangeText={(value) => {
                    setDraft(value);
                    if (!value.trim()) {
                      inputHeightRef.current = 44;
                      setInputHeight(44);
                    }
                  }}
                  placeholder={gateOpen ? "Confirm 18+ above to start" : safetyLocked ? "Session paused. Tap New conversation." : "Ask Solaceo anything..."}
                  placeholderTextColor={t.muted}
                  multiline
                  scrollEnabled={inputHeight >= 112}
                  maxLength={4000}
                  editable={!busy && !safetyLocked && !gateOpen}
                  onContentSizeChange={(event) => {
                    if (!draft.trim()) {
                      inputHeightRef.current = 44;
                      if (inputHeight !== 44) setInputHeight(44);
                      return;
                    }
                    const measured = Math.ceil(event.nativeEvent.contentSize.height + 18);
                    const nextHeight = Math.max(44, Math.min(112, measured));
                    if (Math.abs(nextHeight - inputHeightRef.current) > 1) {
                      inputHeightRef.current = nextHeight;
                      setInputHeight(nextHeight);
                    }
                  }}
                  style={[styles.input, { height: draft.trim() ? inputHeight : 44 }]}
                  accessibilityLabel="Message to Solaceo"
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
                  <Text style={[styles.micLabel, showVoice && styles.micLabelActive]}>Voice</Text>
                </Pressable>
                <Pressable
                  onPress={() => sendMessage(draft)}
                  disabled={!draft.trim() || busy || safetyLocked || gateOpen}
                  accessibilityRole="button"
                  accessibilityLabel="Send message"
                  style={[styles.sendButton, (!draft.trim() || busy || safetyLocked || gateOpen) && styles.sendDisabled]}
                >
                  <Text style={styles.sendArrow}>↑</Text>
                </Pressable>
              </BlurView>
            </View>
            <Text style={styles.footer}>Research preview · Not a therapist or emergency service</Text>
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
      backgroundColor: t.mode === "dark" ? "rgba(11, 12, 16, 0.72)" : "rgba(250, 247, 244, 0.80)",
      borderBottomWidth: StyleSheet.hairlineWidth,
      borderBottomColor: t.border,
    },
    header: {
      paddingHorizontal: 14,
      paddingTop: 8,
      paddingBottom: 6,
      flexDirection: "row",
      alignItems: "center",
      gap: 8,
    },
    iconBtn: { width: 40, height: 40, alignItems: "center", justifyContent: "center", borderRadius: 20 },
    burger: { width: 18, gap: 4 },
    burgerLine: { height: 1.8, borderRadius: 2, backgroundColor: t.ink },
    brandRow: { flexDirection: "row", alignItems: "center", gap: 9, flex: 1 },
    brand: { color: t.ink, fontSize: 25, fontFamily: FONTS.display, letterSpacing: -0.3 },
    headerRight: { flexDirection: "row", alignItems: "center", gap: 6 },
    pillPressed: { opacity: 0.78, transform: [{ scale: 0.96 }] },
    mindPill: {
      flexDirection: "row", alignItems: "center", gap: 6, paddingVertical: 6, paddingHorizontal: 10, borderRadius: 999,
      backgroundColor: t.surface, borderWidth: 1, borderColor: t.border,
    },
    mindDot: { width: 7, height: 7, borderRadius: 4, backgroundColor: t.accent },
    mindText: { color: t.ink, fontSize: 12.5, fontFamily: FONTS.textSemi },
    helpBtn: { paddingVertical: 6, paddingHorizontal: 11, borderRadius: 999, backgroundColor: t.dangerBg },
    helpText: { color: t.help, fontSize: 12.5, fontFamily: FONTS.textSemi },
    replayPill: {
      width: 32, height: 32, borderRadius: 16, alignItems: "center", justifyContent: "center",
      backgroundColor: t.surface, borderWidth: 1, borderColor: t.border,
    },
    replayText: { color: t.inkSoft, fontSize: 15, fontFamily: FONTS.textMedium, marginTop: -1 },
    subbar: {
      flexDirection: "row", alignItems: "center", justifyContent: "space-between",
      paddingHorizontal: 16, paddingBottom: 10, paddingTop: 2,
    },
    subbarActions: { flexDirection: "row", gap: 14 },
    subLink: { color: t.muted, fontSize: 12.5, fontFamily: FONTS.textMedium },
    subLinkActive: { color: t.ink },
    statusPill: { paddingHorizontal: 10, paddingVertical: 4, borderRadius: 999, backgroundColor: t.surface, borderWidth: 1, borderColor: t.border },
    statusPillPaused: { backgroundColor: t.dangerBg, borderColor: "transparent" },
    statusPillText: { color: t.accent, fontSize: 11.5, fontFamily: FONTS.textSemi },
    statusPillTextPaused: { color: t.danger },
    container: { padding: 18, paddingBottom: 32 },
    card: {
      backgroundColor: t.surface, borderColor: t.border, borderWidth: 1, borderRadius: 22, padding: 18, marginBottom: 14,
      shadowColor: "#171615", shadowOpacity: t.mode === "light" ? 0.05 : 0, shadowRadius: 18, shadowOffset: { width: 0, height: 6 },
    },
    cardTopRow: { flexDirection: "row", alignItems: "center", justifyContent: "space-between" },
    gateCard: { marginTop: 24 },
    cardHeading: { color: t.ink, fontSize: 20, lineHeight: 24, fontFamily: FONTS.display, marginBottom: 4 },
    cardBody: { color: t.inkSoft, fontSize: 14, lineHeight: 20, fontFamily: FONTS.text, marginTop: 4 },
    oauthNote: {
      color: t.inkSoft, fontSize: 13, lineHeight: 19, fontFamily: FONTS.textMedium,
      backgroundColor: t.surfaceHover, padding: 10, borderRadius: 12, marginTop: 8,
    },
    checkRow: { flexDirection: "row", gap: 10, alignItems: "flex-start", marginTop: 12 },
    checkBox: { width: 22, height: 22, borderRadius: 7, borderWidth: 1.5, borderColor: t.borderStrong, marginTop: 3, alignItems: "center", justifyContent: "center" },
    checkBoxOn: { backgroundColor: t.user, borderColor: t.user },
    checkMark: { color: t.userInk, fontSize: 13, fontFamily: FONTS.textSemi },
    primaryBtn: { backgroundColor: t.user, borderRadius: 999, paddingVertical: 11, paddingHorizontal: 20, alignItems: "center", marginTop: 14, alignSelf: "flex-start" },
    primaryBtnText: { color: t.userInk, fontSize: 14, fontFamily: FONTS.textMedium },
    disabled: { opacity: 0.35 },
    connectionModes: { flexDirection: "row", flexWrap: "wrap", gap: 8, marginTop: 10 },
    modeButton: { borderWidth: 1, borderColor: t.border, backgroundColor: t.surface, borderRadius: 999, paddingHorizontal: 14, paddingVertical: 8, marginTop: 8, alignSelf: "flex-start" },
    modeButtonActive: { borderColor: t.user, backgroundColor: t.user },
    modeButtonText: { color: t.inkSoft, fontSize: 13, fontFamily: FONTS.textMedium },
    modeButtonTextActive: { color: t.userInk },
    serverInput: {
      backgroundColor: t.surfaceSolid, borderColor: t.borderStrong, borderWidth: 1, borderRadius: 14,
      color: t.ink, paddingHorizontal: 14, paddingVertical: 11, fontSize: 15, fontFamily: FONTS.text, marginTop: 10,
    },
    emptyHero: { alignItems: "center", paddingTop: 16, paddingBottom: 8 },
    notice: {
      flexDirection: "row", alignItems: "flex-start", gap: 10, alignSelf: "stretch",
      backgroundColor: t.surface, borderWidth: 1, borderColor: t.border, borderRadius: 16, paddingHorizontal: 14, paddingVertical: 10, marginBottom: 24,
    },
    noticeIcon: { color: t.muted, fontSize: 14, marginTop: 2 },
    noticeText: { flex: 1, color: t.inkSoft, fontSize: 12.5, lineHeight: 18, fontFamily: FONTS.text },
    noticeStrong: { fontFamily: FONTS.textSemi, color: t.ink },
    noticeClose: { color: t.muted, fontSize: 14, padding: 2 },
    heroOrbWrap: { marginBottom: 18 },
    heading: { color: t.ink, fontSize: 38, lineHeight: 42, fontFamily: FONTS.display, letterSpacing: -0.6, textAlign: "center" },
    headingItalic: { color: t.inkSoft, fontSize: 36, lineHeight: 42, fontFamily: FONTS.displayItalic, letterSpacing: -0.4, textAlign: "center" },
    heroSub: { color: t.muted, fontSize: 14.5, lineHeight: 21, textAlign: "center", marginTop: 12, maxWidth: 295, fontFamily: FONTS.editorial },
    chipsWrap: { flexDirection: "row", flexWrap: "wrap", justifyContent: "center", gap: 9, marginTop: 26, maxWidth: 360 },
    chip: {
      backgroundColor: t.surface, borderColor: t.borderStrong, borderWidth: 1, borderRadius: 999,
      paddingHorizontal: 16, paddingVertical: 10,
      shadowColor: "#171615", shadowOpacity: t.mode === "light" ? 0.04 : 0, shadowRadius: 8, shadowOffset: { width: 0, height: 2 },
    },
    chipPressed: { backgroundColor: t.surfaceHover, transform: [{ scale: 0.97 }] },
    chipTitle: { color: t.inkSoft, fontSize: 13.5, fontFamily: FONTS.textMedium, letterSpacing: -0.1 },
    connectHint: { marginTop: 18, paddingVertical: 7, paddingHorizontal: 14, borderRadius: 999, borderWidth: 1, borderColor: t.border, backgroundColor: t.surface },
    connectHintText: { color: t.inkSoft, fontSize: 12.5, fontFamily: FONTS.textMedium },
    bubble: { marginBottom: 14, maxWidth: "88%" },
    userBubble: {
      alignSelf: "flex-end", backgroundColor: t.user, borderRadius: 20, borderBottomRightRadius: 6,
      paddingHorizontal: 16, paddingVertical: 11,
      shadowColor: "#171615", shadowOpacity: t.mode === "light" ? 0.08 : 0, shadowRadius: 12, shadowOffset: { width: 0, height: 4 },
    },
    assistantBubble: {
      alignSelf: "flex-start", backgroundColor: t.surface, borderColor: t.border, borderWidth: 1,
      borderRadius: 20, borderBottomLeftRadius: 6, paddingHorizontal: 16, paddingVertical: 12,
      shadowColor: "#171615", shadowOpacity: t.mode === "light" ? 0.04 : 0, shadowRadius: 10, shadowOffset: { width: 0, height: 2 },
    },
    userText: { color: t.userInk, fontSize: 15, lineHeight: 22, fontFamily: FONTS.text },
    aiText: { color: t.ink, fontSize: 17, lineHeight: 25, fontFamily: FONTS.editorialRegular },
    loading: { flexDirection: "row", alignItems: "center", gap: 10, paddingVertical: 8 },
    thinkingMark: { width: 14, height: 14, borderRadius: 7, backgroundColor: t.glass },
    loadingText: { color: t.muted, fontSize: 14, fontFamily: FONTS.textMedium },
    crisisCard: { backgroundColor: t.dangerBg, borderRadius: 18, padding: 14, marginTop: 6, gap: 10 },
    crisisText: { color: t.danger, fontSize: 14.5, lineHeight: 21, fontFamily: FONTS.textMedium },
    crisisBtn: { backgroundColor: t.help, borderRadius: 12, paddingVertical: 10, paddingHorizontal: 14, alignSelf: "flex-start" },
    crisisBtnText: { color: "#ffffff", fontSize: 14, fontFamily: FONTS.textSemi },
    error: { color: t.danger, fontSize: 14, lineHeight: 20, marginTop: 8, fontFamily: FONTS.text },
    reset: { alignSelf: "center", marginTop: 14, paddingVertical: 8, paddingHorizontal: 16, borderRadius: 999, borderWidth: 1, borderColor: t.border, backgroundColor: t.surface },
    resetText: { color: t.inkSoft, fontSize: 13, fontFamily: FONTS.textSemi },
    composerDock: { paddingHorizontal: 14, paddingBottom: 8, paddingTop: 6 },
    composerShadow: {
      borderRadius: 28,
      shadowColor: "#171615",
      shadowOpacity: t.mode === "light" ? 0.08 : 0,
      shadowRadius: 20,
      shadowOffset: { width: 0, height: 8 },
    },
    composer: {
      flexDirection: "row", alignItems: "flex-end", gap: 8,
      backgroundColor: t.surface, borderRadius: 28, borderWidth: 1, borderColor: t.borderStrong,
      padding: 7, paddingLeft: 14, overflow: "hidden",
    },
    input: { flex: 1, color: t.ink, fontSize: 15, fontFamily: FONTS.text, paddingHorizontal: 4, paddingTop: 10, paddingBottom: 10 },
    micPill: {
      height: 40, paddingHorizontal: 12, borderRadius: 20, flexDirection: "row", alignItems: "center", gap: 6,
      backgroundColor: t.bg, borderWidth: 1, borderColor: t.border,
    },
    micPillActive: { backgroundColor: t.glass, borderColor: t.glass },
    micIcon: { width: 14, height: 20, alignItems: "center" },
    micCapsule: { width: 9, height: 12, borderRadius: 5, borderWidth: 1.8, borderColor: t.ink },
    micStem: { width: 1.8, height: 4, backgroundColor: t.ink },
    micBase: { width: 9, height: 1.8, borderRadius: 1, backgroundColor: t.ink },
    micActiveInk: { borderColor: onGlass },
    micActiveBg: { backgroundColor: onGlass },
    micLabel: { color: t.ink, fontSize: 13, fontFamily: FONTS.textSemi },
    micLabelActive: { color: onGlass },
    sendButton: { width: 40, height: 40, borderRadius: 20, backgroundColor: t.user, alignItems: "center", justifyContent: "center" },
    sendDisabled: { opacity: 0.25 },
    sendArrow: { color: t.userInk, fontSize: 19, fontFamily: FONTS.textSemi, marginTop: -2 },
    footer: { color: t.muted, fontSize: 11, textAlign: "center", marginTop: 7, fontFamily: FONTS.text },
    eyebrow: { color: t.accent, fontSize: 11, fontFamily: FONTS.textSemi, letterSpacing: 1.2 },
    privacyHeading: { color: t.ink, fontSize: 32, lineHeight: 36, fontFamily: FONTS.display, marginTop: 8, marginBottom: 8 },
    body: { color: t.inkSoft, fontSize: 15, lineHeight: 22, marginBottom: 18, fontFamily: FONTS.text },
  });
}
