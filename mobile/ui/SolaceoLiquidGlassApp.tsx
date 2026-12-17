import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  ActivityIndicator,
  Alert,
  KeyboardAvoidingView,
  Linking,
  Modal,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";
import * as Haptics from "expo-haptics";
import * as SecureStore from "expo-secure-store";
import { WebView, WebViewMessageEvent } from "react-native-webview";

import {
  SOLACEO_LIVE_BASE,
  clearCloudConfig,
  loadSavedCloudConfig,
  postChatTurn,
  setChatContext,
  signInToSolaceo,
} from "../config";
import { buildSolaceoAppHtml } from "./solaceoAppHtml";

const AUTONOMY_STATUS_URL = "https://solaceo-neural.onrender.com/neural/status.json";
const ADULT_CONFIRM_KEY = "solaceo.adult-confirmed.v1";

type BridgeMessage = {
  type?: string;
  style?: string;
  number?: string;
  requestId?: string;
  message?: string;
  sessionId?: string;
  mood?: string;
  orbId?: string;
  styleNotes?: string[];
};

type WebViewHandle = React.ComponentRef<typeof WebView>;

function sendWebViewResult(
  webView: React.RefObject<WebViewHandle | null>,
  requestId: string | undefined,
  result?: unknown,
  error?: string,
) {
  if (!requestId) return;
  const payload = JSON.stringify({ requestId, result, error });
  webView.current?.injectJavaScript(
    `window.__solaceoReceiveNative && window.__solaceoReceiveNative(${payload}); true;`,
  );
}

