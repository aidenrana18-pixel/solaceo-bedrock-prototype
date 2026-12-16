import React, { useEffect, useRef, useState } from "react";
import { ActivityIndicator, Linking, Pressable, StyleSheet, Text, View } from "react-native";
import { WebView } from "react-native-webview";

import { NEURAL_BASE, NEURAL_PAGE_URL } from "./status";

// react-native-webview's published types do not accept a ref under React 19's types.
const BrainWebView = WebView as unknown as React.ComponentType<any>;

type Props = {
  reloadKey: number;
  selectedId: string | null;
  onSelect: (id: string) => void;
};

// Inside the app the brain is shown on its own: the page's text panels are hidden
// because the native Mind screen shows the same numbers. Tapping a region in the
// brain tells the app which one; choosing one in the app selects it in the brain.
const BRAIN_ONLY = `
(function () {
  var style = document.createElement('style');
  style.textContent = '.shell{display:none!important} body{overscroll-behavior:none}';
  (document.head || document.documentElement).appendChild(style);
  var last = null;
  function report() {
    var row = document.querySelector('#list .row.active');
    var id = row && row.dataset ? row.dataset.id : null;
    if (id && id !== last) {
      last = id;
      window.ReactNativeWebView.postMessage(JSON.stringify({ type: 'select', id: id }));
    }
  }
  function watch() {
    var list = document.getElementById('list');
    if (!list) return setTimeout(watch, 200);
    new MutationObserver(report).observe(list, { subtree: true, attributes: true, childList: true, attributeFilter: ['class'] });
    report();
  }
  watch();
  window.__solaceoSelect = function (id) {
    last = id;
    var rows = document.querySelectorAll('#list .row');
    for (var i = 0; i < rows.length; i++) if (rows[i].dataset.id === id) { rows[i].click(); break; }
  };
})();
true;
`;

export default function NeuralMapView({ reloadKey, selectedId, onSelect }: Props) {
  const ref = useRef<any>(null);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);
  const [localKey, setLocalKey] = useState(0);
  const lastFromBrain = useRef<string | null>(null);

  useEffect(() => {
    if (!selectedId || selectedId === lastFromBrain.current) return;
    ref.current?.injectJavaScript(`window.__solaceoSelect && window.__solaceoSelect(${JSON.stringify(selectedId)}); true;`);
  }, [selectedId]);

  return (
    <View style={styles.fill}>
      <BrainWebView
        key={`${reloadKey}-${localKey}`}
        ref={ref}
        source={{ uri: NEURAL_PAGE_URL }}
        style={styles.web}
        containerStyle={styles.fill}
        originWhitelist={[`${NEURAL_BASE}*`]}
        onShouldStartLoadWithRequest={(req: { url: string }) => {
          if (req.url.startsWith(NEURAL_BASE) || req.url === "about:blank") return true;
          void Linking.openURL(req.url);
          return false;
        }}
        injectedJavaScript={BRAIN_ONLY}
        onMessage={(event: { nativeEvent: { data: string } }) => {
          try {
            const msg = JSON.parse(event.nativeEvent.data);
            if (msg?.type === "select" && typeof msg.id === "string") {
              lastFromBrain.current = msg.id;
              onSelect(msg.id);
            }
          } catch {
            // ignore anything that is not ours
          }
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
        scrollEnabled={false}
        bounces={false}
        overScrollMode="never"
        automaticallyAdjustContentInsets={false}
        contentInsetAdjustmentBehavior="never"
      />
      {loading && !failed ? (
        <View style={styles.overlay} pointerEvents="none">
          <ActivityIndicator color="#4fd1c5" />
          <Text style={styles.overlayText}>Waking Solaceo's mind…</Text>
        </View>
      ) : null}
      {failed ? (
        <View style={styles.overlay}>
          <Text style={styles.overlayText}>The live brain could not be reached.</Text>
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
