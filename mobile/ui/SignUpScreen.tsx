import React, { useState } from "react";
import {
  KeyboardAvoidingView, Platform, Pressable, SafeAreaView, ScrollView, StyleSheet, Text, TextInput,
  useWindowDimensions, View,
} from "react-native";

import { hapticSelection } from "./haptics";
import { FONTS, Palette, useTheme } from "./theme";

// Account sign-up, laid out as a centred card over the app: a sidebar on the
// left (wide screens only), Log in / Sign up pills top right, and a modal
// with four provider buttons, an OR divider, an email field and Continue.
// This is UI only: no provider SDK, network call or credential is wired yet.

export type SignUpChoice = "google" | "apple" | "phone" | "qr" | "email";

export type SignUpScreenProps = {
  onClose: () => void;
  onChoose: (choice: SignUpChoice, email?: string) => void;
};

const WIDE = 820;
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export default function SignUpScreen({ onClose, onChoose }: SignUpScreenProps) {
  const { t } = useTheme();
  const { width } = useWindowDimensions();
  const wide = width >= WIDE;
  const [mode, setMode] = useState<"signup" | "login">("signup");
  const [email, setEmail] = useState("");
  const [error, setError] = useState<string | null>(null);

  const choose = (c: SignUpChoice) => {
    hapticSelection();
    onChoose(c);
  };
  const submitEmail = () => {
    const v = email.trim();
    if (!EMAIL_RE.test(v)) {
      setError("Enter an email address like name@example.com.");
      return;
    }
    setError(null);
    hapticSelection();
    onChoose("email", v);
  };

  const s = makeStyles(t);
  const title = mode === "signup" ? "Create your Solaceo account" : "Welcome back to Solaceo";

  return (
    <View style={[StyleSheet.absoluteFill, s.root]}>
      {wide ? <Sidebar t={t} onLogin={() => setMode("login")} /> : null}

      <View style={s.main}>
        <SafeAreaView style={s.topRightWrap} pointerEvents="box-none">
          <View style={s.topRight}>
            <Pill t={t} label="Log in" solid={mode === "login"} onPress={() => { hapticSelection(); setMode("login"); }} />
            <Pill t={t} label="Sign up for free" solid={mode === "signup"} onPress={() => { hapticSelection(); setMode("signup"); }} />
          </View>
        </SafeAreaView>

        <View style={s.scrim} />

        <KeyboardAvoidingView behavior={Platform.OS === "ios" ? "padding" : undefined} style={s.center}>
          <ScrollView contentContainerStyle={s.scroll} keyboardShouldPersistTaps="handled">
            <View style={s.card} accessibilityViewIsModal>
              <Pressable onPress={onClose} hitSlop={12} style={s.close} accessibilityRole="button" accessibilityLabel="Close">
                <Text style={s.closeText}>✕</Text>
              </Pressable>

              <Text accessibilityRole="header" style={s.title}>{title}</Text>
              <Text style={s.subtitle}>
                Keep your conversations, journal and calming tools in one calm place, on any device.
              </Text>

              <View style={s.stack}>
                <Provider t={t} label="Continue with Google" icon={<GoogleIcon />} onPress={() => choose("google")} />
                <Provider t={t} label="Continue with Apple" icon={<AppleIcon t={t} />} onPress={() => choose("apple")} />
                <Provider t={t} label="Continue with phone" icon={<PhoneIcon t={t} />} onPress={() => choose("phone")} />
                <Provider t={t} label="Continue with QR code" icon={<QrIcon t={t} />} onPress={() => choose("qr")} />
              </View>

              <View style={s.orRow}>
                <View style={s.orLine} />
                <Text style={s.orText}>OR</Text>
                <View style={s.orLine} />
              </View>

              <TextInput
                value={email}
                onChangeText={(v) => { setEmail(v); if (error) setError(null); }}
                onSubmitEditing={submitEmail}
                placeholder="Email address"
                placeholderTextColor={t.muted}
                autoCapitalize="none"
                autoCorrect={false}
                autoComplete="email"
                keyboardType="email-address"
                textContentType="emailAddress"
                returnKeyType="go"
                accessibilityLabel="Email address"
                style={[s.input, error ? { borderColor: t.danger } : null]}
              />
              {error ? <Text style={s.error}>{error}</Text> : null}

              <Pressable
                onPress={submitEmail}
                accessibilityRole="button"
                style={({ pressed }) => [s.continue, pressed && { opacity: 0.85 }]}
              >
                <Text style={s.continueText}>Continue</Text>
              </Pressable>
            </View>
          </ScrollView>
        </KeyboardAvoidingView>

        <Text style={s.footer}>
          Solaceo is AI and can make mistakes. It is not a crisis service. By continuing you agree to Solaceo's Terms and Privacy Policy.
        </Text>
      </View>
    </View>
  );
}

