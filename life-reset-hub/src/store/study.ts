import { create } from "zustand";
import { persist } from "zustand/middleware";
import { dayKey, uid } from "@/lib/utils";

export interface StudySession {
  id: string;
  day: string;
  minutes: number;
  topic: string;
  at: string;
}

export interface StudyTask {
  id: string;
  title: string;
  done: boolean;
}

interface StudyState {
  sessions: StudySession[];
  tasks: StudyTask[];
  logSession: (minutes: number, topic: string) => void;
  removeSession: (id: string) => void;
  addTask: (title: string) => void;
  toggleTask: (id: string) => void;
  removeTask: (id: string) => void;
  clearAll: () => void;
}

export const useStudy = create<StudyState>()(
  persist(
    (set) => ({
      sessions: [],
      tasks: [],
      logSession: (minutes, topic) =>
        set((s) => ({ sessions: [{ id: uid(), day: dayKey(), minutes, topic, at: new Date().toISOString() }, ...s.sessions] })),
      removeSession: (id) => set((s) => ({ sessions: s.sessions.filter((x) => x.id !== id) })),
      addTask: (title) => set((s) => ({ tasks: [...s.tasks, { id: uid(), title, done: false }] })),
      toggleTask: (id) => set((s) => ({ tasks: s.tasks.map((t) => (t.id === id ? { ...t, done: !t.done } : t)) })),
      removeTask: (id) => set((s) => ({ tasks: s.tasks.filter((t) => t.id !== id) })),
      clearAll: () => set({ sessions: [], tasks: [] }),
    }),
    { name: "lrh-study", version: 1 },
  ),
);

/** Sequência de dias seguidos (até hoje ou ontem) com ao menos uma sessão. */
export function studyStreak(sessions: StudySession[], today = new Date()): number {
  const days = new Set(sessions.map((s) => s.day));
  let streak = 0;
  const d = new Date(today);
  if (!days.has(dayKey(d))) d.setDate(d.getDate() - 1);
  while (days.has(dayKey(d))) {
    streak++;
    d.setDate(d.getDate() - 1);
  }
  return streak;
}
