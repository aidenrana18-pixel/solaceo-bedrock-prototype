import React, { useEffect, useRef, useState } from "react";
import { Animated, Easing, Pressable, Text, View } from "react-native";

import { useAppState } from "./appState";
import { crisisCheck, crisisText } from "./crisis";
import { Alert, Body, Btn, Dots, Field, Heading, Label, Row, Sheet } from "./kit";
import { FONTS, useTheme } from "./theme";

// The five self-guided tools from solaceo.com.au/ai, rebuilt natively. They run
// on the phone; free text is checked with the website's crisis filter first.

export type ToolName = "breathe" | "grounding" | "reframe" | "worry" | "sleep";

export const TOOLS: Record<ToolName, { title: string; sub: string; glyph: string }> = {
  breathe: { title: "Paced breathing", sub: "Slow your breath with a gentle visual guide.", glyph: "◯" },
  grounding: { title: "5-4-3-2-1 grounding", sub: "Come back to the room, one sense at a time.", glyph: "✋" },
  reframe: { title: "Thought reframe", sub: "Look at a heavy thought from a kinder angle.", glyph: "↻" },
  worry: { title: "Worry time", sub: "Park worries, sort them, and set them down.", glyph: "☁" },
  sleep: { title: "Sleep wind-down", sub: "A short, quiet routine before bed.", glyph: "☾" },
};

type ToolProps = { onClose: () => void; onTalk: (text: string) => void };

export default function ToolScreen({ name, onClose, onTalk }: ToolProps & { name: ToolName }) {
  const { settings, markStep } = useAppState();
  const tool = TOOLS[name];
  useEffect(() => { markStep("tool"); }, []); // eslint-disable-line react-hooks/exhaustive-deps
  const Body_ = { breathe: Breathe, grounding: Grounding, reframe: Reframe, worry: WorryTime, sleep: Sleep }[name];
  return (
    <Sheet
      title={tool.title}
      sub={tool.sub}
      glyph={tool.glyph}
      onClose={onClose}
      footer={
        <>
          <Body muted size={12}>You can stop at any time. This is a self-help exercise, not therapy.</Body>
          <Body muted size={12}>{crisisText(settings.region)}</Body>
        </>
      }
    >
      <Body_ onClose={onClose} onTalk={onTalk} />
    </Sheet>
  );
}

function Done({ title, text, again, onClose, night }: { title: string; text: string; again: () => void; onClose: () => void; night?: boolean }) {
  const { t } = useTheme();
  return (
    <View style={{ alignItems: "center", paddingVertical: 24 }}>
      <View style={{ width: 56, height: 56, borderRadius: 28, backgroundColor: night ? t.butter : t.glass, marginBottom: 16, alignItems: "center", justifyContent: "center" }}>
        <Text style={{ fontSize: 24, color: t.mode === "dark" ? t.bg : t.ink }}>{night ? "☾" : "✓"}</Text>
      </View>
      <Heading size={24} style={{ textAlign: "center" }}>{title}</Heading>
      <Body soft style={{ textAlign: "center", marginTop: 8 }}>{text}</Body>
      <Row style={{ justifyContent: "center" }}>
        <Btn kind="primary" title={night ? "Again" : "Go again"} onPress={again} />
        <Btn title="Done" onPress={onClose} />
      </Row>
    </View>
  );
}

// ---- Paced breathing ----
const PATTERNS = {
  calm: { label: "Calm · in 4, out 6", phases: [["Breathe in", 4, 1], ["Breathe out", 6, 0.55]] as const },
  box: { label: "Box · 4-4-4-4", phases: [["Breathe in", 4, 1], ["Hold", 4, 1], ["Breathe out", 4, 0.55], ["Hold", 4, 0.55]] as const },
  sigh: { label: "Long exhale · in 4, out 8", phases: [["Breathe in", 4, 1], ["Slowly out", 8, 0.55]] as const },
};
type PatternKey = keyof typeof PATTERNS;

