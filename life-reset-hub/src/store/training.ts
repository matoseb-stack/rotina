import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { DayPlan, WeekPlan, Workout } from "@/types";
import { emptyWeek, TEMPLATES } from "@/data/templates";
import { uid } from "@/lib/utils";

interface DoneLog {
  workouts: string[];
  cardio: string[];
}

interface TrainingState {
  workouts: Workout[];
  week: WeekPlan;
  templateId: string | null;
  done: Record<string, DoneLog>; // por dayKey
  applyTemplate: (templateId: string) => void;
  upsertWorkout: (w: Workout) => void;
  deleteWorkout: (id: string) => void;
  setDay: (day: number, fn: (d: DayPlan) => DayPlan) => void;
  toggleDone: (dayKey: string, kind: "workouts" | "cardio", id: string) => void;
  clearAll: () => void;
}

export const useTraining = create<TrainingState>()(
  persist(
    (set) => ({
      workouts: [],
      week: emptyWeek(),
      templateId: null,
      done: {},
      applyTemplate: (templateId) => {
        const t = TEMPLATES.find((x) => x.id === templateId);
        if (!t) return;
        const workouts: Workout[] = t.workouts.map((w) => ({ ...w, id: uid(), items: w.items.map((i) => ({ ...i })) }));
        const week: WeekPlan = t.schedule.map((s) =>
          s === "rest"
            ? { rest: true, workoutIds: [], cardio: [] }
            : {
                rest: false,
                workoutIds: (s.w ?? []).map((i) => workouts[i].id),
                cardio: (s.cardio ?? []).map((c) => ({ cardioId: c.id, durationMin: c.min })),
              },
        );
        set({ workouts, week, templateId });
      },
      upsertWorkout: (w) =>
        set((s) => ({
          workouts: s.workouts.some((x) => x.id === w.id) ? s.workouts.map((x) => (x.id === w.id ? w : x)) : [...s.workouts, w],
        })),
      deleteWorkout: (id) =>
        set((s) => ({
          workouts: s.workouts.filter((w) => w.id !== id),
          week: s.week.map((d) => ({ ...d, workoutIds: d.workoutIds.filter((x) => x !== id) })),
        })),
      setDay: (day, fn) => set((s) => ({ week: s.week.map((d, i) => (i === day ? fn(d) : d)) })),
      toggleDone: (dayKey, kind, id) =>
        set((s) => {
          const cur = s.done[dayKey] ?? { workouts: [], cardio: [] };
          const list = cur[kind].includes(id) ? cur[kind].filter((x) => x !== id) : [...cur[kind], id];
          return { done: { ...s.done, [dayKey]: { ...cur, [kind]: list } } };
        }),
      clearAll: () => set({ workouts: [], week: emptyWeek(), templateId: null, done: {} }),
    }),
    { name: "lrh-training", version: 1 },
  ),
);
