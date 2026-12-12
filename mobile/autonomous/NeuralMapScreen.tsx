import React, { useState } from "react";
import { Pressable, SafeAreaView, StatusBar, StyleSheet, Text, View } from "react-native";

import NeuralMapView from "./NeuralMapView";

export default function NeuralMapScreen() {
  const [reloadKey, setReloadKey] = useState(0);
  return (
    <SafeAreaView style={styles.safe}>
      <StatusBar barStyle="light-content" />
      <View style={styles.header}>
        <View style={{ flex: 1 }}>
          <Text style={styles.brand}>Neural map</Text>
          <Text style={styles.sub}>Each region is one part of Solaceo Autonomous. Tap one to inspect it.</Text>
        </View>
        <Pressable onPress={() => setReloadKey((n) => n + 1)} style={styles.reload} accessibilityRole="button" accessibilityLabel="Reload neural map">
          <Text style={styles.reloadText}>Reload</Text>
        </Pressable>
      </View>
      <View style={styles.map}>
        <NeuralMapView reloadKey={reloadKey} />
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: "#030714" },
  header: { flexDirection: "row", alignItems: "center", gap: 10, paddingHorizontal: 18, paddingTop: 12, paddingBottom: 8 },
  brand: { color: "#eef1f6", fontSize: 17, fontWeight: "700" },
  sub: { color: "#7f8aa3", fontSize: 12, marginTop: 2 },
  reload: { borderWidth: 1, borderColor: "#18233d", borderRadius: 999, paddingHorizontal: 12, paddingVertical: 6 },
  reloadText: { color: "#c9d1e0", fontSize: 12, fontWeight: "600" },
  map: { flex: 1 },
});
