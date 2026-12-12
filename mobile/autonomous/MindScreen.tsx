import React, { useMemo, useState } from "react";
import {
  Pressable, RefreshControl, SafeAreaView, ScrollView, StatusBar, StyleSheet, Text, View,
} from "react-native";

import NeuralMapView from "./NeuralMapView";
import { NeuralRegion, NeuralStatus, ago, pctText, regionHue } from "./status";
import { FONTS, Palette, useTheme } from "../ui/theme";

type Props = {
  status: NeuralStatus | null;
  error: string;
  onRefresh: () => Promise<void>;
  onClose: () => void;
};

// Solaceo's mind: Solaceo Autonomous seen from inside Solaceo AI. The live brain
// sits on top; below it, what each part measures and how far it has come.
export default function MindScreen({ status, error, onRefresh, onClose }: Props) {
  const { t } = useTheme();
  const styles = useMemo(() => makeStyles(t), [t]);
  const [selected, setSelected] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [refreshing, setRefreshing] = useState(false);

  const pull = async () => {
    setRefreshing(true);
    setReloadKey((n) => n + 1);
    await onRefresh();
    setRefreshing(false);
  };

  const stale = Boolean(error) && Boolean(status);
  const regions = status?.regions ?? [];
  const current = regions.find((r) => r.id === selected) ?? null;

  return (
    <SafeAreaView style={styles.safe}>
      <StatusBar barStyle={t.mode === "dark" ? "light-content" : "dark-content"} />
      <View style={styles.header}>
        <Pressable onPress={onClose} style={styles.back} accessibilityRole="button" accessibilityLabel="Back to chat">
          <Text style={styles.backText}>‹ Chat</Text>
        </Pressable>
        <View style={styles.titleWrap}>
          <Text style={styles.title}>Solaceo's mind</Text>
          <View style={styles.liveRow}>
            <View style={[styles.pulse, (stale || !status) && styles.pulseStale]} />
            <Text style={styles.live}>{status ? `Live · ${pctText(status.overall_percent)}` : "Connecting…"}</Text>
          </View>
        </View>
        <View style={styles.back} />
      </View>

      <View style={styles.brain}>
        <NeuralMapView reloadKey={reloadKey} selectedId={selected} onSelect={setSelected} />
        {current ? (
          <View style={styles.caption} pointerEvents="none">
            <Text style={[styles.captionPct, { color: regionHue(current) }]}>{pctText(current.percent)}</Text>
            <Text style={styles.captionLabel} numberOfLines={1}>{current.label} · {current.area}</Text>
          </View>
        ) : null}
      </View>

      <ScrollView
        style={styles.flex}
        contentContainerStyle={styles.body}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={pull} tintColor={t.accent} />}
      >
        <Text style={styles.vision}>
          Solaceo Autonomous is the part of Solaceo that studies Solaceo AI and works on making it better: safer
          routing, kinder replies, better memory. It tests every idea on held-back cases, and nothing reaches your
          chat until a person approves it.
        </Text>

        {error ? (
          <View style={styles.errorCard}>
            <Text style={styles.errorText}>{stale ? `Showing the last reading. ${error}` : error}</Text>
          </View>
        ) : null}

        {status ? (
          <>
            <View style={styles.overallCard}>
              <Text style={styles.eyebrow}>Overall</Text>
              <Text style={styles.overall}>{pctText(status.overall_percent)}</Text>
              <View style={styles.bar}>
                <View style={[styles.barFill, { width: `${status.overall_percent ?? 0}%`, backgroundColor: t.accent }]} />
              </View>
              <View style={styles.statRow}>
                <Stat label="Verified runs" value={String(status.registry.verified_runs)} />
                <Stat
                  label="Record"
                  value={status.registry.intact ? "Intact" : "Broken"}
                  color={status.registry.intact ? t.accent : t.danger}
                />
                <Stat label="Last run" value={ago(status.registry.last_run_utc)} />
              </View>
            </View>

            <Text style={styles.sectionTitle}>Regions · tap one, or tap the brain</Text>
            {regions.map((region) => (
              <RegionRow
                key={region.id}
                region={region}
                open={selected === region.id}
                onPress={() => setSelected((cur) => (cur === region.id ? null : region.id))}
              />
            ))}
            {status.note ? <Text style={styles.note}>{status.note}</Text> : null}
            <Text style={styles.footer}>Updated {ago(status.generated_utc)}. Pull down to refresh.</Text>
          </>
        ) : null}
      </ScrollView>
    </SafeAreaView>
  );
}

function Stat({ label, value, color }: { label: string; value: string; color?: string }) {
  const { t } = useTheme();
  const styles = useMemo(() => makeStyles(t), [t]);
  return (
    <View style={styles.stat}>
      <Text style={styles.statLabel}>{label}</Text>
      <Text style={[styles.statValue, color ? { color } : null]}>{value}</Text>
    </View>
  );
}

