import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { Profile } from "@/types";
import { recalcNutrition, strategyForGoal } from "@/lib/calc";

export const LOGIC_ACADEMY_URL = (import.meta.env.VITE_LOGIC_ACADEMY_URL as string | undefined) || "https://logicacademy.web.app";

export const defaultProfile = (): Profile => {
  const body = { name: "", sex: "male" as const, age: 28, weightKg: 75, heightCm: 175, activity: "moderate" as const };
  const fitness = { goal: "hypertrophy" as const, level: "beginner" as const, daysPerWeek: 4, minutesPerSession: 60, place: "gym" as const };
  const nutrition = recalcNutrition(body, fitness, {
    strategy: strategyForGoal(fitness.goal), macroPreset: "balanced",
    kcal: 0, proteinG: 0, carbsG: 0, fatG: 0, waterMl: 0,
    manualKcal: false, manualWater: false, wakeHour: 7, sleepHour: 23,
  });
  return {
    body,
    study: { focus: "", hoursPerWeek: 7, studyDays: [1, 2, 3, 4, 5], dailyMinutes: 60, streakGoal: 30, logicAcademyUrl: LOGIC_ACADEMY_URL },
    fitness,
    nutrition,
    completedAt: null,
  };
};

interface ProfileState {
  profile: Profile;
  save: (p: Profile) => void;
  update: (fn: (p: Profile) => Profile) => void;
  reset: () => void;
}

export const useProfile = create<ProfileState>()(
  persist(
    (set) => ({
      profile: defaultProfile(),
      save: (profile) => set({ profile }),
      update: (fn) => set((s) => ({ profile: fn(s.profile) })),
      reset: () => set({ profile: defaultProfile() }),
    }),
    {
      name: "lrh-profile",
      version: 2,
      // v2: endereço padrão do Logic Academy para quem ainda não tinha configurado.
      migrate: (state, version) => {
        const st = state as ProfileState;
        if (version < 2 && st?.profile && !st.profile.study.logicAcademyUrl) st.profile.study.logicAcademyUrl = LOGIC_ACADEMY_URL;
        return st;
      },
    },
  ),
);
