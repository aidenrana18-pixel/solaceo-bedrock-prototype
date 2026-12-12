import React, { useEffect, useRef, useState } from "react";
import {
  SafeAreaView, ScrollView, StatusBar, StyleSheet, Text, View,
  Pressable, TextInput, KeyboardAvoidingView, Platform, Animated, Easing
} from "react-native";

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

type Screen = "home" | "privacy";
type Message = { role: "user" | "assistant"; text: string };

const STARTER_CHIPS = [
  {
    title: "Prioritize tasks",
    prompt: "I have three overdue assignments. Help me decide what to work on first.",
  },
  {
    title: "Draft a message",
    prompt: "Can you help me write a polite email asking my lecturer for an extension?",
  },
  {
    title: "Just listen",
    prompt: "I don't want solutions right now. I just need a calm space to put something into words.",
  },
];

type ChatProps = {
  // Solaceo Autonomous's overall score, shown on the Mind button in the header.
  mindPercent?: number | null;
  onOpenMind?: () => void;
};

export default function SolaceoChat({ mindPercent = null, onOpenMind }: ChatProps = {}) {
  const initialConfig = getPreviewConfig();
  const [screen, setScreen] = useState<Screen>("home");
  const [messages, setMessages] = useState<Message[]>([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [safetyLocked, setSafetyLocked] = useState(false);
  const [resetSignal, setResetSignal] = useState(0);
  const [error, setError] = useState("");
  const [showVoice, setShowVoice] = useState(false);
  const [showServerPanel, setShowServerPanel] = useState(
    !initialConfig.previewToken && !(initialConfig.mode === "cloud" && initialConfig.cloudApiUrl)
  );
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
      if (saved.mode === "cloud" && saved.hasToken) setShowServerPanel(false);
      else setShowServerPanel(true);
    }).catch(() => {
      setError("Could not read saved cloud connection settings from secure storage.");
    });
  }, []);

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

  const sendMessage = async (rawText: string) => {
    const text = rawText.trim();
    if (!text || busy || safetyLocked) return;
    setError("");
    setDraft("");
    setMessages((old) => [...old, { role: "user", text }]);
    setBusy(true);
    let streamedIndex = -1;
    try {
      if (getPreviewConfig().mode === "cloud") {
        const data = await postChatTurn(text, sessionId);
        setMessages((old) => [...old, { role: "assistant", text: data.reply || "I couldn't prepare a response." }]);
        if (data.safety_state === "active") setSafetyLocked(true);
        return;
      }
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
            }
          }
        }
      );
      if (!usedStream) {
        const data = await postChatTurn(text, sessionId);
        setMessages((old) => [...old, { role: "assistant", text: data.reply || "I couldn't prepare a response." }]);
        if (data.safety_state === "active") {
          setSafetyLocked(true);
        }
      }
    } catch (e) {
      const message = e instanceof Error ? e.message : "Connection failed.";
      setError(message.includes("Network request failed")
        ? "Can't reach your Mac. Keep it awake, on the same hotspot or Wi-Fi, and start the Solaceo local server."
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
    setSessionId(newSessionId());
    setMessages([]);
    setDraft("");
    setError("");
    setSafetyLocked(false);
    setResetSignal((n) => n + 1);
  };

  return (
    <SafeAreaView style={styles.safe}>
      <StatusBar barStyle="light-content" />
      <View style={styles.header}>
        <View style={styles.brandRow}>
          <View style={styles.brandOrb} />
          <Text style={styles.brand}>solaceo</Text>
          <View style={[styles.statusPill, safetyLocked && styles.statusPillPaused]}>
            <Text style={[styles.statusPillText, safetyLocked && styles.statusPillTextPaused]}>
              {safetyLocked ? "Paused" : "Clear"}
            </Text>
          </View>
        </View>
        <View style={styles.nav}>
          <Pressable onPress={() => setScreen("home")} style={[styles.navItem, screen === "home" && styles.navActive]}>
            <Text style={[styles.navText, screen === "home" && styles.navTextActive]}>Chat</Text>
          </Pressable>
          {onOpenMind ? (
            <Pressable
              onPress={onOpenMind}
              style={[styles.navItem, styles.mindNav]}
              accessibilityRole="button"
              accessibilityLabel="Open Solaceo's mind, the live Solaceo Autonomous brain"
            >
              <View style={styles.mindDot} />
              <Text style={styles.mindText}>
                Mind{typeof mindPercent === "number" ? ` ${Math.round(mindPercent)}%` : ""}
              </Text>
            </Pressable>
          ) : null}
          <Pressable onPress={() => setScreen("privacy")} style={[styles.navItem, screen === "privacy" && styles.navActive]}>
            <Text style={[styles.navText, screen === "privacy" && styles.navTextActive]}>Privacy</Text>
          </Pressable>
          <Pressable onPress={() => setShowServerPanel((v) => !v)} style={[styles.navItem, showServerPanel && styles.navActive]}>
            <Text style={[styles.navText, showServerPanel && styles.navTextActive]}>Account</Text>
          </Pressable>
        </View>
      </View>

      {screen === "home" ? (
        <KeyboardAvoidingView style={styles.flex} behavior={Platform.OS === "ios" ? "padding" : undefined} keyboardVerticalOffset={8}>
          <ScrollView style={styles.flex} contentContainerStyle={styles.container} keyboardShouldPersistTaps="handled">
            {showServerPanel && (
              <View style={styles.serverCard}>
                <Text style={styles.cardTitle}>Connect to Solaceo</Text>
                <Text style={styles.cardBody}>Sign in to live Solaceo AI, or use the local research preview or your own cloud API.</Text>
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
                          placeholderTextColor="#6c7587"
                          autoCapitalize="none"
                          autoCorrect={false}
                          textContentType="username"
                          style={styles.serverInput}
                        />
                        <TextInput
                          value={accountPassword}
                          onChangeText={setAccountPassword}
                          placeholder="Password"
                          placeholderTextColor="#6c7587"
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
                  placeholderTextColor="#6c7587"
                  autoCapitalize="none"
                  autoCorrect={false}
                  style={styles.serverInput}
                />
                <TextInput
                  value={serverToken}
                  onChangeText={setServerToken}
                  placeholder="Preview token"
                  placeholderTextColor="#6c7587"
                  secureTextEntry
                  autoCapitalize="none"
                  autoCorrect={false}
                  style={styles.serverInput}
                />
                  </>
                ) : (
                  <>
                    <Text style={styles.cardBody}>Use the full HTTPS Chat API URL from the SAM output. Paste a current OIDC access token. It is stored in iOS Keychain / Android Keystore and is never written to app storage or logs. Refresh it manually when it expires.</Text>
                    <TextInput
                      value={cloudApiUrl}
                      onChangeText={setCloudApiUrl}
                      placeholder="https://...execute-api.../Prod/chat"
                      placeholderTextColor="#6c7587"
                      autoCapitalize="none"
                      autoCorrect={false}
                      keyboardType="url"
                      style={styles.serverInput}
                    />
                    <TextInput
                      value={cloudAccessToken}
                      onChangeText={setCloudAccessToken}
                      placeholder="OIDC JWT access token (leave blank to keep saved token)"
                      placeholderTextColor="#6c7587"
                      secureTextEntry
                      autoCapitalize="none"
                      autoCorrect={false}
                      style={styles.serverInput}
                    />
                    <Pressable onPress={() => { void clearCloudConfig().then(() => {
                      setConnectionMode("local");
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
                  <Pressable onPress={() => { void saveServerConfig(); }} disabled={signingIn} style={styles.serverSave}>
                    <Text style={styles.serverSaveText}>
                      {connectionMode === "solaceo" ? (signingIn ? "Signing in… (Solaceo may take a minute to wake)" : "Sign in") : "Use connection"}
                    </Text>
                  </Pressable>
                ) : null}
              </View>
            )}

            {messages.length === 0 ? (
              <View style={styles.emptyHero}>
                <View style={styles.heroOrb} accessible={false} />
                <Text accessibilityRole="header" style={styles.heading}>What’s on your mind?</Text>
                <Text style={styles.heroSub}>
                  Research preview with deterministic safety checks. Synthetic test prompts only.
                </Text>
                <View style={styles.chipsWrap}>
                  {STARTER_CHIPS.map((chip) => (
                    <Pressable
                      key={chip.title}
                      onPress={() => sendMessage(chip.prompt)}
                      disabled={busy || safetyLocked}
                      style={styles.chip}
                    >
                      <Text style={styles.chipTitle}>{chip.title}</Text>
                      <Text style={styles.chipBody}>{chip.prompt}</Text>
                    </Pressable>
                  ))}
                </View>
              </View>
            ) : (
              messages.map((m, i) => (
                <View key={i} style={[styles.bubble, m.role === "user" ? styles.userBubble : styles.assistantBubble]}>
                  <Text style={[styles.bubbleLabel, m.role === "assistant" && styles.assistantLabel]}>
                    {m.role === "user" ? "YOU" : "SOLACEO"}
                  </Text>
                  <Text style={styles.bubbleText}>{m.text}</Text>
                </View>
              ))
            )}

            {busy && (
              <View style={styles.loading}>
                <Animated.View style={[styles.thinkingMark, {
                  transform: [{ scale: pulse.interpolate({ inputRange: [0, 1], outputRange: [0.82, 1.12] }) }],
                  opacity: pulse.interpolate({ inputRange: [0, 1], outputRange: [0.65, 1] })
                }]} />
                <Text style={styles.loadingText}>Solaceo is thinking…</Text>
              </View>
            )}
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
            <View style={styles.composer}>
              <TextInput
                value={draft}
                onChangeText={(value) => {
                  setDraft(value);
                  if (!value.trim()) {
                    inputHeightRef.current = 44;
                    setInputHeight(44);
                  }
                }}
                placeholder={safetyLocked ? "Session paused. Tap New conversation." : "Message Solaceo…"}
                placeholderTextColor="#6c7587"
                multiline
                scrollEnabled={inputHeight >= 112}
                maxLength={4000}
                editable={!busy && !safetyLocked}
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
                onPress={() => setShowVoice((v) => !v)}
                accessibilityRole="button"
                accessibilityLabel="Toggle voice conversation"
                style={[styles.micPill, showVoice && styles.micPillActive]}
              >
                <View style={styles.micIcon}>
                  <View style={styles.micCapsule} />
                  <View style={styles.micStem} />
                  <View style={styles.micBase} />
                </View>
              </Pressable>
              <Pressable
                onPress={() => sendMessage(draft)}
                disabled={!draft.trim() || busy || safetyLocked}
                accessibilityRole="button"
                accessibilityLabel="Send message"
                style={[styles.sendButton, (!draft.trim() || busy || safetyLocked) && styles.sendDisabled]}
              >
                <Text style={styles.sendArrow}>↑</Text>
              </Pressable>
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
            ["Connection mode", "Local preview connects over private Wi-Fi to your Mac. Optional cloud mode sends confirmed text to your configured authenticated API; signed conversation history remains in device memory."],
            ["Cloud credentials", "Cloud access tokens are stored in the platform secure store. The current prototype requires manual token refresh and does not yet provide an interactive OIDC sign-in flow."],
            ["Voice processing", "Speech recognition must be available on-device. Review and correct the transcript before sending. Solaceo receives confirmed text only, and device speech reads the checked reply."],
            ["Unified safety gates", "Text and voice share one session and deterministic pre/post safety checks."],
            ["Provider processing", "Allowed turns forward to your configured AI provider when local inference is enabled."],
            ["Safety limitations", "English-only experimental checks; not clinically validated or monitored."]
          ].map(([title, description]) => (
            <View key={title} style={styles.card}>
              <Text style={styles.cardTitle}>{title}</Text>
              <Text style={styles.cardBody}>{description}</Text>
            </View>
          ))}
        </ScrollView>
      )}
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: "#0d0e11" },
  flex: { flex: 1 },
  header: {
    paddingHorizontal: 16,
    paddingVertical: 12,
    borderBottomWidth: 1,
    borderBottomColor: "rgba(255,255,255,0.08)",
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    flexWrap: "wrap",
    rowGap: 8,
  },
  brandRow: { flexDirection: "row", alignItems: "center", gap: 8 },
  brandOrb: { width: 18, height: 18, borderRadius: 6, backgroundColor: "#4fd1c5" },
  brand: { color: "#eef1f6", fontSize: 17, fontWeight: "700", letterSpacing: -0.3 },
  statusPill: {
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 999,
    backgroundColor: "#1b1e26",
    borderWidth: 1,
    borderColor: "rgba(255,255,255,0.1)",
  },
  statusPillPaused: { backgroundColor: "rgba(248,113,113,0.14)", borderColor: "rgba(248,113,113,0.35)" },
  statusPillText: { color: "#9aa3b2", fontSize: 10, fontWeight: "700" },
  statusPillTextPaused: { color: "#f87171" },
  nav: { flexDirection: "row", gap: 4 },
  navItem: { paddingVertical: 7, paddingHorizontal: 10, borderRadius: 9 },
  navActive: { backgroundColor: "#232732" },
  navText: { color: "#9aa3b2", fontSize: 12, fontWeight: "600" },
  navTextActive: { color: "#eef1f6" },
  mindNav: { flexDirection: "row", alignItems: "center", gap: 5, borderWidth: 1, borderColor: "rgba(0,229,255,0.35)" },
  mindDot: { width: 7, height: 7, borderRadius: 4, backgroundColor: "#00e5ff" },
  mindText: { color: "#7ee8f5", fontSize: 12, fontWeight: "700" },
  container: { padding: 16, paddingBottom: 32, maxWidth: 640, width: "100%", alignSelf: "center" },
  serverCard: {
    backgroundColor: "#15171c",
    borderColor: "rgba(255,255,255,0.1)",
    borderWidth: 1,
    padding: 14,
    borderRadius: 14,
    marginBottom: 14,
  },
  connectionModes: { flexDirection: "row", gap: 8, marginTop: 10 },
  modeButton: { borderWidth: 1, borderColor: "rgba(255,255,255,0.14)", borderRadius: 9, paddingHorizontal: 12, paddingVertical: 8, marginTop: 8 },
  modeButtonActive: { borderColor: "#4fd1c5", backgroundColor: "rgba(79,209,197,0.12)" },
  modeButtonText: { color: "#9aa3b2", fontSize: 12, fontWeight: "600" },
  modeButtonTextActive: { color: "#4fd1c5" },
  serverInput: {
    backgroundColor: "#0d0e11",
    borderColor: "rgba(255,255,255,0.12)",
    borderWidth: 1,
    borderRadius: 10,
    paddingHorizontal: 12,
    paddingVertical: 9,
    fontSize: 14,
    marginTop: 8,
    color: "#eef1f6",
  },
  serverSave: { backgroundColor: "#4fd1c5", borderRadius: 10, paddingVertical: 10, alignItems: "center", marginTop: 10 },
  serverSaveText: { color: "#071b1a", fontSize: 13, fontWeight: "700" },
  emptyHero: { alignItems: "center", paddingTop: 28, paddingBottom: 12 },
  heroOrb: { width: 44, height: 44, borderRadius: 14, backgroundColor: "#4fd1c5", marginBottom: 16 },
  heading: { color: "#eef1f6", fontSize: 28, fontWeight: "600", letterSpacing: -0.6, textAlign: "center" },
  heroSub: { color: "#9aa3b2", fontSize: 13, lineHeight: 20, textAlign: "center", marginTop: 8, marginBottom: 22, paddingHorizontal: 12 },
  chipsWrap: { width: "100%", gap: 10 },
  chip: {
    backgroundColor: "#15171c",
    borderColor: "rgba(255,255,255,0.09)",
    borderWidth: 1,
    borderRadius: 14,
    padding: 14,
  },
  chipTitle: { color: "#eef1f6", fontSize: 13, fontWeight: "600" },
  chipBody: { color: "#9aa3b2", fontSize: 12, lineHeight: 17, marginTop: 4 },
  bubble: { borderRadius: 16, padding: 14, marginTop: 10 },
  userBubble: {
    alignSelf: "flex-end",
    maxWidth: "85%",
    backgroundColor: "#252936",
    borderWidth: 1,
    borderColor: "rgba(255,255,255,0.08)",
  },
  assistantBubble: { alignSelf: "flex-start", width: "100%", paddingHorizontal: 4 },
  bubbleLabel: { color: "#6c7587", fontSize: 10, fontWeight: "700", letterSpacing: 1.1, marginBottom: 5 },
  assistantLabel: { color: "#4fd1c5" },
  bubbleText: { color: "#eef1f6", fontSize: 15, lineHeight: 23 },
  loading: { flexDirection: "row", alignItems: "center", gap: 10, paddingVertical: 12, paddingHorizontal: 4 },
  thinkingMark: { width: 10, height: 10, borderRadius: 5, backgroundColor: "#4fd1c5" },
  loadingText: { color: "#9aa3b2", fontSize: 13 },
  error: {
    color: "#f87171",
    fontSize: 12,
    lineHeight: 18,
    padding: 12,
    backgroundColor: "rgba(248,113,113,0.12)",
    borderRadius: 12,
    marginTop: 12,
  },
  reset: { alignSelf: "center", padding: 12, marginTop: 10 },
  resetText: { color: "#9aa3b2", fontSize: 12, fontWeight: "600" },
  composerDock: {
    paddingHorizontal: 14,
    paddingTop: 6,
    paddingBottom: Platform.OS === "ios" ? 8 : 6,
    backgroundColor: "#0d0e11",
  },
  composer: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    paddingHorizontal: 12,
    paddingVertical: 6,
    minHeight: 56,
    borderRadius: 28,
    borderWidth: 1,
    borderColor: "rgba(255,255,255,0.14)",
    backgroundColor: "#1b1e26",
  },
  input: {
    flex: 1,
    minWidth: 0,
    maxHeight: 112,
    minHeight: 44,
    paddingHorizontal: 6,
    paddingTop: 10,
    paddingBottom: 6,
    color: "#eef1f6",
    fontSize: 16,
    lineHeight: 21,
    textAlignVertical: "top",
  },
  micPill: {
    width: 38,
    height: 38,
    borderRadius: 19,
    backgroundColor: "#232732",
    alignItems: "center",
    justifyContent: "center",
  },
  micPillActive: { backgroundColor: "rgba(79,209,197,0.22)", borderWidth: 1, borderColor: "#4fd1c5" },
  micIcon: { width: 20, height: 22, alignItems: "center", justifyContent: "center" },
  micCapsule: { width: 8, height: 12, borderRadius: 4, borderWidth: 1.8, borderColor: "#eef1f6" },
  micStem: {
    width: 14,
    height: 6,
    borderBottomWidth: 1.8,
    borderLeftWidth: 1.8,
    borderRightWidth: 1.8,
    borderColor: "#eef1f6",
    borderBottomLeftRadius: 7,
    borderBottomRightRadius: 7,
    marginTop: -2,
  },
  micBase: { width: 1.8, height: 3, backgroundColor: "#eef1f6", marginTop: 1 },
  sendButton: {
    backgroundColor: "#4fd1c5",
    borderRadius: 20,
    width: 38,
    height: 38,
    alignItems: "center",
    justifyContent: "center",
  },
  sendArrow: { color: "#071b1a", fontSize: 22, lineHeight: 26, fontWeight: "700", marginTop: -2 },
  sendDisabled: { backgroundColor: "#232732", opacity: 0.5 },
  footer: { color: "#6c7587", fontSize: 10, textAlign: "center", marginTop: 6 },
  eyebrow: { color: "#4fd1c5", fontSize: 10, letterSpacing: 1.8, fontWeight: "700" },
  privacyHeading: { color: "#eef1f6", fontSize: 28, fontWeight: "600", marginTop: 8, letterSpacing: -0.5 },
  body: { color: "#9aa3b2", fontSize: 14, lineHeight: 22, marginTop: 10, marginBottom: 18 },
  card: {
    backgroundColor: "#15171c",
    borderColor: "rgba(255,255,255,0.08)",
    borderWidth: 1,
    padding: 16,
    borderRadius: 14,
    marginTop: 10,
  },
  cardTitle: { color: "#eef1f6", fontWeight: "700", fontSize: 13 },
  cardBody: { color: "#9aa3b2", fontSize: 12, lineHeight: 18, marginTop: 5 },
});
