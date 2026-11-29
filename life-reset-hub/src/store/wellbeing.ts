import { create } from "zustand";
import { persist } from "zustand/middleware";
import { dayKey } from "@/lib/utils";

export interface SleepEntry {
  bed: string; // "HH:MM"
  wake: string;
  quality: number; // 1-5
  hours: number;
}

export interface MoodEntry {
  mood: number; // 1-5
  energy: number; // 1-5
  tags: string[];
  gratitude: string;
  note: string;
}

export interface BodyEntry {
  day: string;
  weightKg: number;
  waistCm?: number;
  bodyFatPct?: number;
}

interface WellbeingState {
  sleep: Record<string, SleepEntry>; // dia em que acordou
  sleepGoal: number;
  mood: Record<string, MoodEntry>;
  body: BodyEntry[];
  goalWeightKg: number | null;
  logSleep: (e: Omit<SleepEntry, "hours">, day?: string) => void;
  removeSleep: (day: string) => void;
  setSleepGoal: (h: number) => void;
  logMood: (e: MoodEntry, day?: string) => void;
  logBody: (e: BodyEntry) => void;
  removeBody: (day: string) => void;
  setGoalWeight: (kg: number | null) => void;
  clearAll: () => void;
}

export function sleepHours(bed: string, wake: string): number {
  const [bh, bm] = bed.split(":").map(Number);
  const [wh, wm] = wake.split(":").map(Number);
  let mins = wh * 60 + wm - (bh * 60 + bm);
  if (mins <= 0) mins += 24 * 60;
  return Math.round((mins / 60) * 10) / 10;
}

export const useWellbeing = create<WellbeingState>()(
  persist(
    (set) => ({
      sleep: {},
      sleepGoal: 8,
      mood: {},
      body: [],
      goalWeightKg: null,
      logSleep: (e, day = dayKey()) => set((s) => ({ sleep: { ...s.sleep, [day]: { ...e, hours: sleepHours(e.bed, e.wake) } } })),
      removeSleep: (day) => set((s) => { const n = { ...s.sleep }; delete n[day]; return { sleep: n }; }),
      setSleepGoal: (sleepGoal) => set({ sleepGoal }),
      logMood: (e, day = dayKey()) => set((s) => ({ mood: { ...s.mood, [day]: e } })),
      logBody: (e) => set((s) => ({ body: [...s.body.filter((b) => b.day !== e.day), e].sort((a, b) => a.day.localeCompare(b.day)) })),
      removeBody: (day) => set((s) => ({ body: s.body.filter((b) => b.day !== day) })),
      setGoalWeight: (goalWeightKg) => set({ goalWeightKg }),
      clearAll: () => set({ sleep: {}, mood: {}, body: [], goalWeightKg: null }),
    }),
    { name: "lrh-wellbeing", version: 1 },
  ),
);

export const MOODS = [
  { v: 1, emoji: "😣", label: "Péssimo" },
  { v: 2, emoji: "😕", label: "Ruim" },
  { v: 3, emoji: "😐", label: "Ok" },
  { v: 4, emoji: "🙂", label: "Bem" },
  { v: 5, emoji: "😄", label: "Ótimo" },
];

export const MOOD_TAGS = ["Produtivo", "Ansioso", "Cansado", "Motivado", "Estressado", "Calmo", "Focado", "Sociável", "Dor/doente", "Grato"];
