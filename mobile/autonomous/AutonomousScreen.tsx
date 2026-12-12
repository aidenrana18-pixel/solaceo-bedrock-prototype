import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  AppState, Pressable, RefreshControl, SafeAreaView, ScrollView, StatusBar, StyleSheet, Text, View,
} from "react-native";

import {
  NeuralRegion, NeuralStatus, REFRESH_MS, ago, fetchNeuralStatus, pctText, regionColor,
} from "./status";

type Props = { active: boolean; onOpenMap: () => void };

export default function AutonomousScreen({ active, onOpenMap }: Props) {
  const [status, setStatus] = useState<NeuralStatus | null>(null);
  const [error, setError] = useState("");
  const [refreshing, setRefreshing] = useState(false);
  const [expanded, setExpanded] = useState<string | null>(null);
  const inFlight = useRef<AbortController | null>(null);

  const refresh = useCallback(async () => {
    inFlight.current?.abort();
    const controller = new AbortController();
    inFlight.current = controller;
    try {
      const next = await fetchNeuralStatus(controller.signal);
      setStatus(next);
      setError("");
    } catch (cause) {
      if (controller.signal.aborted) return;
      setError(cause instanceof Error ? cause.message : "Live status unavailable.");
    }
  }, []);

  // Poll only while this tab is on screen and the app is in the foreground.
  useEffect(() => {
    if (!active) return;
    void refresh();
    const timer = setInterval(() => void refresh(), REFRESH_MS);
    const sub = AppState.addEventListener("change", (state) => {
      if (state === "active") void refresh();
    });
    return () => {
      clearInterval(timer);
      sub.remove();
      inFlight.current?.abort();
    };
  }, [active, refresh]);

  const onPull = async () => {
    setRefreshing(true);
    await refresh();
    setRefreshing(false);
  };

  const stale = Boolean(error) && Boolean(status);

  return (
    <SafeAreaView style={styles.safe}>
      <StatusBar barStyle="light-content" />
      <View style={styles.header}>
        <View style={[styles.pulse, (stale || !status) && styles.pulseStale]} />
        <View style={{ flex: 1 }}>
          <Text style={styles.brand}>Solaceo Autonomous</Text>
          <Text style={styles.sub}>Live research state</Text>
        </View>
        <Pressable onPress={onOpenMap} style={styles.mapButton} accessibilityRole="button">
          <Text style={styles.mapButtonText}>Neural map</Text>
        </Pressable>
      </View>

      <ScrollView
        contentContainerStyle={styles.body}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onPull} tintColor="#4fd1c5" />}
      >
        {error ? (
          <View style={styles.errorCard}>
            <Text style={styles.errorText}>
              {stale ? `Showing the last reading. ${error}` : error}
            </Text>
          </View>
        ) : null}

        {!status && !error ? <Text style={styles.muted}>Loading live state…</Text> : null}

        {status ? (
          <>
            <View style={styles.overallCard}>
              <Text style={styles.eyebrow}>OVERALL</Text>
              <Text style={styles.overall}>{pctText(status.overall_percent)}</Text>
              <View style={styles.bar}>
                <View
                  style={[
                    styles.barFill,
                    { width: `${status.overall_percent ?? 0}%`, backgroundColor: regionColor(status.overall_percent) },
                  ]}
                />
              </View>
              <View style={styles.statRow}>
                <Stat label="Verified runs" value={String(status.registry.verified_runs)} />
                <Stat
                  label="Registry"
                  value={status.registry.intact ? "Intact" : "Broken"}
                  color={status.registry.intact ? "#4fd1c5" : "#f87171"}
                />
                <Stat label="Last run" value={ago(status.registry.last_run_utc)} />
              </View>
            </View>

            <Text style={styles.sectionTitle}>Regions</Text>
            {status.regions.map((region) => (
              <RegionRow
                key={region.id}
                region={region}
                open={expanded === region.id}
                onPress={() => setExpanded((cur) => (cur === region.id ? null : region.id))}
              />
            ))}

            {status.note ? <Text style={styles.note}>{status.note}</Text> : null}
            <Text style={styles.footer}>
              Page data built {ago(status.generated_utc)}. Pull down to refresh; it also refreshes every minute.
            </Text>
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
  const color = regionColor(region.percent);
  return (
    <Pressable onPress={onPress} style={styles.region} accessibilityRole="button" accessibilityState={{ expanded: open }}>
      <View style={styles.regionTop}>
        <View style={[styles.dot, { backgroundColor: color }]} />
        <Text style={styles.regionName} numberOfLines={1}>{region.label}</Text>
        <Text style={[styles.regionPct, { color }]}>{pctText(region.percent)}</Text>
      </View>
      <View style={styles.bar}>
        <View style={[styles.barFill, { width: `${region.percent ?? 0}%`, backgroundColor: color }]} />
      </View>
      <Text style={styles.regionArea}>{region.area}</Text>
      {open ? (
        <View style={styles.regionDetail}>
          <Text style={styles.regionMeaning}>{region.meaning}</Text>
          {region.detail ? <Text style={styles.regionMeta}>{region.detail}</Text> : null}
          {region.as_of ? <Text style={styles.regionMeta}>As of {ago(region.as_of)}</Text> : null}
        </View>
      ) : null}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: "#030714" },
  header: {
    flexDirection: "row", alignItems: "center", gap: 10,
    paddingHorizontal: 18, paddingTop: 12, paddingBottom: 10,
  },
  pulse: { width: 12, height: 12, borderRadius: 6, backgroundColor: "#4fd1c5" },
  pulseStale: { backgroundColor: "#6b7280" },
  brand: { color: "#eef1f6", fontSize: 17, fontWeight: "700", letterSpacing: 0.4 },
  sub: { color: "#7f8aa3", fontSize: 11, fontWeight: "600", letterSpacing: 1 },
  mapButton: {
    borderWidth: 1, borderColor: "rgba(79,209,197,0.45)", borderRadius: 999,
    paddingHorizontal: 12, paddingVertical: 6,
  },
  mapButtonText: { color: "#4fd1c5", fontSize: 12, fontWeight: "700" },
  body: { padding: 18, paddingTop: 6, paddingBottom: 40 },
  muted: { color: "#7f8aa3", textAlign: "center", marginTop: 40 },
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
  overall: { color: "#eef1f6", fontSize: 44, fontWeight: "700", letterSpacing: -1, marginVertical: 4 },
  bar: { height: 6, borderRadius: 3, backgroundColor: "#18233d", overflow: "hidden", marginVertical: 6 },
  barFill: { height: 6, borderRadius: 3 },
  statRow: { flexDirection: "row", marginTop: 10 },
  stat: { flex: 1 },
  statLabel: { color: "#7f8aa3", fontSize: 11, fontWeight: "600" },
  statValue: { color: "#eef1f6", fontSize: 15, fontWeight: "700", marginTop: 2 },
  sectionTitle: { color: "#7f8aa3", fontSize: 11, fontWeight: "700", letterSpacing: 1.4, marginBottom: 8 },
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