export default function SolaceoLiquidGlassApp() {
  const webViewRef = useRef<WebViewHandle>(null);
  const [username, setUsername] = useState("admin");
  const [password, setPassword] = useState("");
  const [signedIn, setSignedIn] = useState(false);
  const [signingIn, setSigningIn] = useState(false);
  const [adultConfirmed, setAdultConfirmed] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [ready, setReady] = useState(false);
  const html = useMemo(
    () => buildSolaceoAppHtml({ apiBase: SOLACEO_LIVE_BASE, previewToken: "", embeddedInMobile: true }),
    [],
  );

  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const [saved, adultValue] = await Promise.all([
          loadSavedCloudConfig(),
          SecureStore.getItemAsync(ADULT_CONFIRM_KEY),
        ]);
        if (!active) return;
        setAdultConfirmed(adultValue === "true");
        setSignedIn(saved.mode === "cloud" && saved.hasToken);
      } catch {
        if (active) {
          setAdultConfirmed(false);
          setSignedIn(false);
        }
      } finally {
        if (active) setReady(true);
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  const openAccountSettings = () => {
    setSettingsOpen(true);
  };

  const signIn = async () => {
    try {
      if (!adultConfirmed) throw new Error("Confirm that you are 18 or older to continue.");
      setSigningIn(true);
      await signInToSolaceo(username, password);
      await SecureStore.setItemAsync(ADULT_CONFIRM_KEY, "true", {
        keychainAccessible: SecureStore.WHEN_UNLOCKED_THIS_DEVICE_ONLY,
      });
      setPassword("");
      setSignedIn(true);
      setSettingsOpen(false);
    } catch (error) {
      Alert.alert("Sign-in failed", error instanceof Error ? error.message : "Solaceo could not sign you in.");
    } finally {
      setSigningIn(false);
    }
  };

  const onMessage = async (event: WebViewMessageEvent) => {
    let message: BridgeMessage;
    try {
      message = JSON.parse(event.nativeEvent.data) as BridgeMessage;
    } catch {
      return;
    }
    if (message.type === "openServerSettings" || message.type === "openAccountSettings") {
      openAccountSettings();
    } else if (message.type === "signOut") {
      await clearCloudConfig();
      setSignedIn(false);
      setSettingsOpen(true);
    } else if (message.type === "chat") {
      try {
        if (!signedIn) {
          setSettingsOpen(true);
          throw new Error("Sign in to Solaceo before starting a chat.");
        }
        if (!adultConfirmed) {
          setSettingsOpen(true);
          throw new Error("Confirm that you are 18 or older before chatting.");
        }
        const memoryItems = [
          message.mood ? `Current mood: ${message.mood}.` : "",
          message.orbId ? `Selected companion: ${message.orbId}.` : "",
          ...(Array.isArray(message.styleNotes) ? message.styleNotes : []),
        ].filter(Boolean).slice(0, 20);
        setChatContext({ locale: "en-AU", memoryItems, adultConfirmed: true });
        const result = await postChatTurn(
          String(message.message || ""),
          String(message.sessionId || ""),
        );
        sendWebViewResult(webViewRef, message.requestId, result);
      } catch (error) {
        sendWebViewResult(
          webViewRef,
          message.requestId,
          undefined,
          error instanceof Error ? error.message : "Solaceo could not reach the chat service.",
        );
      }
    } else if (message.type === "autonomyStatus") {
      try {
        const response = await fetch(AUTONOMY_STATUS_URL, {
          headers: { Accept: "application/json" },
        });
        if (!response.ok) throw new Error("The live research status is unavailable.");
        sendWebViewResult(webViewRef, message.requestId, await response.json());
      } catch (error) {
        sendWebViewResult(
          webViewRef,
          message.requestId,
          undefined,
          error instanceof Error ? error.message : "The live research status is unavailable.",
        );
      }
    } else if (message.type === "openAutonomyPage") {
      try {
        await Linking.openURL("https://solaceo-neural.onrender.com/neural/");
      } catch {
        Alert.alert("Unable to open the research page", "Try again when you have an internet connection.");
      }
    } else if (message.type === "haptic") {
      try {
        if (message.style === "success") {
          await Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success);
        } else if (message.style === "medium") {
          await Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Medium);
        } else {
          await Haptics.selectionAsync();
        }
      } catch {
        // Haptics are optional on some host devices.
      }
    } else if (message.type === "dial") {
      const number = String(message.number || "").replace(/\D/g, "");
      if (["131114", "1300224636", "139276", "000"].includes(number)) {
        try {
          await Linking.openURL(`tel:${number}`);
        } catch {
          Alert.alert("Unable to place the call", "Use the number shown in the support panel.");
        }
      }
    }
  };

  if (!ready) {
    return (
      <View style={styles.loading}>
        <ActivityIndicator color="#A98C79" />
      </View>
    );
  }

  return (
    <View style={styles.fill}>
      <WebView
        ref={webViewRef}
        originWhitelist={["*"]}
        source={{ html, baseUrl: `${SOLACEO_LIVE_BASE}/` }}
        javaScriptEnabled
        domStorageEnabled
        allowsBackForwardNavigationGestures={false}
        contentInsetAdjustmentBehavior="never"
        onMessage={onMessage}
        onShouldStartLoadWithRequest={(request) => {
          if (request.url.startsWith("tel:")) {
            void Linking.openURL(request.url);
            return false;
          }
          return true;
        }}
      />

      <Modal
        animationType="fade"
        transparent
        visible={settingsOpen}
        onRequestClose={() => setSettingsOpen(false)}
      >
        <KeyboardAvoidingView
          behavior={Platform.OS === "ios" ? "padding" : undefined}
          style={styles.modalBackdrop}
        >
          <View style={styles.sheet}>
            <ScrollView keyboardShouldPersistTaps="handled">
              <Text style={styles.eyebrow}>SOLACEO ACCOUNT</Text>
              <Text style={styles.title}>Sign in to Solaceo</Text>
              <Text style={styles.body}>
                Sign in once to connect this app to Solaceo. Your password is sent over HTTPS and is not saved on this device.
              </Text>
              <Text style={styles.label}>Username</Text>
              <TextInput
                autoCapitalize="none"
                autoCorrect={false}
                onChangeText={setUsername}
                placeholder="Solaceo username"
                placeholderTextColor="#9A9188"
                style={styles.input}
                value={username}
              />
              <Text style={styles.label}>Password</Text>
              <TextInput
                autoCapitalize="none"
                autoCorrect={false}
                onChangeText={setPassword}
                onSubmitEditing={() => void signIn()}
                placeholder="Solaceo password"
                placeholderTextColor="#9A9188"
                secureTextEntry
                style={styles.input}
                value={password}
              />
              <Text style={styles.note}>The short-lived access token is stored in iPhone Keychain. Claude remains behind Solaceo’s hosted service.</Text>
              <Pressable
                accessibilityRole="checkbox"
                accessibilityState={{ checked: adultConfirmed }}
                onPress={() => setAdultConfirmed((value) => !value)}
                style={styles.consentRow}
              >
                <View style={[styles.checkbox, adultConfirmed && styles.checkboxChecked]}>
                  {adultConfirmed ? <Text style={styles.checkmark}>✓</Text> : null}
                </View>
                <Text style={styles.consentText}>I confirm I am 18 or older.</Text>
              </Pressable>
              <Pressable disabled={signingIn} onPress={() => void signIn()} style={styles.primaryButton}>
                <Text style={styles.primaryButtonText}>{signingIn ? "Signing in…" : "Sign in"}</Text>
              </Pressable>
              {signedIn ? (
                <Pressable onPress={() => setSettingsOpen(false)} style={styles.secondaryButton}>
                  <Text style={styles.secondaryButtonText}>Back to Solaceo</Text>
                </Pressable>
              ) : (
                <Pressable onPress={() => setSettingsOpen(false)} style={styles.secondaryButton}>
                  <Text style={styles.secondaryButtonText}>Not now</Text>
                </Pressable>
              )}
            </ScrollView>
          </View>
        </KeyboardAvoidingView>
      </Modal>
    </View>
  );
}

