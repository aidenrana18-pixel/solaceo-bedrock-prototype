import React, { useEffect, useRef, useState } from "react";
import {
  AccessibilityInfo,
  Animated,
  Easing,
  Linking,
  Pressable,
  StyleSheet,
  Text,
  View,
} from "react-native";

import { useAppState } from "./appState";
import { hapticLight, hapticSelection, hapticSuccess } from "./haptics";
import type { OrbId } from "./orbArtworkJs";
import { FONTS, Palette } from "./theme";

export type PeerPost = {
  id: number;
  topic: string;
  handle: string;
  text: string;
  hearts: number;
  hearted: boolean;
};

export type WindDownItem = {
  id: string;
  text: string;
  done: boolean;
};

export const INITIAL_PEER_POSTS: PeerPost[] = [
  {
    id: 1,
    topic: "Uni & Late-Night Burnout",
    handle: "QuietKoala · 14m ago",
    text: "Closed my laptop at 11pm instead of forcing another two hours of anxious rewriting. Small boundary, huge relief.",
    hearts: 18,
    hearted: false,
  },
  {
    id: 2,
    topic: "Quiet Wins This Week",
    handle: "HarbourFern · 42m ago",
    text: "Walked down by the water without headphones for 15 minutes today. My shoulders finally dropped away from my ears.",
    hearts: 27,
    hearted: true,
  },
  {
    id: 3,
    topic: "Navigating Overthinking",
    handle: "SilverGull · 1h ago",
    text: "Reminding myself tonight that a racing thought is just a signal of care, not a prophecy I have to solve before sleep.",
    hearts: 34,
    hearted: false,
  },
];

export const INITIAL_WINDDOWN: WindDownItem[] = [
  { id: "w1", text: "Dim bright overhead screens & lower shoulders", done: true },
  { id: "w2", text: "Set tomorrow's top task aside until morning", done: false },
  { id: "w3", text: "Take three slow, unhurried exhales", done: false },
];

export const INITIAL_GRATITUDE: Array<{ time: string; text: string }> = [
  { time: "Today · 8:15 AM", text: "Warm morning sunlight across my desk and an unhurried cup of tea." },
  { time: "Yesterday · 9:40 PM", text: "A friend checking in with a simple \"no need to reply tonight, just thinking of you.\"" },
];

const CHECKIN_TAGS = ["Grounded", "Steady", "Thoughtful", "Tender", "Restless", "Hopeful", "Fatigued"];
const PEER_TOPICS = ["All", "Uni & Late-Night Burnout", "Quiet Wins This Week", "Navigating Overthinking"];

