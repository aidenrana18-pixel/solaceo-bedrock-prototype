import React, { useState } from "react";
import { ActivityIndicator, Linking, Pressable, StyleSheet, Text, View } from "react-native";
import { WebView } from "react-native-webview";

import { NEURAL_BASE, NEURAL_PAGE_URL } from "./status";

// Native iOS/Android: the live neural page from the Solaceo Autonomous site,
// rendered in a locked-down WebView. Links that leave the site open in Safari.
export default function NeuralMapView({ reloadKey }: { reloadKey: number }) {
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);
  const [localKey, setLocalKey] = useState(0);

  return (
    <View style={styles.fill}>
      <WebView
        key={`${reloadKey}-${localKey}`}
        source={{ uri: NEURAL_PAGE_URL }}
        style={styles.web}
        containerStyle={styles.fill}
        originWhitelist={[`${NEURAL_BASE}*`]}
        onShouldStartLoadWithRequest={(req: { url: string }) => {
          if (req.url.startsWith(NEURAL_BASE) || req.url === "about:blank") return true;
          void Linking.openURL(req.url);
          return false;
        }}
        onLoadStart={() => { setLoading(true); setFailed(false); }}
        onLoadEnd={() => setLoading(false)}
        onError={() => { setFailed(true); setLoading(false); }}
        onHttpError={() => { setFailed(true); setLoading(false); }}
        onContentProcessDidTerminate={() => setLocalKey((n) => n + 1)}
        incognito
        javaScriptEnabled
        domStorageEnabled={false}
        allowsBackForwardNavigationGestures={false}
        allowsInlineMediaPlayback={false}
        mediaPlaybackRequiresUserAction
        setSupportMultipleWindows={false}
        bounces={false}
        overScrollMode="never"
        automaticallyAdjustContentInsets={false}
        contentInsetAdjustmentBehavior="never"
      />
      {loading && !failed ? (
        <View style={styles.overlay} pointerEvents="none">
          <ActivityIndicator color="#4fd1c5" />
          <Text style={styles.overlayText}>Waking the neural map…</Text>
        </View>
      ) : null}
      {failed ? (
        <View style={styles.overlay}>
          <Text style={styles.overlayText}>The live neural map could not be reached.</Text>
          <Pressable style={styles.retry} onPress={() => setLocalKey((n) => n + 1)} accessibilityRole="button">
            <Text style={styles.retryText}>Try again</Text>
          </Pressable>
        </View>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  fill: { flex: 1, backgroundColor: "#030714" },
  web: { flex: 1, backgroundColor: "#030714" },
  overlay: {
    ...StyleSheet.absoluteFill,
    alignItems: "center", justifyContent: "center", gap: 12, backgroundColor: "#030714",
  },
  overlayText: { color: "#7f8aa3", fontSize: 13, textAlign: "center", paddingHorizontal: 30 },
  retry: { backgroundColor: "#4fd1c5", borderRadius: 999, paddingHorizontal: 18, paddingVertical: 8 },
  retryText: { color: "#071b1a", fontWeight: "700" },
});
