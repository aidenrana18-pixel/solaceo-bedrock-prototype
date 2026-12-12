import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { View, Text, Pressable, ActivityIndicator, StyleSheet, TextInput } from "react-native";
import * as Speech from "expo-speech";
import { ExpoSpeechRecognitionModule } from "expo-speech-recognition";
import { postChatTurn } from "./config";
import { FONTS, Palette, useTheme } from "./ui/theme";

type VoicePanelProps = {
  sessionId: string;
  safetyLocked: boolean;
  resetSignal: number;
  onMessage: (role: "user" | "assistant", text: string) => void;
  onSafetyLock: () => void;
  onClose?: () => void;
};

export default function VoicePanel({
  sessionId,
  safetyLocked,
  resetSignal,
  onMessage,
  onSafetyLock,
  onClose,
}: VoicePanelProps) {
  const { t } = useTheme();
  const styles = useMemo(() => makeStyles(t), [t]);
  const [active, setActive] = useState(false);
  const [busy, setBusy] = useState(false);
  const [review, setReview] = useState(false);
  const [transcriptDraft, setTranscriptDraft] = useState("");
  const [status, setStatus] = useState("Tap Start voice to speak a short test turn.");
  const [error, setError] = useState("");

  const transcript = useRef("");
  const operation = useRef(0);
  const seenReset = useRef(resetSignal);
  const resultListener = useRef<{ remove: () => void } | null>(null);
  const errorListener = useRef<{ remove: () => void } | null>(null);

  const clearListeners = useCallback(() => {
    try { resultListener.current?.remove(); } catch {}
    try { errorListener.current?.remove(); } catch {}
    resultListener.current = null;
    errorListener.current = null;
  }, []);

  const cleanupLocal = useCallback(async (updateUi = true) => {
    operation.current++;
    try { ExpoSpeechRecognitionModule.abort(); } catch {}
    clearListeners();
    try { await Speech.stop(); } catch {}
    transcript.current = "";
    if (updateUi) {
      setActive(false);
      setBusy(false);
      setReview(false);
      setTranscriptDraft("");
      setError("");
    }
  }, [clearListeners]);

  useEffect(() => {
    if (seenReset.current === resetSignal) return;
    seenReset.current = resetSignal;
    void cleanupLocal();
    setStatus("Voice session reset.");
  }, [resetSignal, cleanupLocal]);

  useEffect(() => {
    if (!safetyLocked) return;
    void cleanupLocal();
    setStatus("Voice is paused by the safety check. Start a new conversation to continue.");
  }, [safetyLocked, cleanupLocal]);

  useEffect(() => () => {
    void cleanupLocal(false);
  }, [cleanupLocal]);

  const start = async () => {
    const run = ++operation.current;
    clearListeners();
    setError("");
    if (safetyLocked) {
      setError("Voice is paused by the safety check. Start a new conversation first.");
      return;
    }
    setBusy(true);
    setReview(false);
    setTranscriptDraft("");
    transcript.current = "";
    try {
      if (!ExpoSpeechRecognitionModule.supportsOnDeviceRecognition()) {
        throw new Error("On-device speech recognition is unavailable. Voice is disabled rather than sending microphone audio to a network recognizer.");
      }
      const permission = await ExpoSpeechRecognitionModule.requestPermissionsAsync();
      if (run !== operation.current) return;
      if (!permission.granted) throw new Error("Allow microphone and speech recognition to use voice chat.");

      resultListener.current = ExpoSpeechRecognitionModule.addListener("result", event => {
        if (run !== operation.current) return;
        const results = event.results || [];
        if (results.length && results[0].transcript) {
          transcript.current = results[0].transcript;
        }
      });
      errorListener.current = ExpoSpeechRecognitionModule.addListener("error", event => {
        if (run !== operation.current) return;
        setError(event.message || "On-device speech recognition failed.");
        setStatus("Voice recognition stopped.");
        setActive(false);
        setBusy(false);
      });

      ExpoSpeechRecognitionModule.start({
        lang: "en-US",
        interimResults: true,
        continuous: true,
        addsPunctuation: true,
        requiresOnDeviceRecognition: true,
      });
      setActive(true);
      setBusy(false);
      setStatus("Listening on this device. Finish, then review the transcript before sending.");
    } catch (cause) {
      if (run === operation.current) {
        setActive(false);
        setBusy(false);
        setError(cause instanceof Error ? cause.message : "Microphone error");
      }
    }
  };

  const stopAndWait = async () => {
    await new Promise<void>(resolve => {
      let settled = false;
      let endListener: { remove: () => void } | null = null;
      const finish = () => {
        if (settled) return;
        settled = true;
        clearTimeout(timer);
        try { endListener?.remove(); } catch {}
        resolve();
      };
      const timer = setTimeout(finish, 1800);
      endListener = ExpoSpeechRecognitionModule.addListener("end", finish);
      ExpoSpeechRecognitionModule.stop();
    });
  };

  const finish = async () => {
    if (!active || busy) return;
    const run = operation.current;
    setBusy(true);
    setStatus("Finalizing on-device transcript…");
    try {
      await stopAndWait();
      if (run !== operation.current) return;
      clearListeners();
      const words = transcript.current.trim();
      setActive(false);
      if (!words) throw new Error("No speech transcript was captured. Try again.");
      setTranscriptDraft(words);
      setReview(true);
      setStatus("Review the recognized words. Nothing is sent until you confirm.");
    } catch (cause) {
      if (run === operation.current) {
        setError(cause instanceof Error ? cause.message : "Could not finish speech recognition.");
      }
    } finally {
      if (run === operation.current) setBusy(false);
    }
  };

  const sendConfirmedTranscript = async () => {
    const words = transcriptDraft.trim();
    if (!words || busy || safetyLocked) return;
    const run = ++operation.current;
    setBusy(true);
    setError("");
    setStatus("Sending only the confirmed transcript to Solaceo…");
    try {
      const response = await postChatTurn(words, sessionId);
      if (run !== operation.current) return;
      const reply = typeof response.reply === "string" ? response.reply.trim() : "";
      if (!reply) throw new Error("Solaceo returned an empty response.");
      onMessage("user", words);
      onMessage("assistant", reply);
      setReview(false);
      setTranscriptDraft("");
      if (response.safety_state === "active") onSafetyLock();
      setStatus("Speaking the checked text response.");
      Speech.speak(reply, {
        language: "en-US",
        rate: 0.95,
        onDone: () => {
          if (run === operation.current) setStatus("Voice turn complete. Start another turn when ready.");
        },
        onStopped: () => {
          if (run === operation.current) setStatus("Speech stopped.");
        },
        onError: () => {
          if (run === operation.current) setError("The checked text is available above, but device speech playback failed.");
        },
      });
    } catch (cause) {
      if (run === operation.current) {
        setError(cause instanceof Error ? cause.message : "Voice request failed.");
        setStatus("Voice turn stopped. Review and retry.");
      }
    } finally {
      if (run === operation.current) setBusy(false);
    }
  };

  const cancelReview = () => {
    transcript.current = "";
    setTranscriptDraft("");
    setReview(false);
    setStatus("Transcript discarded. Nothing was sent.");
  };

  const stopSpeech = async () => {
    try { await Speech.stop(); } catch {}
    setStatus("Speech playback stopped.");
  };

  return (
    <View style={styles.card}>
      <View style={styles.header}>
        <Text style={styles.title}>Voice conversation</Text>
        {onClose ? (
          <Pressable onPress={onClose} accessibilityRole="button" accessibilityLabel="Close voice panel">
            <Text style={styles.close}>Close</Text>
          </Pressable>
        ) : null}
      </View>
      <Text style={styles.body}>
        Speech is recognized on this device. Review and confirm the transcript before it is sent.
        Solaceo receives text only, and device speech playback reads the checked text response.
      </Text>
      <Text style={styles.status}>{status}</Text>
      {review ? (
        <View style={styles.review}>
          <Text style={styles.reviewTitle}>Review what Solaceo heard</Text>
          <TextInput
            value={transcriptDraft}
            onChangeText={setTranscriptDraft}
            multiline
            editable={!busy}
            accessibilityLabel="Edit recognized speech before sending"
            style={styles.transcriptInput}
            placeholder="Recognized speech will appear here"
            placeholderTextColor={t.muted}
          />
          <View style={styles.row}>
            <Pressable disabled={busy || !transcriptDraft.trim()} onPress={sendConfirmedTranscript} style={[styles.button, (busy || !transcriptDraft.trim()) && styles.disabled]}>
              <Text style={styles.buttonText}>Confirm &amp; send</Text>
            </Pressable>
            <Pressable disabled={busy} onPress={cancelReview} style={styles.secondaryButton}>
              <Text style={styles.secondaryText}>Discard</Text>
            </Pressable>
          </View>
        </View>
      ) : (
        <View style={styles.row}>
          <Pressable disabled={busy || safetyLocked} onPress={active ? finish : start} style={[styles.button, (busy || safetyLocked) && styles.disabled]}>
            <Text style={styles.buttonText}>{active ? "Finish & review" : "Start voice"}</Text>
          </Pressable>
          {busy ? <ActivityIndicator color={t.accent} /> : null}
          <Pressable disabled={busy} onPress={stopSpeech} style={styles.secondaryButton}>
            <Text style={styles.secondaryText}>Stop speech</Text>
          </Pressable>
        </View>
      )}
      {error ? <Text accessibilityRole="alert" style={styles.error}>{error}</Text> : null}
    </View>
  );
}