export function DailyCheckInModule({
  t,
  selectedMood,
}: {
  t: Palette;
  selectedMood: string;
}) {
  const { updateSpace, markStep } = useAppState();
  const [score, setScore] = useState(64);
  const [tags, setTags] = useState<string[]>(["Steady", "Thoughtful"]);
  const [savedMsg, setSavedMsg] = useState("Logged privately for today");

  const stateWord = score > 70 ? "Grounded" : score > 40 ? "Settled" : "Tender";

  const toggleTag = (tag: string) => {
    hapticSelection();
    setTags((prev) => (prev.includes(tag) ? prev.filter((x) => x !== tag) : [...prev, tag]));
  };

  const adjustScore = (delta: number) => {
    hapticSelection();
    setScore((prev) => Math.max(10, Math.min(100, prev + delta)));
  };

  const save = () => {
    hapticSuccess();
    const moodIndex = Math.min(4, Math.max(0, Math.floor((score - 10) / 18)));
    const note = `Calm ${score}% · ${tags.join(", ") || selectedMood}`;
    updateSpace((s) => ({
      ...s,
      moods: [{ ts: Date.now(), mood: moodIndex, note }, ...s.moods].slice(0, 200),
    }));
    markStep("mood");
    setSavedMsg(`✓ Saved (${score}%, ${tags.join(", ") || selectedMood})`);
  };

  return (
    <View style={[styles.box, { backgroundColor: t.surfaceHover, borderColor: t.border }]}>
      <View style={styles.rowBetween}>
        <Text style={[styles.boldLabel, { color: t.ink }]}>Nervous System Calm</Text>
        <Text style={[styles.boldLabel, { color: t.accent }]}>
          {score}% · {stateWord}
        </Text>
      </View>

      <View style={styles.sliderRow}>
        <Pressable
          onPress={() => adjustScore(-10)}
          style={[styles.stepBtn, { backgroundColor: t.surfaceSolid, borderColor: t.borderStrong }]}
          accessibilityRole="button"
          accessibilityLabel="Decrease calm score by 10"
        >
          <Text style={[styles.stepText, { color: t.ink }]}>−</Text>
        </Pressable>
        <View style={[styles.trackOuter, { backgroundColor: t.border }]}>
          <View style={[styles.trackFill, { width: `${score}%`, backgroundColor: t.accent }]} />
        </View>
        <Pressable
          onPress={() => adjustScore(10)}
          style={[styles.stepBtn, { backgroundColor: t.surfaceSolid, borderColor: t.borderStrong }]}
          accessibilityRole="button"
          accessibilityLabel="Increase calm score by 10"
        >
          <Text style={[styles.stepText, { color: t.ink }]}>+</Text>
        </Pressable>
      </View>

      <View style={styles.tagGrid}>
        {CHECKIN_TAGS.map((tag) => {
          const active = tags.includes(tag);
          return (
            <Pressable
              key={tag}
              onPress={() => toggleTag(tag)}
              style={[
                styles.tagPill,
                {
                  backgroundColor: active ? t.user : t.surfaceSolid,
                  borderColor: active ? t.user : t.border,
                },
              ]}
            >
              <Text style={[styles.tagText, { color: active ? t.userInk : t.inkSoft }]}>{tag}</Text>
            </Pressable>
          );
        })}
      </View>

      <View style={styles.rowBetween}>
        <Text style={[styles.metaText, { color: savedMsg.startsWith("✓") ? t.accent : t.muted, flex: 1 }]}>
          {savedMsg}
        </Text>
        <Pressable
          onPress={save}
          style={({ pressed }) => [
            styles.primaryBtn,
            { backgroundColor: t.user, transform: [{ scale: pressed ? 0.96 : 1 }] },
          ]}
          accessibilityRole="button"
        >
          <Text style={[styles.primaryBtnText, { color: t.userInk }]}>Save Check-In</Text>
        </Pressable>
      </View>
    </View>
  );
}