function Sidebar({ t, onLogin }: { t: Palette; onLogin: () => void }) {
  const s = makeStyles(t);
  const items: [string, string][] = [
    ["✎", "New chat"], ["◌", "Calming tools"], ["❀", "Your space"],
    ["✺", "Solaceo's mind"], ["☎", "Help now"], ["⚙", "Settings"],
  ];
  return (
    <SafeAreaView style={s.sidebar}>
      <View style={s.brandRow}>
        <Text style={s.brand}>Solaceo</Text>
        <View style={s.panelIcon}><View style={s.panelIconBar} /></View>
      </View>
      {items.map(([g, label]) => (
        <View key={label} style={s.navItem}>
          <Text style={s.navGlyph}>{g}</Text>
          <Text style={s.navLabel}>{label}</Text>
        </View>
      ))}
      <View style={{ flex: 1 }} />
      <View style={s.promo}>
        <Text style={s.promoTitle}>A space that remembers what helps you</Text>
        <Text style={s.promoBody}>Log in to keep your chats, mood check-ins and journal across devices.</Text>
        <Pressable onPress={() => { hapticSelection(); onLogin(); }} style={s.promoBtn} accessibilityRole="button">
          <Text style={s.promoBtnText}>Log in</Text>
        </Pressable>
      </View>
    </SafeAreaView>
  );
}

function Pill({ t, label, solid, onPress }: { t: Palette; label: string; solid: boolean; onPress: () => void }) {
  return (
    <Pressable
      onPress={onPress}
      accessibilityRole="button"
      style={({ pressed }) => [{
        height: 38, paddingHorizontal: 16, borderRadius: 999, borderWidth: 1, alignItems: "center", justifyContent: "center",
        backgroundColor: solid ? t.accent : t.surfaceSolid, borderColor: solid ? t.accent : t.borderStrong,
        opacity: pressed ? 0.85 : 1,
      }]}
    >
      <Text style={{ fontFamily: FONTS.textMedium, fontSize: 14, color: solid ? t.accentInk : t.ink }}>{label}</Text>
    </Pressable>
  );
}

function Provider({ t, label, icon, onPress }: { t: Palette; label: string; icon: React.ReactNode; onPress: () => void }) {
  return (
    <Pressable
      onPress={onPress}
      accessibilityRole="button"
      accessibilityLabel={label}
      style={({ pressed }) => [{
        height: 52, borderRadius: 999, borderWidth: 1, borderColor: t.borderStrong,
        backgroundColor: pressed ? t.surfaceHover : t.surfaceSolid,
        flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 10,
      }]}
    >
      <View style={{ width: 20, height: 20, alignItems: "center", justifyContent: "center" }}>{icon}</View>
      <Text style={{ fontFamily: FONTS.textMedium, fontSize: 16, color: t.ink }}>{label}</Text>
    </Pressable>
  );
}

// Small drawn icons, so the screen needs no icon font or SVG dependency.
function GoogleIcon() {
  return <Text style={{ fontFamily: FONTS.textSemi, fontSize: 17, color: "#4285F4" }}>G</Text>;
}

function AppleIcon({ t }: { t: Palette }) {
  // U+F8FF is the Apple mark on iOS; other platforms lack it, so draw a small apple.
  if (Platform.OS === "ios") return <Text style={{ fontSize: 17, color: t.ink, marginTop: -2 }}>{"\uF8FF"}</Text>;
  return (
    <View style={{ width: 16, height: 18, alignItems: "center" }}>
      <View style={{ width: 5, height: 4, borderTopLeftRadius: 5, borderBottomRightRadius: 5, backgroundColor: t.ink, marginLeft: 4 }} />
      <View style={{ flexDirection: "row", marginTop: 1 }}>
        <View style={{ width: 9, height: 13, borderRadius: 5, backgroundColor: t.ink, marginRight: -3 }} />
        <View style={{ width: 9, height: 13, borderRadius: 5, backgroundColor: t.ink }} />
      </View>
    </View>
  );
}

function PhoneIcon({ t }: { t: Palette }) {
  return (
    <View style={{ width: 11, height: 17, borderRadius: 3, borderWidth: 1.6, borderColor: t.ink, alignItems: "center", justifyContent: "flex-end", paddingBottom: 1.5 }}>
      <View style={{ width: 3, height: 1.6, borderRadius: 1, backgroundColor: t.ink }} />
    </View>
  );
}

function QrIcon({ t }: { t: Palette }) {
  const sq = { width: 7, height: 7, borderWidth: 1.6, borderColor: t.ink, borderRadius: 1 };
  return (
    <View style={{ width: 17, height: 17, justifyContent: "space-between" }}>
      <View style={{ flexDirection: "row", justifyContent: "space-between" }}><View style={sq} /><View style={sq} /></View>
      <View style={{ flexDirection: "row", justifyContent: "space-between" }}>
        <View style={sq} />
        <View style={{ width: 7, height: 7, flexDirection: "row", flexWrap: "wrap", gap: 1 }}>
          <View style={{ width: 3, height: 3, backgroundColor: t.ink }} />
          <View style={{ width: 3, height: 3 }} />
          <View style={{ width: 3, height: 3 }} />
          <View style={{ width: 3, height: 3, backgroundColor: t.ink }} />
        </View>
      </View>
    </View>
  );
}