function makeStyles(t: Palette) {
  return StyleSheet.create({
    card: { backgroundColor: t.surface, borderColor: t.border, borderWidth: 1, padding: 16, borderRadius: 18, marginHorizontal: 12, marginBottom: 8 },
    header: { flexDirection: "row", alignItems: "center", justifyContent: "space-between" },
    title: { color: t.ink, fontFamily: FONTS.displayMedium, fontSize: 17 },
    close: { color: t.muted, fontSize: 13, fontFamily: FONTS.textSemi },
    body: { color: t.inkSoft, fontSize: 13, lineHeight: 19, marginTop: 6, fontFamily: FONTS.text },
    status: { color: t.accent, fontSize: 13, lineHeight: 18, marginTop: 12, fontFamily: FONTS.textMedium },
    review: { marginTop: 12 },
    reviewTitle: { color: t.ink, fontSize: 13, fontFamily: FONTS.textSemi, marginBottom: 7 },
    transcriptInput: { minHeight: 82, maxHeight: 150, borderWidth: 1, borderColor: t.border, borderRadius: 12, padding: 10, color: t.ink, backgroundColor: t.bg, fontSize: 15, lineHeight: 21, textAlignVertical: "top", fontFamily: FONTS.text },
    row: { flexDirection: "row", alignItems: "center", gap: 10, marginTop: 12, flexWrap: "wrap" },
    button: { backgroundColor: t.accent, borderRadius: 12, paddingHorizontal: 16, paddingVertical: 12 },
    buttonText: { color: t.accentInk, fontSize: 14, fontFamily: FONTS.textSemi },
    secondaryButton: { borderWidth: 1, borderColor: t.border, backgroundColor: t.surface, borderRadius: 12, paddingHorizontal: 16, paddingVertical: 12 },
    secondaryText: { color: t.ink, fontSize: 14, fontFamily: FONTS.textSemi },
    disabled: { opacity: 0.45 },
    error: { color: t.danger, fontSize: 13, marginTop: 10, fontFamily: FONTS.text },
  });
}
