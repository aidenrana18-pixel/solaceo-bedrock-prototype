import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  SafeAreaView, ScrollView, StatusBar, StyleSheet, Text, View, Image,
  Pressable, TextInput, KeyboardAvoidingView, Platform, Animated, Easing
} from "react-native";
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
import { FONTS, Palette, useTheme } from "./ui/theme";

type Screen = "home" | "privacy";
type Message = { role: "user" | "assistant"; text: string };

// Things the menu asks the chat to do. `n` changes on every request.
export type ChatCommand =
  | { n: number; kind: "new" | "chat" | "privacy" | "account" }
  | { n: number; kind: "draft"; text: string };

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
  onOpenMenu?: () => void;
  onOpenHelp?: () => void;
  command?: ChatCommand | null;
};

export default function SolaceoChat({ mindPercent = null, onOpenMind, onOpenMenu, onOpenHelp, command }: ChatProps = {}) {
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
      if (saved.mode === "cloud" && saved.hasToken) setShowServerPanel(false);
      else setShowServerPanel(true);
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
        if (data.safety_state === "active") setSafetyLocked(true);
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

  return (
    <SafeAreaView style={styles.safe}>
      <StatusBar barStyle={t.mode === "dark" ? "light-content" : "dark-content"} />
      <View style={styles.header}>
        <Pressable onPress={onOpenMenu} style={styles.iconBtn} accessibilityRole="button" accessibilityLabel="Open menu">
          <View style={styles.burger}><View style={styles.burgerLine} /><View style={styles.burgerLine} /><View style={styles.burgerLine} /></View>
        </Pressable>
        <View style={styles.brandRow}>
          <Image source={require("./assets/logo.png")} style={styles.logo} accessibilityIgnoresInvertColors />
          <Text style={styles.brand}>Solaceo</Text>
        </View>
        <View style={styles.headerRight}>
          {onOpenMind ? (
            <Pressable
              onPress={onOpenMind}
              style={styles.mindPill}
              accessibilityRole="button"
              accessibilityLabel="Open Solaceo's mind, the live Solaceo Autonomous brain"
            >
              <View style={styles.mindDot} />
              <Text style={styles.mindText}>
                Mind{typeof mindPercent === "number" ? ` ${Math.round(mindPercent)}%` : ""}
              </Text>
            </Pressable>
          ) : null}
          <Pressable onPress={onOpenHelp} style={styles.helpBtn} accessibilityRole="button" accessibilityLabel="Help now: talk to a person">
            <Text style={styles.helpText}>Help</Text>
          </Pressable>
        </View>
      </View>
      <View style={styles.subbar}>
        <View style={[styles.statusPill, safetyLocked && styles.statusPillPaused]}>
          <Text style={[styles.statusPillText, safetyLocked && styles.statusPillTextPaused]}>
            {safetyLocked ? "Session: Paused" : "Session: Clear"}
          </Text>
        </View>
        <View style={styles.subbarActions}>
          <Pressable onPress={() => setScreen(screen === "privacy" ? "home" : "privacy")} accessibilityRole="button">
            <Text style={[styles.subLink, screen === "privacy" && styles.subLinkActive]}>Privacy</Text>
          </Pressable>
          <Pressable onPress={() => { setScreen("home"); setShowServerPanel((v) => !v); }} accessibilityRole="button">
            <Text style={[styles.subLink, showServerPanel && styles.subLinkActive]}>Account</Text>
          </Pressable>
          <Pressable onPress={() => void reset()} accessibilityRole="button">
            <Text style={styles.subLink}>Reset session</Text>
          </Pressable>
        </View>
      </View>

      {screen === "home" ? (
        <KeyboardAvoidingView style={styles.flex} behavior={Platform.OS === "ios" ? "padding" : undefined} keyboardVerticalOffset={8}>
          <ScrollView style={styles.flex} contentContainerStyle={styles.container} keyboardShouldPersistTaps="handled">
            {gateOpen ? (
              <View style={styles.card}>
                <Text style={styles.cardHeading}>Solaceo research preview · Adults 18+</Text>
                <Text style={styles.cardBody}>
                  This is an experimental AI prototype, not therapy, not a clinical service, and not an emergency service.
                  Conversations are not monitored by a human. Use synthetic test content only. If you are under 18, do not continue.
                </Text>
                <Pressable
                  onPress={() => setAdultChecked((v) => !v)}
                  accessibilityRole="checkbox"
                  accessibilityState={{ checked: adultChecked }}
                  style={styles.checkRow}
                >
                  <View style={[styles.checkBox, adultChecked && styles.checkBoxOn]}>
                    {adultChecked ? <Text style={styles.checkMark}>✓</Text> : null}
                  </View>
                  <Text style={[styles.cardBody, styles.flex]}>I confirm that I am 18 or older and will use synthetic test content only.</Text>
                </Pressable>
                <Pressable
                  onPress={() => updateSettings({ adultConfirmed: true })}
                  disabled={!adultChecked}
                  style={[styles.primaryBtn, !adultChecked && styles.disabled]}
                  accessibilityRole="button"
                >
                  <Text style={styles.primaryBtnText}>Enter research preview</Text>
                </Pressable>
              </View>
            ) : null}

            {showServerPanel && !gateOpen && (
              <View style={styles.card}>
                <Text style={styles.cardHeading}>Connect to Solaceo</Text>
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
                  <Pressable onPress={() => { void saveServerConfig(); }} disabled={signingIn} style={[styles.primaryBtn, signingIn && styles.disabled]}>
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
                      <Text style={styles.noticeStrong}>Solaceo is in research preview. </Text>
                      Every message is safety-checked, but it's an AI, not a therapist. Please use test content only.
                    </Text>
                    <Pressable onPress={() => updateSettings({ noticeClosed: true })} accessibilityRole="button" accessibilityLabel="Dismiss notice" hitSlop={10}>
                      <Text style={styles.noticeClose}>✕</Text>
                    </Pressable>
                  </View>
                ) : null}
                <Image source={require("./assets/logo.png")} style={styles.watermark} accessible={false} />
                <Text accessibilityRole="header" style={styles.heading}>What’s on your mind?</Text>
                <Text style={styles.heroSub}>Speak or type whatever is on your mind. Solaceo listens first.</Text>
                <View style={styles.chipsWrap}>
                  {STARTER_CHIPS.map((chip) => (
                    <Pressable
                      key={chip.title}
                      onPress={() => sendMessage(chip.prompt)}
                      disabled={busy || safetyLocked || gateOpen}
                      style={({ pressed }) => [styles.chip, pressed && styles.chipPressed]}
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
                  <Text style={m.role === "user" ? styles.userText : styles.aiText}>{m.text}</Text>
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
            <View style={styles.composer}>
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
                placeholder={gateOpen ? "Confirm 18+ above to start" : safetyLocked ? "Session paused. Tap New conversation." : "Message Solaceo…"}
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
                onPress={() => { setShowVoice((v) => !v); markStep("voice"); }}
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
    header: {
      paddingHorizontal: 12,
      paddingTop: 8,
      paddingBottom: 6,
      flexDirection: "row",
      alignItems: "center",
      gap: 8,
    },
    iconBtn: { width: 44, height: 44, alignItems: "center", justifyContent: "center", borderRadius: 12 },
    burger: { width: 20, gap: 4 },
    burgerLine: { height: 2, borderRadius: 2, backgroundColor: t.ink },
    brandRow: { flexDirection: "row", alignItems: "center", gap: 8, flex: 1 },
    logo: { width: 28, height: 28, borderRadius: 7 },
    brand: { color: t.ink, fontSize: 22, fontFamily: FONTS.displayMedium, letterSpacing: -0.4 },
    headerRight: { flexDirection: "row", alignItems: "center", gap: 6 },
    mindPill: {
      flexDirection: "row", alignItems: "center", gap: 6, paddingVertical: 7, paddingHorizontal: 11, borderRadius: 999,
      backgroundColor: t.surface, borderWidth: 1, borderColor: t.border,
    },
    mindDot: { width: 7, height: 7, borderRadius: 4, backgroundColor: t.accent },
    mindText: { color: t.ink, fontSize: 13, fontFamily: FONTS.textSemi },
    helpBtn: { paddingVertical: 7, paddingHorizontal: 11, borderRadius: 999, backgroundColor: t.dangerBg },
    helpText: { color: t.help, fontSize: 13, fontFamily: FONTS.textSemi },
    subbar: {
      flexDirection: "row", alignItems: "center", justifyContent: "space-between",
      paddingHorizontal: 16, paddingBottom: 10, borderBottomWidth: 1, borderBottomColor: t.border,
    },
    subbarActions: { flexDirection: "row", gap: 14 },
    subLink: { color: t.muted, fontSize: 13, fontFamily: FONTS.textMedium },
    subLinkActive: { color: t.accent },
    statusPill: { paddingHorizontal: 10, paddingVertical: 4, borderRadius: 999, backgroundColor: t.accentGlow },
    statusPillPaused: { backgroundColor: t.dangerBg },
    statusPillText: { color: t.accent, fontSize: 12, fontFamily: FONTS.textSemi },
    statusPillTextPaused: { color: t.danger },
    container: { padding: 18, paddingBottom: 30 },
    card: {
      backgroundColor: t.surface, borderColor: t.border, borderWidth: 1, borderRadius: 20, padding: 18, marginBottom: 14,
      shadowColor: "#10262b", shadowOpacity: t.mode === "light" ? 0.07 : 0, shadowRadius: 20, shadowOffset: { width: 0, height: 8 },
    },
    cardHeading: { color: t.ink, fontSize: 19, lineHeight: 24, fontFamily: FONTS.displayMedium, marginBottom: 6 },
    cardBody: { color: t.inkSoft, fontSize: 14.5, lineHeight: 21, fontFamily: FONTS.text, marginTop: 4 },
    checkRow: { flexDirection: "row", gap: 10, alignItems: "flex-start", marginTop: 12 },
    checkBox: { width: 22, height: 22, borderRadius: 6, borderWidth: 1.5, borderColor: t.borderStrong, marginTop: 4, alignItems: "center", justifyContent: "center" },
    checkBoxOn: { backgroundColor: t.accent, borderColor: t.accent },
    checkMark: { color: t.accentInk, fontSize: 13, fontFamily: FONTS.textBold },
    primaryBtn: { backgroundColor: t.accent, borderRadius: 12, paddingVertical: 12, paddingHorizontal: 18, alignItems: "center", marginTop: 14, alignSelf: "flex-start" },
    primaryBtnText: { color: t.accentInk, fontSize: 15, fontFamily: FONTS.textSemi },
    disabled: { opacity: 0.45 },
    connectionModes: { flexDirection: "row", flexWrap: "wrap", gap: 8, marginTop: 10 },
    modeButton: { borderWidth: 1, borderColor: t.border, backgroundColor: t.surface, borderRadius: 999, paddingHorizontal: 14, paddingVertical: 8, marginTop: 8, alignSelf: "flex-start" },
    modeButtonActive: { borderColor: t.accent, backgroundColor: t.accentGlow },
    modeButtonText: { color: t.inkSoft, fontSize: 13, fontFamily: FONTS.textMedium },
    modeButtonTextActive: { color: t.accent },
    serverInput: {
      backgroundColor: t.bg, borderColor: t.border, borderWidth: 1, borderRadius: 12,
      color: t.ink, paddingHorizontal: 12, paddingVertical: 11, fontSize: 15, fontFamily: FONTS.text, marginTop: 10,
    },
    emptyHero: { alignItems: "center", paddingTop: 6 },
    notice: {
      flexDirection: "row", alignItems: "flex-start", gap: 10, alignSelf: "stretch",
      backgroundColor: t.mode === "dark" ? "rgba(159,216,188,0.16)" : "#e3f3ea", borderRadius: 14, padding: 12, marginBottom: 26,
    },
    noticeIcon: { color: t.accent, fontSize: 16, marginTop: 1 },
    noticeText: { flex: 1, color: t.ink, fontSize: 13.5, lineHeight: 20, fontFamily: FONTS.text },
    noticeStrong: { fontFamily: FONTS.textBold },
    noticeClose: { color: t.muted, fontSize: 14, padding: 2 },
    watermark: { width: 64, height: 64, borderRadius: 16, opacity: t.mode === "dark" ? 0.9 : 0.16, marginBottom: 16 },
    heading: { color: t.ink, fontSize: 34, lineHeight: 38, fontFamily: FONTS.display, letterSpacing: -0.8, textAlign: "center" },
    heroSub: { color: t.inkSoft, fontSize: 15.5, lineHeight: 23, textAlign: "center", marginTop: 10, maxWidth: 330, fontFamily: FONTS.text },
    chipsWrap: { width: "100%", gap: 10, marginTop: 26 },
    chip: {
      backgroundColor: t.surface, borderColor: t.border, borderWidth: 1, borderRadius: 18, paddingHorizontal: 18, paddingVertical: 15,
      shadowColor: "#10262b", shadowOpacity: t.mode === "light" ? 0.04 : 0, shadowRadius: 4, shadowOffset: { width: 0, height: 1 },
    },
    chipPressed: { backgroundColor: t.surfaceHover },
    chipTitle: { color: t.ink, fontSize: 16, fontFamily: FONTS.displayMedium, marginBottom: 4 },
    chipBody: { color: t.inkSoft, fontSize: 14, lineHeight: 20, fontFamily: FONTS.text },
    bubble: { marginBottom: 14, maxWidth: "92%" },
    userBubble: {
      alignSelf: "flex-end", backgroundColor: t.user, borderRadius: 20, borderBottomRightRadius: 6,
      paddingHorizontal: 15, paddingVertical: 11, borderWidth: 1, borderColor: t.border,
    },
    assistantBubble: { alignSelf: "flex-start", paddingHorizontal: 2, paddingVertical: 4 },
    userText: { color: t.ink, fontSize: 16, lineHeight: 23, fontFamily: FONTS.text },
    aiText: { color: t.ink, fontSize: 19, lineHeight: 27, fontFamily: FONTS.display },
    loading: { flexDirection: "row", alignItems: "center", gap: 10, paddingVertical: 8 },
    thinkingMark: { width: 14, height: 14, borderRadius: 7, backgroundColor: t.glass },
    loadingText: { color: t.muted, fontSize: 14, fontFamily: FONTS.textMedium },
    crisisCard: { backgroundColor: t.dangerBg, borderRadius: 16, padding: 14, marginTop: 6, gap: 10 },
    crisisText: { color: t.danger, fontSize: 14.5, lineHeight: 21, fontFamily: FONTS.textMedium },
    crisisBtn: { backgroundColor: t.help, borderRadius: 12, paddingVertical: 10, paddingHorizontal: 14, alignSelf: "flex-start" },
    crisisBtnText: { color: "#ffffff", fontSize: 14, fontFamily: FONTS.textSemi },
    error: { color: t.danger, fontSize: 14, lineHeight: 20, marginTop: 8, fontFamily: FONTS.text },
    reset: { alignSelf: "center", marginTop: 14, paddingVertical: 8, paddingHorizontal: 16, borderRadius: 999, borderWidth: 1, borderColor: t.border, backgroundColor: t.surface },
    resetText: { color: t.inkSoft, fontSize: 13, fontFamily: FONTS.textSemi },
    composerDock: { paddingHorizontal: 12, paddingBottom: 6, paddingTop: 6 },
    composer: {
      flexDirection: "row", alignItems: "flex-end", gap: 8, backgroundColor: t.surface,
      borderRadius: 24, borderWidth: 1, borderColor: t.border, padding: 8,
      shadowColor: "#10262b", shadowOpacity: t.mode === "light" ? 0.08 : 0, shadowRadius: 18, shadowOffset: { width: 0, height: 6 },
    },
    input: { flex: 1, color: t.ink, fontSize: 16, fontFamily: FONTS.text, paddingHorizontal: 10, paddingTop: 11, paddingBottom: 11 },
    micPill: {
      height: 44, paddingHorizontal: 12, borderRadius: 22, flexDirection: "row", alignItems: "center", gap: 6,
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
    sendButton: { width: 44, height: 44, borderRadius: 22, backgroundColor: t.ink, alignItems: "center", justifyContent: "center" },
    sendDisabled: { opacity: 0.25 },
    sendArrow: { color: t.bg, fontSize: 20, fontFamily: FONTS.textBold, marginTop: -2 },
    footer: { color: t.muted, fontSize: 11.5, textAlign: "center", marginTop: 7, fontFamily: FONTS.text },
    eyebrow: { color: t.accent, fontSize: 11, fontFamily: FONTS.textBold, letterSpacing: 1.2 },
    privacyHeading: { color: t.ink, fontSize: 30, lineHeight: 34, fontFamily: FONTS.display, marginTop: 8, marginBottom: 8 },
    body: { color: t.inkSoft, fontSize: 15, lineHeight: 22, marginBottom: 18, fontFamily: FONTS.text },
  });
}
