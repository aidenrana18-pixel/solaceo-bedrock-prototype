import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  KeyboardAvoidingView,
  Modal,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";

import { buildSolaceoAppHtml } from "./solaceoAppHtml";

const API_BASE_KEY = "solaceo.local-preview.api-base";
const PREVIEW_TOKEN_KEY = "solaceo.local-preview.token";
const DEFAULT_API_BASE = "http://127.0.0.1:8765";
const iframeStyle: React.CSSProperties = {
  position: "absolute",
  inset: 0,
  width: "100%",
  height: "100%",
  border: "none",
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

export default function SolaceoLiquidGlassAppWeb() {
  const iframeRef = useRef<HTMLIFrameElement | null>(null);
  const [apiBase, setApiBase] = useState(DEFAULT_API_BASE);
  const [previewToken, setPreviewToken] = useState("");
  const [serverUrlDraft, setServerUrlDraft] = useState(DEFAULT_API_BASE);
  const [tokenDraft, setTokenDraft] = useState("");
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [ready, setReady] = useState(false);
  const html = useMemo(
    () => buildSolaceoAppHtml({ apiBase, previewToken, embeddedInMobile: true }),
    [apiBase, previewToken],
  );

  useEffect(() => {
    try {
      const savedUrl = window.localStorage.getItem(API_BASE_KEY) || DEFAULT_API_BASE;
      const savedToken = window.localStorage.getItem(PREVIEW_TOKEN_KEY) || "";
      setApiBase(savedUrl);
      setPreviewToken(savedToken);
      setServerUrlDraft(savedUrl);
      setTokenDraft(savedToken);
      if (!savedToken) setSettingsOpen(true);
    } catch {
      setSettingsOpen(true);
    }
    setReady(true);
  }, []);

  useEffect(() => {
    const receiveBridge = (event: MessageEvent) => {
      if (event.source !== iframeRef.current?.contentWindow) return;
      const message = event.data as { type?: string; number?: string };
      if (message?.type === "openServerSettings") {
        setServerUrlDraft(apiBase);
        setTokenDraft(previewToken);
        setSettingsOpen(true);
      } else if (message?.type === "dial") {
        const number = String(message.number || "").replace(/\D/g, "");
        if (["131114", "1300224636", "139276", "000"].includes(number)) {
          window.location.href = `tel:${number}`;
        }
      }
    };
    window.addEventListener("message", receiveBridge);
    return () => window.removeEventListener("message", receiveBridge);
  }, [apiBase, previewToken]);

  const saveSettings = () => {
    try {
      const nextUrl = cleanApiBase(serverUrlDraft);
      const nextToken = tokenDraft.trim();
      if (!nextToken) throw new Error("Paste the pairing token printed by the local preview server.");
      window.localStorage.setItem(API_BASE_KEY, nextUrl);
      window.localStorage.setItem(PREVIEW_TOKEN_KEY, nextToken);
      setApiBase(nextUrl);
      setPreviewToken(nextToken);
      setSettingsOpen(false);
    } catch (error) {
      window.alert(error instanceof Error ? error.message : "The preview settings could not be saved.");
    }
  };

  if (!ready) return <View style={styles.fill} />;
  return (
    <View style={styles.fill}>
      <iframe
        key={`${apiBase}:${previewToken}`}
        ref={iframeRef}
        allow="geolocation 'none'; microphone 'none'; camera 'none'"
        referrerPolicy="no-referrer"
        srcDoc={html}
        title="Solaceo Liquid Glass"
        style={iframeStyle}
      />
      <Modal
        animationType="fade"
        transparent
        visible={settingsOpen}
        onRequestClose={() => setSettingsOpen(false)}
      >
        <KeyboardAvoidingView behavior={Platform.OS === "ios" ? "padding" : undefined} style={styles.modalBackdrop}>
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
              <Text style={styles.note}>The token is stored in this browser and sent only to the local server.</Text>
              <Pressable onPress={saveSettings} style={styles.primaryButton}>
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