function makeStyles(t: Palette) {
  return StyleSheet.create({
    root: { flexDirection: "row", zIndex: 60 },
    main: { flex: 1 },
    scrim: { position: "absolute", top: 0, left: 0, right: 0, bottom: 0, backgroundColor: t.mode === "dark" ? "rgba(0,0,0,0.55)" : "rgba(37,35,32,0.38)" },
    topRightWrap: { position: "absolute", top: 0, right: 0, zIndex: 2 },
    topRight: { flexDirection: "row", gap: 8, padding: 14 },
    center: { flex: 1 },
    scroll: { flexGrow: 1, alignItems: "center", justifyContent: "center", paddingHorizontal: 16, paddingVertical: 72 },
    card: {
      width: "100%", maxWidth: 460, backgroundColor: t.surfaceSolid, borderRadius: 24,
      paddingHorizontal: 28, paddingTop: 34, paddingBottom: 30,
      shadowColor: "#000", shadowOpacity: 0.18, shadowRadius: 30, shadowOffset: { width: 0, height: 12 }, elevation: 12,
    },
    close: { position: "absolute", top: 16, right: 16, width: 30, height: 30, alignItems: "center", justifyContent: "center", zIndex: 1 },
    closeText: { fontSize: 16, color: t.inkSoft },
    title: { fontFamily: FONTS.display, fontSize: 27, lineHeight: 32, color: t.ink, textAlign: "center", letterSpacing: -0.4, paddingHorizontal: 20 },
    subtitle: { fontFamily: FONTS.text, fontSize: 15, lineHeight: 22, color: t.inkSoft, textAlign: "center", marginTop: 10, marginBottom: 26 },
    stack: { gap: 12 },
    orRow: { flexDirection: "row", alignItems: "center", gap: 18, marginVertical: 22 },
    orLine: { flex: 1, height: 1, backgroundColor: t.borderStrong },
    orText: { fontFamily: FONTS.textMedium, fontSize: 12, color: t.muted, letterSpacing: 0.6 },
    input: {
      height: 52, borderRadius: 999, borderWidth: 1, borderColor: t.borderStrong, paddingHorizontal: 20,
      fontFamily: FONTS.text, fontSize: 16, color: t.ink, backgroundColor: t.surfaceSolid,
    },
    error: { fontFamily: FONTS.text, fontSize: 13, color: t.danger, marginTop: 6, marginLeft: 20 },
    continue: { height: 52, borderRadius: 999, backgroundColor: t.accent, alignItems: "center", justifyContent: "center", marginTop: 12 },
    continueText: { fontFamily: FONTS.textSemi, fontSize: 16, color: t.accentInk },
    footer: {
      position: "absolute", left: 16, right: 16, bottom: 12, textAlign: "center",
      fontFamily: FONTS.text, fontSize: 12, lineHeight: 17, color: t.mode === "dark" ? t.inkSoft : "rgba(255,255,255,0.88)",
    },
    sidebar: { width: 260, backgroundColor: t.shell, borderRightWidth: 1, borderRightColor: t.border, paddingHorizontal: 14, paddingBottom: 14 },
    brandRow: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", paddingHorizontal: 6, paddingTop: 18, paddingBottom: 18 },
    brand: { fontFamily: FONTS.display, fontSize: 24, color: t.ink, letterSpacing: -0.3 },
    panelIcon: { width: 20, height: 16, borderRadius: 4, borderWidth: 1.5, borderColor: t.inkSoft, paddingLeft: 4 },
    panelIconBar: { width: 1.5, height: "100%", backgroundColor: t.inkSoft },
    navItem: { flexDirection: "row", alignItems: "center", gap: 12, paddingHorizontal: 8, paddingVertical: 10, borderRadius: 10 },
    navGlyph: { width: 20, textAlign: "center", fontSize: 15, color: t.inkSoft },
    navLabel: { fontFamily: FONTS.text, fontSize: 15, color: t.ink },
    promo: { borderTopWidth: 1, borderTopColor: t.border, paddingTop: 18, paddingHorizontal: 6 },
    promoTitle: { fontFamily: FONTS.display, fontSize: 19, lineHeight: 24, color: t.ink },
    promoBody: { fontFamily: FONTS.text, fontSize: 13, lineHeight: 19, color: t.inkSoft, marginTop: 8, marginBottom: 14 },
    promoBtn: { height: 44, borderRadius: 999, backgroundColor: t.surfaceHover, borderWidth: 1, borderColor: t.border, alignItems: "center", justifyContent: "center" },
    promoBtnText: { fontFamily: FONTS.textMedium, fontSize: 15, color: t.ink },
  });
}