export function GroundingModule({ t }: { t: Palette }) {
  const [active, setActive] = useState(true);
  const [phaseLabel, setPhaseLabel] = useState<"Inhale" | "Hold" | "Exhale" | "Rest">("Inhale");
  const [secondsLeft, setSecondsLeft] = useState(4);
  const scaleAnim = useRef(new Animated.Value(0.82)).current;
  const elapsedRef = useRef(0);
  const reducedMotionRef = useRef(false);

  useEffect(() => {
    void AccessibilityInfo.isReduceMotionEnabled().then((r) => {
      reducedMotionRef.current = r;
    });
  }, []);

  useEffect(() => {
    if (!active) {
      scaleAnim.stopAnimation();
      return;
    }

    const stepTick = () => {
      const sec = elapsedRef.current % 16;
      const idx = Math.floor(sec / 4);
      const phases: Array<"Inhale" | "Hold" | "Exhale" | "Rest"> = ["Inhale", "Hold", "Exhale", "Rest"];
      const nextPhase = phases[idx];
      const rem = 4 - (sec % 4);
      setPhaseLabel(nextPhase);
      setSecondsLeft(rem);

      if (!reducedMotionRef.current && sec % 4 === 0) {
        if (nextPhase === "Inhale") {
          Animated.timing(scaleAnim, {
            toValue: 1.12,
            duration: 3900,
            easing: Easing.inOut(Easing.ease),
            useNativeDriver: true,
          }).start();
        } else if (nextPhase === "Exhale") {
          Animated.timing(scaleAnim, {
            toValue: 0.78,
            duration: 3900,
            easing: Easing.inOut(Easing.ease),
            useNativeDriver: true,
          }).start();
        }
      }
      if (sec % 4 === 0) hapticLight();
      elapsedRef.current = (elapsedRef.current + 1) % 16;
    };

    stepTick();
    const timer = setInterval(stepTick, 1000);
    return () => clearInterval(timer);
  }, [active, scaleAnim]);

  return (
    <View
      style={[
        styles.breathBox,
        {
          backgroundColor: t.mode === "dark" ? "rgba(78, 122, 102, 0.14)" : "#EEF4F0",
          borderColor: t.mode === "dark" ? "rgba(127, 179, 154, 0.28)" : "rgba(78, 122, 102, 0.22)",
        },
      ]}
    >
      <View style={styles.breathStage}>
        <Animated.View
          style={[
            styles.breathHalo,
            {
              backgroundColor: t.mode === "dark" ? "rgba(127, 179, 154, 0.22)" : "rgba(108, 168, 140, 0.28)",
              transform: [{ scale: scaleAnim }],
            },
          ]}
        />
        <Animated.View
          style={[
            styles.breathCore,
            {
              backgroundColor: t.mode === "dark" ? t.surfaceSolid : "#F6FBF8",
              borderColor: t.accent,
              transform: [{ scale: scaleAnim }],
            },
          ]}
        >
          <Text style={[styles.breathPhaseText, { color: t.accent }]}>{phaseLabel}</Text>
          <Text style={[styles.breathCountText, { color: t.ink }]}>{secondsLeft}s</Text>
        </Animated.View>
      </View>

      <Text style={[styles.metaText, { color: t.inkSoft }]}>4-4-4-4 Box Breathing · Visual Rhythm</Text>
      <View style={styles.somaticRow}>
        {["5 see", "4 feel", "3 hear", "2 smell", "1 taste"].map((step) => (
          <View key={step} style={[styles.somaticPill, { backgroundColor: t.surface, borderColor: t.border }]}>
            <Text style={[styles.somaticText, { color: t.inkSoft }]}>{step}</Text>
          </View>
        ))}
      </View>

      <Pressable
        onPress={() => {
          hapticSelection();
          setActive((v) => !v);
        }}
        style={({ pressed }) => [
          styles.primaryBtn,
          { backgroundColor: t.accent, transform: [{ scale: pressed ? 0.96 : 1 }] },
        ]}
        accessibilityRole="button"
      >
        <Text style={[styles.primaryBtnText, { color: t.accentInk }]}>
          {active ? "Pause Breath Rhythm" : "Resume Breath Rhythm"}
        </Text>
      </Pressable>
    </View>
  );
}

export function PeerCirclesModule({
  t,
  posts,
  activeTopic,
  onSelectTopic,
  onToggleHeart,
}: {
  t: Palette;
  posts: PeerPost[];
  activeTopic: string;
  onSelectTopic: (topic: string) => void;
  onToggleHeart: (id: number) => void;
}) {
  const filtered = activeTopic === "All" ? posts : posts.filter((p) => p.topic === activeTopic);
  return (
    <View style={styles.colGap}>
      <Text style={[styles.metaText, { color: t.muted }]}>
        Sample peer sanctuary circles (stored locally on this phone — write below to add a reflection)
      </Text>
      <View style={styles.tagGrid}>
        {PEER_TOPICS.map((topic) => {
          const active = activeTopic === topic;
          return (
            <Pressable
              key={topic}
              onPress={() => {
                hapticSelection();
                onSelectTopic(topic);
              }}
              style={[
                styles.tagPill,
                {
                  backgroundColor: active ? t.accent : t.surfaceHover,
                  borderColor: active ? t.accent : t.border,
                },
              ]}
            >
              <Text style={[styles.tagText, { color: active ? t.accentInk : t.inkSoft }]}>{topic}</Text>
            </Pressable>
          );
        })}
      </View>

      {filtered.map((post) => (
        <View key={post.id} style={[styles.box, { backgroundColor: t.surfaceHover, borderColor: t.border }]}>
          <View style={styles.rowBetween}>
            <Text style={[styles.peerMeta, { color: t.muted }]}>{post.topic}</Text>
            <Text style={[styles.peerMeta, { color: t.muted }]}>{post.handle}</Text>
          </View>
          <Text style={[styles.cardBodyText, { color: t.ink }]}>{post.text}</Text>
          <Pressable
            onPress={() => {
              hapticSelection();
              onToggleHeart(post.id);
            }}
            style={[
              styles.heartBtn,
              {
                backgroundColor: post.hearted ? t.dangerBg : t.surfaceSolid,
                borderColor: post.hearted ? t.help : t.border,
              },
            ]}
          >
            <Text style={{ color: post.hearted ? t.help : t.inkSoft, fontSize: 12 }}>
              {post.hearted ? "♥" : "♡"} Sending warmth · {post.hearts}
            </Text>
          </Pressable>
        </View>
      ))}
    </View>
  );
}

