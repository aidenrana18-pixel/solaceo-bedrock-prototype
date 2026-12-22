import React from "react";
import {
  KeyboardAvoidingView, Platform, Pressable, SafeAreaView, ScrollView, StatusBar, StyleProp, Text, TextInput,
  TextInputProps, TextStyle, View, ViewStyle,
} from "react-native";

import { FONTS, useTheme } from "./theme";

// Small building blocks in the solaceo.com.au style.

export function Heading({ children, size = 26, style }: { children: React.ReactNode; size?: number; style?: StyleProp<TextStyle> }) {
  const { t } = useTheme();
  return (
    <Text accessibilityRole="header" style={[{ fontFamily: FONTS.display, fontSize: size, lineHeight: Math.round(size * 1.12), color: t.ink, letterSpacing: -0.4 }, style]}>
      {children}
    </Text>
  );
}

export function Body({ children, soft, muted, size = 15, style }: { children: React.ReactNode; soft?: boolean; muted?: boolean; size?: number; style?: StyleProp<TextStyle> }) {
  const { t } = useTheme();
  return (
    <Text style={[{ fontFamily: FONTS.text, fontSize: size, lineHeight: Math.round(size * 1.5), color: muted ? t.muted : soft ? t.inkSoft : t.ink }, style]}>
      {children}
    </Text>
  );
}

export function Label({ children, style }: { children: React.ReactNode; style?: StyleProp<TextStyle> }) {
  const { t } = useTheme();
  return <Text style={[{ fontFamily: FONTS.textSemi, fontSize: 12, color: t.muted, marginTop: 10, marginBottom: 6 }, style]}>{children}</Text>;
}

type BtnKind = "primary" | "butter" | "ghost" | "chip" | "danger";

export function Btn({
  title, onPress, kind = "ghost", pressed, disabled, style, accessibilityLabel,
}: {
  title: string; onPress: () => void; kind?: BtnKind; pressed?: boolean; disabled?: boolean;
  style?: StyleProp<ViewStyle>; accessibilityLabel?: string;
}) {
  const { t } = useTheme();
  const look: Record<BtnKind, { bg: string; fg: string; border: string; radius: number; pad: number }> = {
    primary: { bg: t.accent, fg: t.accentInk, border: t.accent, radius: 12, pad: 11 },
    butter: { bg: t.butter, fg: t.butterInk, border: t.butter, radius: 14, pad: 12 },
    ghost: { bg: t.surface, fg: t.ink, border: t.border, radius: 12, pad: 10 },
    chip: { bg: pressed ? t.accentGlow : t.surface, fg: pressed ? t.accent : t.inkSoft, border: pressed ? t.accent : t.border, radius: 999, pad: 8 },
    danger: { bg: t.dangerBg, fg: t.danger, border: t.dangerBg, radius: 12, pad: 10 },
  };
  const l = look[kind];
  return (
    <Pressable
      onPress={onPress}
      disabled={disabled}
      accessibilityRole="button"
      accessibilityLabel={accessibilityLabel || title}
      accessibilityState={{ disabled: Boolean(disabled), selected: pressed }}
      style={({ pressed: down }) => [{
        backgroundColor: l.bg, borderColor: l.border, borderWidth: 1, borderRadius: l.radius,
        paddingVertical: l.pad, paddingHorizontal: kind === "chip" ? 14 : 16, alignItems: "center", justifyContent: "center",
        opacity: disabled ? 0.45 : down ? 0.85 : 1, transform: [{ scale: down ? 0.98 : 1 }],
      }, style]}
    >
      <Text style={{ color: l.fg, fontFamily: kind === "chip" ? FONTS.textMedium : FONTS.textSemi, fontSize: kind === "chip" ? 13 : 15 }}>{title}</Text>
    </Pressable>
  );
}

export function Row({ children, style }: { children: React.ReactNode; style?: StyleProp<ViewStyle> }) {
  return <View style={[{ flexDirection: "row", flexWrap: "wrap", gap: 8, marginTop: 12 }, style]}>{children}</View>;
}

export function Card({ children, style }: { children: React.ReactNode; style?: StyleProp<ViewStyle> }) {
  const { t } = useTheme();
  return (
    <View style={[{
      backgroundColor: t.surface, borderColor: t.border, borderWidth: 1, borderRadius: 18, padding: 16,
      shadowColor: "#10262b", shadowOpacity: t.mode === "light" ? 0.06 : 0, shadowRadius: 16, shadowOffset: { width: 0, height: 6 },
    }, style]}>
      {children}
    </View>
  );
}

export function Field(props: TextInputProps) {
  const { t } = useTheme();
  return (
    <TextInput
      placeholderTextColor={t.muted}
      {...props}
      style={[{
        backgroundColor: t.surface, color: t.ink, borderColor: t.border, borderWidth: 1, borderRadius: 12,
        paddingHorizontal: 12, paddingVertical: 10, fontFamily: FONTS.text, fontSize: 15, marginTop: 8,
        textAlignVertical: props.multiline ? "top" : "center", minHeight: props.multiline ? 96 : undefined,
      }, props.style]}
    />
  );
}

export function Alert({ children }: { children: React.ReactNode }) {
  const { t } = useTheme();
  return (
    <View accessibilityRole="alert" style={{ backgroundColor: t.dangerBg, borderRadius: 12, padding: 12, marginTop: 10 }}>
      <Text style={{ color: t.danger, fontFamily: FONTS.textMedium, fontSize: 14, lineHeight: 20 }}>{children}</Text>
    </View>
  );
}

export function Dots({ total, at }: { total: number; at: number }) {
  const { t } = useTheme();
  return (
    <View accessibilityLabel={`Step ${at + 1} of ${total}`} style={{ flexDirection: "row", gap: 6, marginBottom: 14 }}>
      {Array.from({ length: total }, (_, i) => (
        <View key={i} style={{ height: 5, flex: 1, borderRadius: 5, backgroundColor: i < at ? t.accent : i === at ? t.glass : t.border }} />
      ))}
    </View>
  );
}

// A full-screen page over the chat, with the same header as the website's tool cards.
export function Sheet({
  title, sub, onClose, children, footer, glyph,
}: { title: string; sub?: string; onClose: () => void; children: React.ReactNode; footer?: React.ReactNode; glyph?: string }) {
  const { t } = useTheme();
  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: t.bg }}>
      <StatusBar barStyle={t.mode === "dark" ? "light-content" : "dark-content"} />
      <View style={{ flexDirection: "row", alignItems: "center", gap: 12, paddingHorizontal: 18, paddingTop: 12, paddingBottom: 12, borderBottomWidth: 1, borderColor: t.border }}>
        {glyph ? (
          <View style={{ width: 40, height: 40, borderRadius: 12, backgroundColor: t.glass, alignItems: "center", justifyContent: "center" }}>
            <Text style={{ fontSize: 18, color: t.mode === "dark" ? t.bg : t.ink }}>{glyph}</Text>
          </View>
        ) : null}
        <View style={{ flex: 1 }}>
          <Heading size={21}>{title}</Heading>
          {sub ? <Body soft size={13}>{sub}</Body> : null}
        </View>
        <Btn title="Close" onPress={onClose} accessibilityLabel={`Close ${title}`} />
      </View>
      <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === "ios" ? "padding" : undefined}>
        <ScrollView contentContainerStyle={{ padding: 18, paddingBottom: 48 }} keyboardShouldPersistTaps="handled">
          {children}
          {footer ? <View style={{ marginTop: 24, borderTopWidth: 1, borderColor: t.border, paddingTop: 12 }}>{footer}</View> : null}
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}
