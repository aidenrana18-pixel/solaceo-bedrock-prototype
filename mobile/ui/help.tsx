import React from "react";
import { Linking, Pressable, Text, View } from "react-native";

import { useAppState } from "./appState";
import { HELP_ELSEWHERE, HELP_LINES, REGIONS, regionStatus } from "./crisis";
import { Body, Btn, Heading, Row, Sheet } from "./kit";
import { FONTS, useTheme } from "./theme";

// "Help now" from solaceo.com.au: real people, one tap away.
export default function HelpScreen({ onClose }: { onClose: () => void }) {
  const { t } = useTheme();
  const { settings, updateSettings } = useAppState();
  const lines = HELP_LINES[settings.region === "US" ? "US" : "AU"];
  return (
    <Sheet title="Talk to a person now" sub="Free, confidential lines. Tap to call." onClose={onClose}>
      <View style={{ gap: 10 }}>
        {lines.map((line) => (
          <Pressable
            key={line.tel}
            onPress={() => void Linking.openURL(`tel:${line.tel}`)}
            accessibilityRole="link"
            accessibilityLabel={`Call ${line.number}, ${line.label}`}
            style={({ pressed }) => ({
              flexDirection: "row", alignItems: "center", gap: 14, padding: 16, borderRadius: 16,
              backgroundColor: pressed ? t.surfaceHover : t.surface, borderWidth: 1, borderColor: t.border,
            })}
          >
            <Text style={{ fontFamily: FONTS.textBold, fontSize: 20, color: t.help, minWidth: 120 }}>{line.number}</Text>
            <Body soft style={{ flex: 1 }}>{line.label}</Body>
            <Text style={{ color: t.muted, fontSize: 18 }}>›</Text>
          </Pressable>
        ))}
      </View>
      <Body muted size={13} style={{ marginTop: 14 }}>{HELP_ELSEWHERE}</Body>
      <Row>
        <Btn title="findahelpline.com" onPress={() => void Linking.openURL("https://findahelpline.com")} />
      </Row>
      <Heading size={18} style={{ marginTop: 28 }}>Crisis resources for</Heading>
      <Row>
        {REGIONS.map((r) => (
          <Btn key={r.code} kind="chip" title={r.name} pressed={settings.region === r.code} onPress={() => updateSettings({ region: r.code })} />
        ))}
      </Row>
      <Body muted size={13} style={{ marginTop: 8 }}>{regionStatus(settings.region)}</Body>
    </Sheet>
  );
}
