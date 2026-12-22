import React, { useEffect, useState } from "react";
import { Alert as NativeAlert, Platform, Pressable, Switch, View } from "react-native";

import { MOODS, useAppState } from "./appState";
import { crisisCheck, crisisText } from "./crisis";
import { Alert, Body, Btn, Field, Heading, Row, Sheet } from "./kit";
import { FONTS, useTheme } from "./theme";

// "Your space" from solaceo.com.au/ai: mood check-in, journal and "what helps me".
export type SpaceView = "mood" | "journal" | "memory";

const TITLES: Record<SpaceView, string> = {
  mood: "How are you feeling right now?",
  journal: "Journal",
  memory: "What helps me",
};

const when = (ts: number) =>
  new Date(ts).toLocaleString(undefined, { weekday: "short", day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });

export default function SpaceScreen({ view, onClose }: { view: SpaceView; onClose: () => void }) {
  const { clearSpace } = useAppState();
  const [note, setNote] = useState("");
  const confirmDelete = () => {
    const go = () => { clearSpace(); setNote("Deleted."); };
    if (Platform.OS === "web") { go(); return; }
    NativeAlert.alert("Delete everything?", "Delete every mood check-in, journal entry and saved note on this phone?", [
      { text: "Cancel", style: "cancel" },
      { text: "Delete", style: "destructive", onPress: go },
    ]);
  };
  return (
    <Sheet
      title={TITLES[view]}
      onClose={onClose}
      footer={
        <>
          <Body muted size={12}>Saved only on this phone. Never stored on Solaceo servers or used for training.</Body>
          <Row><Btn kind="danger" title="Delete all my saved data" onPress={confirmDelete} /></Row>
          {note ? <Body muted size={12}>{note}</Body> : null}
        </>
      }
    >
      {view === "mood" ? <MoodView /> : view === "journal" ? <JournalView /> : <MemoryView />}
    </Sheet>
  );
}

function List<T>({ items, label, onDelete }: { items: T[]; label: (item: T) => string; onDelete: (i: number) => void }) {
  const { t } = useTheme();
  return (
    <View style={{ marginTop: 14, gap: 8 }}>
      {items.map((item, i) => (
        <View key={i} style={{ flexDirection: "row", gap: 10, alignItems: "flex-start", backgroundColor: t.surface, borderColor: t.border, borderWidth: 1, borderRadius: 14, padding: 12 }}>
          <Body size={14} style={{ flex: 1 }}>{label(item)}</Body>
          <Btn kind="chip" title="Delete" accessibilityLabel={`Delete ${label(item).slice(0, 40)}`} onPress={() => onDelete(i)} />
        </View>
      ))}
    </View>
  );
}

function MoodView() {
  const { t } = useTheme();
  const { space, updateSpace, settings, markStep } = useAppState();
  const [picked, setPicked] = useState<number | null>(null);
  const [note, setNote] = useState("");
  const [status, setStatus] = useState("");
  const recent = space.moods.slice(0, 14);
  const avg = recent.length ? recent.slice(0, 7).reduce((sum, m) => sum + m.mood, 0) / Math.min(7, recent.length) : 0;
  const save = async () => {
    if (!picked) return;
    const text = note.trim();
    updateSpace((s) => ({ ...s, moods: [{ ts: Date.now(), mood: picked, note: text }, ...s.moods].slice(0, 365) }));
    markStep("mood");
    setPicked(null);
    setNote("");
    setStatus(text && (await crisisCheck(text)) ? crisisText(settings.region) : "Saved.");
  };
  const faces = ["😞", "🙁", "😐", "🙂", "😄"];
  return (
    <View>
      <View style={{ flexDirection: "row", gap: 8 }}>
        {MOODS.map((name, i) => {
          const on = picked === i + 1;
          return (
            <Pressable
              key={name}
              onPress={() => setPicked(i + 1)}
              accessibilityRole="button"
              accessibilityLabel={name}
              accessibilityState={{ selected: on }}
              style={{
                flex: 1, alignItems: "center", paddingVertical: 12, borderRadius: 14, borderWidth: 1,
                borderColor: on ? t.accent : t.border, backgroundColor: on ? t.accentGlow : t.surface,
              }}
            >
              <Body size={22}>{faces[i]}</Body>
              <Body size={11} soft style={{ fontFamily: FONTS.textMedium }}>{name}</Body>
            </Pressable>
          );
        })}
      </View>
      <Field value={note} onChangeText={setNote} maxLength={200} placeholder="Optional: one line about why" accessibilityLabel="Optional note" />
      <Row><Btn kind="primary" title="Save check-in" onPress={() => void save()} disabled={!picked} /></Row>
      {status ? (status === "Saved." ? <Body soft size={13} style={{ marginTop: 8 }}>{status}</Body> : <Alert>{status}</Alert>) : null}
      {recent.length ? (
        <>
          <Heading size={18} style={{ marginTop: 20 }}>{`Recent average: ${MOODS[Math.round(avg) - 1]}`}</Heading>
          <List
            items={recent}
            label={(m) => `${when(m.ts)} · ${MOODS[m.mood - 1]}${m.note ? " · " + m.note : ""}`}
            onDelete={(i) => updateSpace((s) => ({ ...s, moods: s.moods.filter((_, j) => j !== i) }))}
          />
        </>
      ) : null}
    </View>
  );
}