export function GratitudeVaultModule({ t }: { t: Palette }) {
  const { space } = useAppState();
  const combined = [
    ...space.journal.map((j) => ({
      time: new Date(j.ts).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }) + " · Sanctuary Jar",
      text: j.text,
    })),
    ...INITIAL_GRATITUDE,
  ];
  return (
    <View style={styles.colGap}>
      <Text style={[styles.metaText, { color: t.muted }]}>
        Small wins & emotional anchors saved on this device (type below to add one):
      </Text>
      {combined.map((item, idx) => (
        <View key={idx} style={[styles.vaultCard, { backgroundColor: t.surfaceHover, borderColor: t.border }]}>
          <Text style={[styles.vaultTime, { color: t.muted }]}>{item.time}</Text>
          <Text style={[styles.cardBodyText, { color: t.ink }]}>{item.text}</Text>
        </View>
      ))}
    </View>
  );
}

export function SleepWindDownModule({
  t,
  items,
  onToggle,
}: {
  t: Palette;
  items: WindDownItem[];
  onToggle: (id: string) => void;
}) {
  return (
    <View style={styles.colGap}>
      <Text style={[styles.metaText, { color: t.muted }]}>
        Tap each evening decompression step to gently release it for tonight:
      </Text>
      {items.map((item) => (
        <Pressable
          key={item.id}
          onPress={() => {
            hapticSelection();
            onToggle(item.id);
          }}
          style={[
            styles.vaultCard,
            styles.rowBetween,
            {
              backgroundColor: t.surfaceHover,
              borderColor: t.border,
              opacity: item.done ? 0.52 : 1,
            },
          ]}
        >
          <Text
            style={[
              styles.cardBodyText,
              {
                color: t.ink,
                flex: 1,
                marginRight: 10,
                textDecorationLine: item.done ? "line-through" : "none",
              },
            ]}
          >
            {item.text}
          </Text>
          <Text style={[styles.boldLabel, { color: t.accent }]}>{item.done ? "Let go ✓" : "Release"}</Text>
        </Pressable>
      ))}
    </View>
  );
}

