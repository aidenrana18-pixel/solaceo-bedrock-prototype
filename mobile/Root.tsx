import React, { useState } from "react";
import { StyleSheet, View } from "react-native";

import SolaceoChat from "./App";
import MindScreen from "./autonomous/MindScreen";
import { useNeuralStatus } from "./autonomous/useNeuralStatus";

// One Solaceo: the chat is the app, and Solaceo Autonomous lives inside it as
// Solaceo's mind, opened from the chat header. The chat stays mounted while the
// mind is open, so a conversation in progress is never lost.
export default function Root() {
  const { status, error, refresh } = useNeuralStatus();
  const [mindOpen, setMindOpen] = useState(false);
  const [mindMounted, setMindMounted] = useState(false);

  const openMind = () => {
    setMindMounted(true);
    setMindOpen(true);
  };

  return (
    <View style={styles.root}>
      <View style={[styles.fill, mindOpen && styles.hidden]}>
        <SolaceoChat mindPercent={status?.overall_percent ?? null} onOpenMind={openMind} />
      </View>
      {mindMounted ? (
        <View style={[styles.fill, !mindOpen && styles.hidden]}>
          <MindScreen status={status} error={error} onRefresh={refresh} onClose={() => setMindOpen(false)} />
        </View>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: "#0d0e11" },
  fill: { flex: 1 },
  hidden: { display: "none" },
});
