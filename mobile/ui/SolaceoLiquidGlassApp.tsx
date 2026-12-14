import React, { useEffect, useMemo, useState } from "react";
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

import { getPreviewConfig, setPreviewConfig } from "../config";
import { buildSolaceoAppHtml } from "./solaceoAppHtml";

const API_BASE_KEY = "solaceo.local-preview.api-base";
const PREVIEW_TOKEN_KEY = "solaceo.local-preview.token";

type BridgeMessage = {
  type?: string;
  style?: string;
  number?: string;
};

function cleanApiBase(value: string): string {
  const clean = value.trim().replace(/\/+$/, "");
  const parsed = new URL(clean);
  if (!['http:', 'https:'].includes(parsed.protocol) || !parsed.hostname) {
    throw new Error("Enter a valid Mac preview address, such as http://192.168.1.10:8765.");
  }
  if (parsed.pathname !== "/" || parsed.search || parsed.hash) {
    throw new Error("Enter only the server address, without a page path or query.");
  }
  return clean;
}

export default function SolaceoLiquidGlassApp() {
  const initial = getPreviewConfig();
  const [apiBase, setApiBase] = useState(initial.apiBase);
  const [previewToken, setPreviewToken] = useState(initial.previewToken);
  const [serverUrlDraft, setServerUrlDraft] = useState(initial.apiBase);
  const [tokenDraft, setTokenDraft] = useState(initial.previewToken);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [ready, setReady] = useState(false);
  const html = useMemo(
    () => buildSolaceoAppHtml({ apiBase, previewToken, embeddedInMobile: true }),
    [apiBase, previewToken],
  );

  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const [savedUrl, savedToken] = await Promise.all([
          SecureStore.getItemAsync(API_BASE_KEY),
          SecureStore.getItemAsync(PREVIEW_TOKEN_KEY),
        ]);
        const nextUrl = savedUrl || getPreviewConfig().apiBase;
        const nextToken = savedToken || "";
        await setPreviewConfig(nextUrl, nextToken);
        if (!active) return;
        setApiBase(nextUrl);
        setPreviewToken(nextToken);
        setServerUrlDraft(nextUrl);
        setTokenDraft(nextToken);
        if (!savedToken) setSettingsOpen(true);
      } catch {
        if (active) setSettingsOpen(true);
      } finally {
        if (active) setReady(true);
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  const openServerSettings = () => {
    setServerUrlDraft(apiBase);
    setTokenDraft(previewToken);
    setSettingsOpen(true);
  };

  const saveSettings = async () => {
    try {
      const nextUrl = cleanApiBase(serverUrlDraft);
      const nextToken = tokenDraft.trim();
      if (!nextToken) throw new Error("Paste the pairing token printed by the local preview server.");
      await Promise.all([
        SecureStore.setItemAsync(API_BASE_KEY, nextUrl),
        SecureStore.setItemAsync(PREVIEW_TOKEN_KEY, nextToken, {
          keychainAccessible: SecureStore.WHEN_UNLOCKED_THIS_DEVICE_ONLY,
        }),
        setPreviewConfig(nextUrl, nextToken),
      ]);
      setApiBase(nextUrl);
      setPreviewToken(nextToken);
      setSettingsOpen(false);
    } catch (error) {
      Alert.alert("Check the connection details", error instanceof Error ? error.message : "The preview settings could not be saved.");
    }
  };

  const onMessage = async (event: WebViewMessageEvent) => {
    let message: BridgeMessage;
    try {
      message = JSON.parse(event.nativeEvent.data) as BridgeMessage;
    } catch {
      return;
    }
    if (message.type === "openServerSettings") {
      openServerSettings();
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
        key={`${apiBase}:${previewToken}`}
        originWhitelist={["*"]}
        source={{ html, baseUrl: `${apiBase}/` }}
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
              <Text style={styles.eyebrow}>PRIVATE LOCAL PREVIEW</Text>
              <Text style={styles.title}>Connect to your Mac</Text>
              <Text style={styles.body}>
                Keep the Mac and iPhone on the same Wi-Fi. Paste the iPhone LAN address and pairing token printed by the Solaceo preview server.
              </Text>
              <Text style={styles.label}>Mac server address</Text>
              <TextInput
                autoCapitalize="none"
                autoCorrect={false}
                keyboardType="url"
                onChangeText={setServerUrlDraft}
                placeholder="http://192.168.1.10:8765"
                placeholderTextColor="#9A9188"
                style={styles.input}
                value={serverUrlDraft}
              />
              <Text style={styles.label}>Pairing token</Text>
              <TextInput
                autoCapitalize="none"
                autoCorrect={false}
                onChangeText={setTokenDraft}
                placeholder="Paste the local preview token"
                placeholderTextColor="#9A9188"
                secureTextEntry
                style={styles.input}
                value={tokenDraft}
              />
              <Text style={styles.note}>The token is stored in iPhone Keychain and sent only to this local server.</Text>
              <Pressable onPress={() => void saveSettings()} style={styles.primaryButton}>
                <Text style={styles.primaryButtonText}>Save &amp; connect</Text>
              </Pressable>
              <Pressable onPress={() => setSettingsOpen(false)} style={styles.secondaryButton}>
                <Text style={styles.secondaryButtonText}>Close</Text>
              </Pressable>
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
  primaryButton: { height: 48, marginTop: 18, alignItems: "center", justifyContent: "center", borderRadius: 24, backgroundColor: "#282320" },
  primaryButtonText: { color: "#FFFFFF", fontSize: 14, fontWeight: "600" },
  secondaryButton: { height: 42, marginTop: 7, alignItems: "center", justifyContent: "center" },
  secondaryButtonText: { color: "#746B64", fontSize: 13, fontWeight: "500" },
});