function JournalView() {
  const { space, updateSpace, settings } = useAppState();
  const [text, setText] = useState("");
  const [status, setStatus] = useState("");
  const save = async () => {
    const value = text.trim();
    if (!value) return;
    updateSpace((s) => ({ ...s, journal: [{ ts: Date.now(), text: value }, ...s.journal].slice(0, 500) }));
    setText("");
    setStatus((await crisisCheck(value)) ? crisisText(settings.region) : "Saved.");
  };
  return (
    <View>
      <Field
        multiline
        value={text}
        onChangeText={setText}
        maxLength={4000}
        placeholder="What feels most important to put into words right now?"
        accessibilityLabel="Journal entry"
        style={{ minHeight: 140 }}
      />
      <Row><Btn kind="primary" title="Save entry" onPress={() => void save()} disabled={!text.trim()} /></Row>
      {status ? (status === "Saved." ? <Body soft size={13} style={{ marginTop: 8 }}>{status}</Body> : <Alert>{status}</Alert>) : null}
      <List
        items={space.journal.slice(0, 30)}
        label={(j) => `${when(j.ts)}\n${j.text}`}
        onDelete={(i) => updateSpace((s) => ({ ...s, journal: s.journal.filter((_, k) => k !== i) }))}
      />
    </View>
  );
}

function MemoryView() {
  const { t } = useTheme();
  const { space, updateSpace, settings } = useAppState();
  const [input, setInput] = useState("");
  const [alert, setAlert] = useState("");
  useEffect(() => { setAlert(""); }, [space.memoryOn]);
  const add = async () => {
    const text = input.trim();
    if (!text) return;
    if (space.memory.length >= 20) { setAlert("You can keep up to 20 notes. Delete one to add another."); return; }
    if (await crisisCheck(text)) { setAlert("This note was not saved to memory. " + crisisText(settings.region)); return; }
    updateSpace((s) => ({ ...s, memory: [...s.memory, text] }));
    setInput("");
    setAlert("");
  };
  return (
    <View>
      <View style={{ flexDirection: "row", alignItems: "center", gap: 12, backgroundColor: t.surface, borderColor: t.border, borderWidth: 1, borderRadius: 14, padding: 14 }}>
        <Body style={{ flex: 1, fontFamily: FONTS.textMedium }}>Let Solaceo use these notes in chats</Body>
        <Switch
          value={space.memoryOn}
          onValueChange={(on) => updateSpace((s) => ({ ...s, memoryOn: on }))}
          trackColor={{ true: t.accent, false: t.borderStrong }}
          accessibilityLabel="Let Solaceo use these notes in chats"
        />
      </View>
      <Body muted size={13} style={{ marginTop: 8 }}>
        {space.memoryOn
          ? "On. These notes are sent with each message, safety-checked first, and are not kept on the server."
          : "Off. Nothing here is sent to Solaceo."}
      </Body>
      {alert ? <Alert>{alert}</Alert> : null}
      <Field
        value={input}
        onChangeText={setInput}
        maxLength={200}
        placeholder="For example: a short walk helps when my head is loud"
        accessibilityLabel="New note"
        onSubmitEditing={() => void add()}
      />
      <Row><Btn kind="primary" title="Add note" onPress={() => void add()} disabled={!input.trim()} /></Row>
      <List items={space.memory} label={(m) => m} onDelete={(i) => updateSpace((s) => ({ ...s, memory: s.memory.filter((_, k) => k !== i) }))} />
    </View>
  );
}
