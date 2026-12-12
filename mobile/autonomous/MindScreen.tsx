import React, { useState } from "react";
import {
  Pressable, RefreshControl, SafeAreaView, ScrollView, StatusBar, StyleSheet, Text, View,
} from "react-native";

import NeuralMapView from "./NeuralMapView";
import { NeuralRegion, NeuralStatus, ago, pctText, regionColor, regionHue } from "./status";

type Props = {
  status: NeuralStatus | null;
  error: string;
  onRefresh: () => Promise<void>;
  onClose: () => void;
};

// Solaceo's mind: Solaceo Autonomous seen from inside Solaceo AI. The live brain
// sits on top; below it, what each part measures and how far it has come.
export default function MindScreen({ status, error, onRefresh, onClose }: Props) {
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
      <StatusBar barStyle="light-content" />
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
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={pull} tintColor="#4fd1c5" />}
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
              <Text style={styles.eyebrow}>OVERALL</Text>
              <Text style={styles.overall}>{pctText(status.overall_percent)}</Text>
              <View style={styles.bar}>
                <View style={[styles.barFill, { width: `${status.overall_percent ?? 0}%`, backgroundColor: regionColor(status.overall_percent) }]} />
              </View>
              <View style={styles.statRow}>
                <Stat label="Verified runs" value={String(status.registry.verified_runs)} />
                <Stat
                  label="Record"
                  value={status.registry.intact ? "Intact" : "Broken"}
                  color={status.registry.intact ? "#4fd1c5" : "#f87171"}
                />
                <Stat label="Last run" value={ago(status.registry.last_run_utc)} />
              </View>
            </View>

            <Text style={styles.sectionTitle}>REGIONS · TAP ONE OR TAP THE BRAIN</Text>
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
  return (
    <View style={styles.stat}>
      <Text style={styles.statLabel}>{label}</Text>
      <Text style={[styles.statValue, color ? { color } : null]}>{value}</Text>
    </View>
  );
}

function RegionRow({ region, open, onPress }: { region: NeuralRegion; open: boolean; onPress: () => void }) {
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
        <Text style={[styles.regionPct, { color: hue }]}>{pctText(region.percent)}</Text>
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

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: "#030714" },
  flex: { flex: 1 },
  header: { flexDirection: "row", alignItems: "center", paddingHorizontal: 12, paddingTop: 8, paddingBottom: 6 },
  back: { width: 72, paddingVertical: 8 },
  backText: { color: "#4fd1c5", fontSize: 16, fontWeight: "600" },
  titleWrap: { flex: 1, alignItems: "center" },
  title: { color: "#eef1f6", fontSize: 17, fontWeight: "700" },
  liveRow: { flexDirection: "row", alignItems: "center", gap: 6, marginTop: 2 },
  pulse: { width: 7, height: 7, borderRadius: 4, backgroundColor: "#4fd1c5" },
  pulseStale: { backgroundColor: "#6b7280" },
  live: { color: "#7f8aa3", fontSize: 11, fontWeight: "600", letterSpacing: 0.6 },
  brain: { height: "42%", minHeight: 260, borderBottomWidth: StyleSheet.hairlineWidth, borderColor: "#18233d" },
  caption: {
    position: "absolute", left: 14, bottom: 12, right: 14,
    flexDirection: "row", alignItems: "baseline", gap: 8,
  },
  captionPct: { fontSize: 22, fontWeight: "800" },
  captionLabel: { color: "#c9d1e0", fontSize: 13, fontWeight: "600", flex: 1 },
  body: { padding: 16, paddingBottom: 40 },
  vision: { color: "#9aa6bf", fontSize: 13, lineHeight: 19, marginBottom: 14 },
  errorCard: {
    backgroundColor: "rgba(248,113,113,0.1)", borderColor: "rgba(248,113,113,0.35)",
    borderWidth: 1, borderRadius: 12, padding: 12, marginBottom: 12,
  },
  errorText: { color: "#fca5a5", fontSize: 13 },
  overallCard: {
    backgroundColor: "#0b1224", borderColor: "#18233d", borderWidth: 1,
    borderRadius: 16, padding: 16, marginBottom: 18,
  },
  eyebrow: { color: "#7f8aa3", fontSize: 11, fontWeight: "700", letterSpacing: 1.4 },
  overall: { color: "#eef1f6", fontSize: 40, fontWeight: "700", letterSpacing: -1, marginVertical: 2 },
  bar: { height: 6, borderRadius: 3, backgroundColor: "#18233d", overflow: "hidden", marginVertical: 6 },
  barFill: { height: 6, borderRadius: 3 },
  statRow: { flexDirection: "row", marginTop: 10 },
  stat: { flex: 1 },
  statLabel: { color: "#7f8aa3", fontSize: 11, fontWeight: "600" },
  statValue: { color: "#eef1f6", fontSize: 15, fontWeight: "700", marginTop: 2 },
  sectionTitle: { color: "#7f8aa3", fontSize: 11, fontWeight: "700", letterSpacing: 1.2, marginBottom: 8 },
  region: {
    backgroundColor: "#0b1224", borderColor: "#18233d", borderWidth: 1,
    borderRadius: 12, padding: 12, marginBottom: 8,
  },
  regionTop: { flexDirection: "row", alignItems: "center", gap: 8 },
  dot: { width: 8, height: 8, borderRadius: 4 },
  regionName: { color: "#eef1f6", fontSize: 14, fontWeight: "600", flex: 1 },
  regionPct: { fontSize: 14, fontWeight: "700" },
  regionArea: { color: "#7f8aa3", fontSize: 11 },
  regionDetail: { marginTop: 8, gap: 4 },
  regionMeaning: { color: "#c9d1e0", fontSize: 13, lineHeight: 18 },
  regionMeta: { color: "#7f8aa3", fontSize: 12 },
  note: { color: "#7f8aa3", fontSize: 12, lineHeight: 17, marginTop: 10 },
  footer: { color: "#4b5262", fontSize: 11, marginTop: 14, textAlign: "center" },
});