export function CrisisCareModule({
  t,
  onFocusOrb,
  onOpenHelp,
}: {
  t: Palette;
  onFocusOrb: (id: OrbId) => void;
  onOpenHelp?: () => void;
}) {
  const lines = [
    { name: "Lifeline Australia", desc: "24/7 crisis support & suicide prevention", tel: "131114", label: "13 11 14", urgent: false },
    { name: "Beyond Blue", desc: "24/7 anxiety, depression & wellbeing", tel: "1300224636", label: "1300 22 4636", urgent: false },
    { name: "13YARN", desc: "24/7 Aboriginal & Torres Strait Islander support", tel: "139276", label: "13 92 76", urgent: false },
    { name: "Emergency Services", desc: "Immediate emergency assistance (Australia)", tel: "000", label: "000", urgent: true },
  ];

  return (
    <View style={styles.colGap}>
      <View
        style={[
          styles.vaultCard,
          styles.rowBetween,
          {
            backgroundColor: t.mode === "dark" ? "rgba(78, 122, 102, 0.14)" : "#F2F7F4",
            borderColor: t.mode === "dark" ? "rgba(127, 179, 154, 0.25)" : "rgba(78, 122, 102, 0.22)",
          },
        ]}
      >
        <View style={{ flex: 1, marginRight: 8 }}>
          <Text style={[styles.boldLabel, { color: t.ink }]}>60-Second Calm Anchor</Text>
          <Text style={[styles.metaText, { color: t.inkSoft, marginTop: 2 }]}>Immediate guided visual breath reset</Text>
        </View>
        <Pressable
          onPress={() => {
            hapticSelection();
            onFocusOrb("grounding");
          }}
          style={[styles.primaryBtn, { backgroundColor: t.accent }]}
        >
          <Text style={[styles.primaryBtnText, { color: t.accentInk }]}>Start 60s</Text>
        </Pressable>
      </View>

      {lines.map((item) => (
        <Pressable
          key={item.tel}
          onPress={() => {
            hapticSelection();
            void Linking.openURL(`tel:${item.tel}`);
          }}
          style={[styles.careRow, { backgroundColor: t.surfaceHover, borderColor: t.border }]}
          accessibilityRole="link"
          accessibilityLabel={`Call ${item.name} at ${item.label}`}
        >
          <View style={{ flex: 1, marginRight: 8 }}>
            <Text style={[styles.boldLabel, { color: t.ink }]}>{item.name}</Text>
            <Text style={[styles.metaText, { color: t.muted, marginTop: 1 }]}>{item.desc}</Text>
          </View>
          <View style={[styles.carePill, { backgroundColor: item.urgent ? t.user : t.accent }]}>
            <Text style={[styles.carePillText, { color: item.urgent ? t.userInk : t.accentInk }]}>{item.label}</Text>
          </View>
        </Pressable>
      ))}

      {onOpenHelp ? (
        <Pressable
          onPress={() => {
            hapticSelection();
            onOpenHelp();
          }}
          style={[styles.careRow, { backgroundColor: t.surfaceSolid, borderColor: t.borderStrong }]}
        >
          <Text style={[styles.boldLabel, { color: t.inkSoft }]}>Outside Australia? View US / UK / regional lines →</Text>
        </Pressable>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  colGap: { gap: 9 },
  box: { borderWidth: 1, borderRadius: 18, padding: 12, gap: 9 },
  rowBetween: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: 8 },
  boldLabel: { fontFamily: FONTS.textSemi, fontSize: 12.5 },
  metaText: { fontFamily: FONTS.text, fontSize: 11.5, lineHeight: 16 },
  cardBodyText: { fontFamily: FONTS.text, fontSize: 13, lineHeight: 19 },
  sliderRow: { flexDirection: "row", alignItems: "center", gap: 10 },
  stepBtn: { width: 30, height: 30, borderRadius: 15, borderWidth: 1, alignItems: "center", justifyContent: "center" },
  stepText: { fontFamily: FONTS.textSemi, fontSize: 16, marginTop: -1 },
  trackOuter: { flex: 1, height: 8, borderRadius: 8, overflow: "hidden" },
  trackFill: { height: 8, borderRadius: 8 },
  tagGrid: { flexDirection: "row", flexWrap: "wrap", gap: 6 },
  tagPill: { paddingHorizontal: 10, paddingVertical: 5, borderRadius: 999, borderWidth: 1 },
  tagText: { fontFamily: FONTS.textMedium, fontSize: 11.5 },
  primaryBtn: { paddingHorizontal: 14, paddingVertical: 8, borderRadius: 999 },
  primaryBtnText: { fontFamily: FONTS.textMedium, fontSize: 12 },
  breathBox: { borderWidth: 1, borderRadius: 22, padding: 14, alignItems: "center", gap: 10 },
  breathStage: { width: 108, height: 108, alignItems: "center", justifyContent: "center" },
  breathHalo: { position: "absolute", width: 96, height: 96, borderRadius: 48 },
  breathCore: { width: 76, height: 76, borderRadius: 38, borderWidth: 1.5, alignItems: "center", justifyContent: "center" },
  breathPhaseText: { fontFamily: FONTS.textSemi, fontSize: 12.5 },
  breathCountText: { fontFamily: FONTS.textSemi, fontSize: 16 },
  somaticRow: { flexDirection: "row", flexWrap: "wrap", justifyContent: "center", gap: 5 },
  somaticPill: { paddingHorizontal: 9, paddingVertical: 4, borderRadius: 999, borderWidth: 1 },
  somaticText: { fontFamily: FONTS.text, fontSize: 11 },
  peerMeta: { fontFamily: FONTS.text, fontSize: 10.5 },
  heartBtn: { alignSelf: "flex-start", paddingHorizontal: 10, paddingVertical: 5, borderRadius: 999, borderWidth: 1 },
  vaultCard: { borderWidth: 1, borderRadius: 15, paddingHorizontal: 12, paddingVertical: 10, gap: 3 },
  vaultTime: { fontFamily: FONTS.textSemi, fontSize: 10.5 },
  careRow: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", borderWidth: 1, borderRadius: 15, paddingHorizontal: 12, paddingVertical: 10 },
  carePill: { paddingHorizontal: 10, paddingVertical: 5, borderRadius: 999 },
  carePillText: { fontFamily: FONTS.textSemi, fontSize: 11.5 },
});
