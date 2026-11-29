import { create } from "zustand";
import { persist } from "zustand/middleware";
import { dayKey, uid } from "@/lib/utils";

export type TaskCategory = "saude" | "estudo" | "treino" | "trabalho" | "casa" | "lazer" | "outro";

export interface RoutineTask {
  id: string;
  title: string;
  emoji: string;
  time: string; // "HH:MM"
  durationMin: number;
  days: number[]; // 0 = dom … 6 = sáb
  category: TaskCategory;
  remind: boolean;
}

export interface Habit {
  id: string;
  name: string;
  emoji: string;
  color: string; // token
  target: number; // vezes por dia
  unit: string; // "vez", "copo", "página"…
  days: number[];
  createdAt: string;
  archived?: boolean;
}

interface RoutineState {
  tasks: RoutineTask[];
  taskDone: Record<string, string[]>; // dayKey → ids
  habits: Habit[];
  habitLog: Record<string, Record<string, number>>; // dayKey → habitId → quantidade
  seeded: boolean;
  upsertTask: (t: RoutineTask) => void;
  removeTask: (id: string) => void;
  toggleTask: (id: string, day?: string) => void;
  upsertHabit: (h: Habit) => void;
  removeHabit: (id: string) => void;
  bumpHabit: (id: string, delta: number, day?: string) => void;
  seed: (tasks: RoutineTask[], habits: Habit[]) => void;
  clearAll: () => void;
}

export const useRoutine = create<RoutineState>()(
  persist(
    (set) => ({
      tasks: [],
      taskDone: {},
      habits: [],
      habitLog: {},
      seeded: false,
      upsertTask: (t) =>
        set((s) => ({ tasks: (s.tasks.some((x) => x.id === t.id) ? s.tasks.map((x) => (x.id === t.id ? t : x)) : [...s.tasks, t]).sort((a, b) => a.time.localeCompare(b.time)) })),
      removeTask: (id) => set((s) => ({ tasks: s.tasks.filter((t) => t.id !== id) })),
      toggleTask: (id, day = dayKey()) =>
        set((s) => {
          const cur = s.taskDone[day] ?? [];
          return { taskDone: { ...s.taskDone, [day]: cur.includes(id) ? cur.filter((x) => x !== id) : [...cur, id] } };
        }),
      upsertHabit: (h) => set((s) => ({ habits: s.habits.some((x) => x.id === h.id) ? s.habits.map((x) => (x.id === h.id ? h : x)) : [...s.habits, h] })),
      removeHabit: (id) => set((s) => ({ habits: s.habits.filter((h) => h.id !== id) })),
      bumpHabit: (id, delta, day = dayKey()) =>
        set((s) => {
          const log = { ...(s.habitLog[day] ?? {}) };
          log[id] = Math.max(0, (log[id] ?? 0) + delta);
          return { habitLog: { ...s.habitLog, [day]: log } };
        }),
      seed: (tasks, habits) => set({ tasks, habits, seeded: true }),
      clearAll: () => set({ tasks: [], taskDone: {}, habits: [], habitLog: {}, seeded: false }),
    }),
    { name: "lrh-routine", version: 1 },
  ),
);

export const EMPTY_IDS: string[] = [];
export const EMPTY_LOG: Record<string, number> = {};

export const isHabitDone = (h: Habit, log: Record<string, number> | undefined) => (log?.[h.id] ?? 0) >= h.target;

/** Sequência de dias (programados) em que o hábito foi cumprido, contando até hoje/ontem. */
export function habitStreak(h: Habit, logs: Record<string, Record<string, number>>, today = new Date()): number {
  let streak = 0;
  const d = new Date(today);
  if (!isHabitDone(h, logs[dayKey(d)])) d.setDate(d.getDate() - 1);
  for (let i = 0; i < 400; i++) {
    if (h.days.includes(d.getDay())) {
      if (!isHabitDone(h, logs[dayKey(d)])) break;
      streak++;
    }
    if (dayKey(d) < h.createdAt.slice(0, 10)) break;
    d.setDate(d.getDate() - 1);
  }
  return streak;
}

export const ALL_DAYS = [0, 1, 2, 3, 4, 5, 6];
export const WEEKDAYS_ONLY = [1, 2, 3, 4, 5];

export const CATEGORY_INFO: Record<TaskCategory, { label: string; color: string }> = {
  saude: { label: "Saúde", color: "success" },
  estudo: { label: "Estudo", color: "primary" },
  treino: { label: "Treino", color: "danger" },
  trabalho: { label: "Trabalho", color: "secondary" },
  casa: { label: "Casa", color: "warning" },
  lazer: { label: "Lazer", color: "fat" },
  outro: { label: "Outro", color: "rest" },
};

/** Rotina e hábitos iniciais, montados a partir da triagem. */
export function starterRoutine(opts: { wakeHour: number; sleepHour: number; studyDays: number[]; studyMinutes: number }) {
  const hh = (h: number, m = 0) => `${String(((h % 24) + 24) % 24).padStart(2, "0")}:${String(m).padStart(2, "0")}`;
  const now = new Date().toISOString();
  const t = (title: string, emoji: string, time: string, durationMin: number, category: TaskCategory, days = ALL_DAYS, remind = true): RoutineTask => ({ id: uid(), title, emoji, time, durationMin, category, days, remind });
  const tasks: RoutineTask[] = [
    t("Acordar e beber 1 copo de água", "💧", hh(opts.wakeHour), 5, "saude"),
    t("Arrumar a cama", "🛏️", hh(opts.wakeHour, 10), 5, "casa"),
    t("Café da manhã com proteína", "🍳", hh(opts.wakeHour, 30), 20, "saude"),
    t("Estudar no Logic Academy", "📚", hh(opts.wakeHour + 2), opts.studyMinutes, "estudo", opts.studyDays),
    t("Treino do dia", "🏋️", hh(18), 60, "treino", [1, 2, 3, 4, 5]),
    t("Planejar o dia seguinte", "📝", hh(opts.sleepHour - 1, 30), 10, "outro"),
    t("Desligar telas e ler", "📖", hh(opts.sleepHour - 1), 30, "lazer"),
  ];
  const h = (name: string, emoji: string, color: string, target = 1, unit = "vez", days = ALL_DAYS): Habit => ({ id: uid(), name, emoji, color, target, unit, days, createdAt: now });
  const habits: Habit[] = [
    h("Ler", "📖", "primary", 10, "páginas"),
    h("Meditar / respirar", "🧘", "fat"),
    h("Sem redes sociais antes das 10h", "📵", "warning"),
    h("10 mil passos", "🚶", "success"),
  ];
  return { tasks: tasks.sort((a, b) => a.time.localeCompare(b.time)), habits };
}