const styles = StyleSheet.create({
  fill: { flex: 1, backgroundColor: "#F7F3EE" },
  loading: { flex: 1, alignItems: "center", justifyContent: "center", backgroundColor: "#F7F3EE" },
  modalBackdrop: { flex: 1, justifyContent: "center", padding: 22, backgroundColor: "rgba(28,24,20,0.35)" },
  sheet: { maxHeight: "90%", padding: 22, borderRadius: 28, backgroundColor: "rgba(255,255,255,0.96)", borderWidth: 1, borderColor: "rgba(255,255,255,0.7)" },
  eyebrow: { color: "#A98C79", fontSize: 10, fontWeight: "700", letterSpacing: 1.5 },
  title: { marginTop: 7, color: "#24211F", fontSize: 27, fontFamily: "serif" },
  body: { marginTop: 9, marginBottom: 17, color: "#625A54", fontSize: 14, lineHeight: 20 },
  label: { marginTop: 8, marginBottom: 6, color: "#514942", fontSize: 12, fontWeight: "600" },
  input: { minHeight: 48, paddingHorizontal: 14, borderRadius: 14, borderWidth: 1, borderColor: "#E6DED7", color: "#24211F", backgroundColor: "#FBF9F7", fontSize: 14 },
  note: { marginTop: 9, color: "#827970", fontSize: 11, lineHeight: 16 },
  consentRow: { flexDirection: "row", alignItems: "center", gap: 10, marginTop: 13 },
  checkbox: { width: 20, height: 20, borderRadius: 6, borderWidth: 1, borderColor: "#A99D93", alignItems: "center", justifyContent: "center" },
  checkboxChecked: { backgroundColor: "#282320", borderColor: "#282320" },
  checkmark: { color: "#FFFFFF", fontSize: 13, fontWeight: "700" },
  consentText: { color: "#514942", fontSize: 13 },
  primaryButton: { height: 48, marginTop: 18, alignItems: "center", justifyContent: "center", borderRadius: 24, backgroundColor: "#282320" },
  primaryButtonText: { color: "#FFFFFF", fontSize: 14, fontWeight: "600" },
  secondaryButton: { height: 42, marginTop: 7, alignItems: "center", justifyContent: "center" },
  secondaryButtonText: { color: "#746B64", fontSize: 13, fontWeight: "500" },
});