function RegionRow({ region, open, onPress }: { region: NeuralRegion; open: boolean; onPress: () => void }) {
  const { t } = useTheme();
  const styles = useMemo(() => makeStyles(t), [t]);
  const hue = regionHue(region);
  return (
    <Pressable
      onPress={onPress}
      style={[styles.region, open && { borderColor: hue }]}
      accessibilityRole="button"
      accessibilityState={{ expanded: open }}
    >
      <View style={styles.regionTop}>
        <View style={[styles.dot, { backgroundColor: hue }]} />
        <Text style={styles.regionName} numberOfLines={1}>{region.label}</Text>
        <Text style={[styles.regionPct, { color: t.mode === "dark" ? hue : t.ink }]}>{pctText(region.percent)}</Text>
      </View>
      <View style={styles.bar}>
        <View style={[styles.barFill, { width: `${region.percent ?? 0}%`, backgroundColor: hue }]} />
      </View>
      <Text style={styles.regionArea}>{region.area}</Text>
      {open ? (
        <View style={styles.regionDetail}>
          <Text style={styles.regionMeaning}>{region.meaning}</Text>
          {region.detail ? <Text style={styles.regionMeta}>{region.detail}</Text> : null}
          {region.as_of ? <Text style={styles.regionMeta}>Evidence from {ago(region.as_of)}</Text> : null}
        </View>
      ) : null}
    </Pressable>
  );
}

function makeStyles(t: Palette) {
  return StyleSheet.create({
    safe: { flex: 1, backgroundColor: t.bg },
    flex: { flex: 1 },
    header: { flexDirection: "row", alignItems: "center", paddingHorizontal: 12, paddingTop: 8, paddingBottom: 8 },
    back: { width: 72, paddingVertical: 8 },
    backText: { color: t.accent, fontSize: 16, fontFamily: FONTS.textSemi },
    titleWrap: { flex: 1, alignItems: "center" },
    title: { color: t.ink, fontSize: 21, fontFamily: FONTS.displayMedium },
    liveRow: { flexDirection: "row", alignItems: "center", gap: 6, marginTop: 2 },
    pulse: { width: 7, height: 7, borderRadius: 4, backgroundColor: t.accent },
    pulseStale: { backgroundColor: t.muted },
    live: { color: t.muted, fontSize: 12, fontFamily: FONTS.textMedium },
    brain: { height: "42%", minHeight: 260, marginHorizontal: 12, borderRadius: 22, overflow: "hidden", backgroundColor: "#030714" },
    caption: {
      position: "absolute", left: 14, bottom: 12, right: 14,
      flexDirection: "row", alignItems: "baseline", gap: 8,
    },
    captionPct: { fontSize: 22, fontFamily: FONTS.textBold },
    captionLabel: { color: "#e6edf7", fontSize: 13, fontFamily: FONTS.textSemi, flex: 1 },
    body: { padding: 16, paddingBottom: 40 },
    vision: { color: t.inkSoft, fontSize: 15, lineHeight: 22, marginBottom: 14, fontFamily: FONTS.display },
    errorCard: { backgroundColor: t.dangerBg, borderRadius: 12, padding: 12, marginBottom: 12 },
    errorText: { color: t.danger, fontSize: 13, fontFamily: FONTS.text },
    overallCard: { backgroundColor: t.surface, borderColor: t.border, borderWidth: 1, borderRadius: 18, padding: 16, marginBottom: 18 },
    eyebrow: { color: t.muted, fontSize: 12, fontFamily: FONTS.textSemi },
    overall: { color: t.ink, fontSize: 42, fontFamily: FONTS.display, letterSpacing: -1, marginVertical: 2 },
    bar: { height: 6, borderRadius: 3, backgroundColor: t.border, overflow: "hidden", marginVertical: 6 },
    barFill: { height: 6, borderRadius: 3 },
    statRow: { flexDirection: "row", marginTop: 10 },
    stat: { flex: 1 },
    statLabel: { color: t.muted, fontSize: 12, fontFamily: FONTS.textMedium },
    statValue: { color: t.ink, fontSize: 16, fontFamily: FONTS.textBold, marginTop: 2 },
    sectionTitle: { color: t.muted, fontSize: 12, fontFamily: FONTS.textSemi, marginBottom: 8 },
    region: { backgroundColor: t.surface, borderColor: t.border, borderWidth: 1, borderRadius: 14, padding: 12, marginBottom: 8 },
    regionTop: { flexDirection: "row", alignItems: "center", gap: 8 },
    dot: { width: 8, height: 8, borderRadius: 4 },
    regionName: { color: t.ink, fontSize: 15, fontFamily: FONTS.textSemi, flex: 1 },
    regionPct: { fontSize: 15, fontFamily: FONTS.textBold },
    regionArea: { color: t.muted, fontSize: 12, fontFamily: FONTS.text },
    regionDetail: { marginTop: 8, gap: 4 },
    regionMeaning: { color: t.inkSoft, fontSize: 14, lineHeight: 20, fontFamily: FONTS.text },
    regionMeta: { color: t.muted, fontSize: 12, fontFamily: FONTS.text },
    note: { color: t.muted, fontSize: 12, lineHeight: 17, marginTop: 10, fontFamily: FONTS.text },
    footer: { color: t.muted, fontSize: 11, marginTop: 14, textAlign: "center", fontFamily: FONTS.text },
  });
}