function Breathe({ onClose }: ToolProps) {
  const { t } = useTheme();
  const [pattern, setPattern] = useState<PatternKey>("calm");
  const [minutes, setMinutes] = useState(2);
  const [stage, setStage] = useState<"setup" | "run" | "done">("setup");
  const [label, setLabel] = useState("Ready");
  const [count, setCount] = useState(0);
  const [left, setLeft] = useState(0);
  const [paused, setPaused] = useState(false);
  const scale = useRef(new Animated.Value(0.55)).current;
  const state = useRef({ phase: -1, secs: 0, remaining: 0 });

  useEffect(() => {
    if (stage !== "run" || paused) return;
    const phases = PATTERNS[pattern].phases;
    const tick = () => {
      const s = state.current;
      if (s.remaining <= 0) { setStage("done"); return; }
      if (s.secs <= 0) {
        s.phase = (s.phase + 1) % phases.length;
        const [text, len, to] = phases[s.phase];
        s.secs = len;
        setLabel(text);
        Animated.timing(scale, { toValue: to, duration: len * 1000, easing: Easing.inOut(Easing.sin), useNativeDriver: true }).start();
      }
      setCount(s.secs);
      setLeft(s.remaining);
      s.secs -= 1;
      s.remaining -= 1;
    };
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, [stage, paused, pattern, scale]);

  const start = () => {
    state.current = { phase: -1, secs: 0, remaining: minutes * 60 };
    scale.setValue(0.55);
    setPaused(false);
    setStage("run");
  };

  if (stage === "done") {
    return <Done title="Nicely done." text="Notice how your body feels now, without needing it to be different." again={start} onClose={onClose} />;
  }

  const orb = (
    <View style={{ height: 240, alignItems: "center", justifyContent: "center" }}>
      <Animated.View style={{
        width: 200, height: 200, borderRadius: 100, backgroundColor: t.glass, opacity: paused ? 0.6 : 1,
        alignItems: "center", justifyContent: "center", transform: [{ scale: stage === "run" ? scale : 0.7 }],
      }}>
        <Text style={{ fontFamily: FONTS.display, fontSize: 22, color: t.mode === "dark" ? t.bg : t.ink }}>{stage === "run" ? label : "Ready"}</Text>
        {stage === "run" ? <Text style={{ fontFamily: FONTS.textBold, fontSize: 28, color: t.mode === "dark" ? t.bg : t.ink }}>{count}</Text> : null}
      </Animated.View>
    </View>
  );

  if (stage === "run") {
    return (
      <View>
        {orb}
        <Body soft style={{ textAlign: "center" }}>{`${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")} left`}</Body>
        <Row style={{ justifyContent: "center" }}>
          <Btn title={paused ? "Resume" : "Pause"} onPress={() => setPaused((p) => !p)} />
          <Btn title="Change rhythm" onPress={() => setStage("setup")} />
        </Row>
      </View>
    );
  }

  return (
    <View>
      {orb}
      <Label>Rhythm</Label>
      <Row style={{ marginTop: 0 }}>
        {(Object.keys(PATTERNS) as PatternKey[]).map((k) => (
          <Btn key={k} kind="chip" title={PATTERNS[k].label} pressed={k === pattern} onPress={() => setPattern(k)} />
        ))}
      </Row>
      <Label>Length</Label>
      <Row style={{ marginTop: 0 }}>
        {[1, 2, 5].map((m) => <Btn key={m} kind="chip" title={`${m} min`} pressed={m === minutes} onPress={() => setMinutes(m)} />)}
      </Row>
      <Row><Btn kind="primary" title="Start" onPress={start} /></Row>
    </View>
  );
}

// ---- 5-4-3-2-1 grounding ----
const SENSES: Array<[number, string, string]> = [
  [5, "things you can see", "Look around slowly. Shapes, colours, light, small details."],
  [4, "things you can feel", "Your feet on the floor, fabric on your skin, the air temperature."],
  [3, "things you can hear", "Near or far. Traffic, a fan, your own breath."],
  [2, "things you can smell", "Or two smells you like, if nothing stands out. Skipping is fine."],
  [1, "thing you can taste", "Or simply take one slow breath."],
];

function Grounding({ onClose }: ToolProps) {
  const { t } = useTheme();
  const [i, setI] = useState(0);
  const [found, setFound] = useState<boolean[]>([]);
  useEffect(() => { setFound([]); }, [i]);
  if (i >= SENSES.length) {
    return <Done title="You are here, right now." text="Gently name where you are and one small thing you will do next." again={() => setI(0)} onClose={onClose} />;
  }
  const [n, what, hint] = SENSES[i];
  const all = found.filter(Boolean).length === n;
  return (
    <View>
      <Dots total={SENSES.length} at={i} />
      <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
        <View style={{ width: 44, height: 44, borderRadius: 22, backgroundColor: t.butter, alignItems: "center", justifyContent: "center" }}>
          <Text style={{ fontFamily: FONTS.display, fontSize: 22, color: t.butterInk }}>{n}</Text>
        </View>
        <Heading size={22} style={{ flex: 1 }}>{`Notice ${n} ${what}`}</Heading>
      </View>
      <Body soft style={{ marginTop: 10 }}>{hint}</Body>
      <Row>
        {Array.from({ length: n }, (_, k) => (
          <Pressable
            key={k}
            onPress={() => setFound((f) => { const next = [...f]; next[k] = !next[k]; return next; })}
            accessibilityRole="button"
            accessibilityLabel={`Noticed ${k + 1}`}
            accessibilityState={{ selected: Boolean(found[k]) }}
            style={{
              width: 52, height: 52, borderRadius: 26, borderWidth: 1.5, alignItems: "center", justifyContent: "center",
              borderColor: found[k] ? t.accent : t.borderStrong, backgroundColor: found[k] ? t.accent : t.surface,
            }}
          >
            <Text style={{ fontFamily: FONTS.textBold, fontSize: 17, color: found[k] ? t.accentInk : t.inkSoft }}>{k + 1}</Text>
          </Pressable>
        ))}
      </Row>
      <Row style={{ marginTop: 20 }}>
        {i ? <Btn title="Back" onPress={() => setI(i - 1)} /> : null}
        <Btn kind={all ? "butter" : "primary"} title={i === SENSES.length - 1 ? "Finish" : "Next"} onPress={() => setI(i + 1)} />
      </Row>
    </View>
  );
}

// ---- Thought reframe ----
const REFRAME: Array<[string, string, string]> = [
  ["thought", "What is the thought that keeps coming back?", "For example: “I always mess things up.”"],
  ["for", "What makes this thought feel true?", "Just the facts you would be comfortable telling a friend."],
  ["against", "Is there anything that doesn’t quite fit it?", "A time it wasn’t true, or something it leaves out."],
  ["friend", "If a friend had this thought, what would you say to them?", "Try to use the same warmth."],
  ["balanced", "How could you say the thought in a fairer, kinder way?", "It doesn’t have to be positive, just more balanced."],
];

function Reframe({ onClose, onTalk }: ToolProps) {
  const { t } = useTheme();
  const { settings, addJournal } = useAppState();
  const [i, setI] = useState(0);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [alert, setAlert] = useState("");
  const [saved, setSaved] = useState("");

  if (i >= REFRAME.length) {
    const kinder = answers.balanced || answers.friend || "";
    const text = `Thought: ${answers.thought}\nA kinder way to see it: ${kinder || "—"}`;
    return (
      <View>
        <View style={{ gap: 10 }}>
          <View style={{ backgroundColor: t.surface, borderColor: t.border, borderWidth: 1, borderRadius: 16, padding: 14 }}>
            <Body muted size={12}>The thought</Body>
            <Body>{answers.thought}</Body>
          </View>
          <Text style={{ textAlign: "center", color: t.accent, fontSize: 20 }}>↓</Text>
          <View style={{ backgroundColor: t.glass, borderRadius: 16, padding: 14 }}>
            <Body size={12} style={{ color: t.mode === "dark" ? t.bg : t.inkSoft }}>A kinder way to see it</Body>
            <Text style={{ fontFamily: FONTS.display, fontSize: 19, lineHeight: 26, color: t.mode === "dark" ? t.bg : t.ink }}>
              {kinder || "Take your time with this one. You can come back to it."}
            </Text>
          </View>
        </View>
        <Row>
          <Btn kind="primary" title="Save to journal" onPress={() => { addJournal(text); setSaved("Saved to your journal on this phone."); }} />
          <Btn title="Talk it through" onPress={() => { onTalk(`I tried reframing a thought. ${text.replace("\n", " ")} Can you help me think it through?`); onClose(); }} />
          <Btn title="Start over" onPress={() => { setAnswers({}); setI(0); setSaved(""); }} />
        </Row>
        {saved ? <Body soft size={13} style={{ marginTop: 8 }}>{saved}</Body> : null}
      </View>
    );
  }

  const [key, q, hint] = REFRAME[i];
  const go = async (to: number) => {
    const value = (answers[key] || "").trim();
    if (to > i && i === 0 && !value) return;
    if (to > i && !alert && value && (await crisisCheck(value))) {
      setAlert("It sounds like things might be really hard right now. " + crisisText(settings.region));
      return;
    }
    setI(to);
  };
  return (
    <View>
      <Dots total={REFRAME.length} at={i} />
      {alert ? <Alert>{alert}</Alert> : null}
      <Heading size={22} style={{ marginTop: 6 }}>{q}</Heading>
      <Field
        multiline
        maxLength={600}
        value={answers[key] || ""}
        placeholder={hint}
        accessibilityLabel={q}
        onChangeText={(v) => setAnswers((a) => ({ ...a, [key]: v }))}
        autoFocus
      />
      <Row>
        {i ? <Btn title="Back" onPress={() => setI(i - 1)} /> : null}
        {i && i < REFRAME.length - 1 ? <Btn title="Skip" onPress={() => setI(i + 1)} /> : null}
        <Btn kind="primary" title={i === REFRAME.length - 1 ? "See my reframe" : "Next"} onPress={() => void go(i + 1)} />
      </Row>
    </View>
  );
}

// ---- Worry time ----
function WorryTime({ onClose }: ToolProps) {
  const { t } = useTheme();
  const { space, updateSpace, settings } = useAppState();
  const [input, setInput] = useState("");
  const [alert, setAlert] = useState("");
  const [timer, setTimer] = useState<number | null>(null);
  const total = 10 * 60;

  useEffect(() => {
    if (timer === null || timer < 0) return;
    const id = setTimeout(() => setTimer((s) => (s === null ? null : s - 1)), 1000);
    return () => clearTimeout(id);
  }, [timer]);

  const add = async () => {
    const text = input.trim();
    if (!text) return;
    const crisis = await crisisCheck(text);
    updateSpace((s) => ({ ...s, worries: [{ text, kind: "" as const }, ...s.worries].slice(0, 50) }));
    setInput("");
    setAlert(crisis ? "It sounds like this might be really hard. " + crisisText(settings.region) : "");
  };

  if (timer !== null && timer < 0) {
    return <Done title="Worry window closed." text="Set these down for today. They will still be here if you need them." again={() => setTimer(null)} onClose={onClose} />;
  }
  if (timer !== null) {
    const p = 1 - timer / total;
    return (
      <View style={{ alignItems: "center" }}>
        <View style={{ width: 200, height: 200, borderRadius: 100, borderWidth: 10, borderColor: t.border, alignItems: "center", justifyContent: "center", marginVertical: 20 }}>
          <View style={{ position: "absolute", bottom: -10, left: -10, right: -10, height: `${p * 100}%`, backgroundColor: t.accentGlow, borderRadius: 100 }} />
          <Text style={{ fontFamily: FONTS.display, fontSize: 40, color: t.ink }}>{`${Math.floor(timer / 60)}:${String(timer % 60).padStart(2, "0")}`}</Text>
        </View>
        <Body soft style={{ textAlign: "center" }}>Give your worries full attention for this time. When it ends, set them down until tomorrow.</Body>
        <Row style={{ justifyContent: "center" }}>
          <Btn title="End early" onPress={() => setTimer(-1)} />
          <Btn title="Back to my list" onPress={() => setTimer(null)} />
        </Row>
      </View>
    );
  }

  const acts = space.worries.filter((w) => w.kind === "act").length;
  return (
    <View>
      {alert ? <Alert>{alert}</Alert> : null}
      <View style={{ flexDirection: "row", gap: 8, alignItems: "center" }}>
        <Field
          style={{ flex: 1 }}
          value={input}
          onChangeText={setInput}
          maxLength={200}
          placeholder="Park a worry here, then let it wait"
          accessibilityLabel="New worry"
          onSubmitEditing={() => void add()}
          returnKeyType="done"
        />
        <Btn kind="primary" title="Park it" onPress={() => void add()} style={{ marginTop: 8 }} />
      </View>
      {space.worries.length ? (
        <View style={{ marginTop: 12, gap: 8 }}>
          {space.worries.map((w, i) => (
            <View key={`${i}-${w.text}`} style={{
              backgroundColor: w.kind === "act" ? t.accentGlow : t.surface, borderColor: t.border, borderWidth: 1, borderRadius: 14, padding: 12,
              opacity: w.kind === "let" ? 0.65 : 1,
            }}>
              <Body>{w.text}</Body>
              <Row style={{ marginTop: 8 }}>
                {([["act", "I can act on this"], ["let", "Out of my hands"]] as const).map(([k, label]) => (
                  <Btn key={k} kind="chip" title={label} pressed={w.kind === k} onPress={() => updateSpace((s) => ({
                    ...s, worries: s.worries.map((x, j) => (j === i ? { ...x, kind: x.kind === k ? "" : k } : x)),
                  }))} />
                ))}
                <Btn kind="chip" title="Remove" accessibilityLabel="Remove worry" onPress={() => updateSpace((s) => ({ ...s, worries: s.worries.filter((_, j) => j !== i) }))} />
              </Row>
            </View>
          ))}
          <Body soft size={13}>
            {acts
              ? `For the ${acts === 1 ? "one" : acts} you can act on, pick one tiny next step. The rest can wait.`
              : "Sort each worry. Ones out of your hands can be set down for now."}
          </Body>
        </View>
      ) : (
        <Body soft size={14} style={{ marginTop: 12 }}>Nothing parked yet. Write each worry as a short line.</Body>
      )}
      <Row><Btn title="Start a 10-minute worry window" onPress={() => setTimer(total)} /></Row>
      <Body muted size={12} style={{ marginTop: 10 }}>Saved only on this phone.</Body>
    </View>
  );
}

// ---- Sleep wind-down ----
const PREP = ["Dim the lights and lower screen brightness", "Write down tomorrow’s first small task", "Have some water or a warm, caffeine-free drink", "Put your phone face-down, out of reach"];
const RELAX = ["Let your forehead and jaw soften.", "Let your shoulders drop away from your ears.", "Let your hands grow heavy and still.", "Breathe out a little longer than you breathe in.", "Let your legs sink into the bed.", "Nothing else to do now. Rest."];

function Sleep({ onClose }: ToolProps) {
  const { t } = useTheme();
  const [done, setDone] = useState<Set<number>>(new Set());
  const [step, setStep] = useState<number | null>(null);
  const [tick, setTick] = useState(0);
  const [paused, setPaused] = useState(false);

  useEffect(() => {
    if (step === null || step >= RELAX.length || paused) return;
    const id = setInterval(() => setTick((x) => x + 1), 1000);
    return () => clearInterval(id);
  }, [step, paused]);
  useEffect(() => {
    if (tick >= 12 && step !== null) { setStep(step + 1); setTick(0); }
  }, [tick, step]);

  if (step !== null && step >= RELAX.length) {
    return <Done night title="Goodnight." text="If you are still awake in a while, that is okay. You can come back and go through it again." again={() => { setStep(0); setTick(0); }} onClose={onClose} />;
  }
  if (step !== null) {
    return (
      <View>
        <Dots total={RELAX.length} at={step} />
        <View style={{ minHeight: 180, justifyContent: "center" }}>
          <Text style={{ fontFamily: FONTS.display, fontSize: 26, lineHeight: 34, color: t.ink, textAlign: "center" }}>{RELAX[step]}</Text>
        </View>
        <View style={{ height: 4, borderRadius: 4, backgroundColor: t.border, overflow: "hidden" }}>
          <View style={{ height: 4, width: `${(tick / 12) * 100}%`, backgroundColor: t.accent }} />
        </View>
        <Row style={{ justifyContent: "center" }}>
          <Btn title={paused ? "Resume" : "Pause"} onPress={() => setPaused((p) => !p)} />
          <Btn title="Next" onPress={() => { setStep(step + 1); setTick(0); }} />
          <Btn title="Back to checklist" onPress={() => setStep(null)} />
        </Row>
      </View>
    );
  }
  return (
    <View>
      <Body soft>Tick off whatever feels doable. None of it is required.</Body>
      <View style={{ marginTop: 12, gap: 8 }}>
        {PREP.map((text, i) => {
          const on = done.has(i);
          return (
            <Pressable
              key={text}
              accessibilityRole="checkbox"
              accessibilityState={{ checked: on }}
              onPress={() => setDone((d) => { const n = new Set(d); if (n.has(i)) n.delete(i); else n.add(i); return n; })}
              style={{ flexDirection: "row", gap: 12, alignItems: "center", backgroundColor: t.surface, borderColor: t.border, borderWidth: 1, borderRadius: 14, padding: 14 }}
            >
              <View style={{ width: 22, height: 22, borderRadius: 6, borderWidth: 1.5, borderColor: on ? t.accent : t.borderStrong, backgroundColor: on ? t.accent : "transparent", alignItems: "center", justifyContent: "center" }}>
                {on ? <Text style={{ color: t.accentInk, fontSize: 13, fontFamily: FONTS.textBold }}>✓</Text> : null}
              </View>
              <Body style={{ flex: 1, textDecorationLine: on ? "line-through" : "none", color: on ? t.muted : t.ink }}>{text}</Body>
            </Pressable>
          );
        })}
      </View>
      <Row><Btn kind="primary" title="Start guided wind-down" onPress={() => { setStep(0); setTick(0); }} /></Row>
    </View>
  );
}
