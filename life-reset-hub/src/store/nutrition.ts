import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { FoodEntry, WaterEntry } from "@/types";
import { dayKey, uid } from "@/lib/utils";

interface NutritionState {
  water: Record<string, WaterEntry[]>;
  foods: Record<string, FoodEntry[]>;
  addWater: (ml: number, day?: string) => void;
  undoWater: (day?: string) => void;
  removeWater: (id: string, day?: string) => void;
  addFood: (f: Omit<FoodEntry, "id" | "at"> & { at?: string }, day?: string) => void;
  updateFood: (id: string, patch: Partial<FoodEntry>, day?: string) => void;
  removeFood: (id: string, day?: string) => void;
  clearAll: () => void;
}

export const useNutrition = create<NutritionState>()(
  persist(
    (set) => ({
      water: {},
      foods: {},
      addWater: (ml, day = dayKey()) =>
        set((s) => ({ water: { ...s.water, [day]: [...(s.water[day] ?? []), { id: uid(), ml, at: new Date().toISOString() }] } })),
      undoWater: (day = dayKey()) => set((s) => ({ water: { ...s.water, [day]: (s.water[day] ?? []).slice(0, -1) } })),
      removeWater: (id, day = dayKey()) =>
        set((s) => ({ water: { ...s.water, [day]: (s.water[day] ?? []).filter((w) => w.id !== id) } })),
      addFood: (f, day = dayKey()) =>
        set((s) => ({ foods: { ...s.foods, [day]: [...(s.foods[day] ?? []), { ...f, id: uid(), at: f.at ?? new Date().toISOString() }] } })),
      updateFood: (id, patch, day = dayKey()) =>
        set((s) => ({ foods: { ...s.foods, [day]: (s.foods[day] ?? []).map((x) => (x.id === id ? { ...x, ...patch } : x)) } })),
      removeFood: (id, day = dayKey()) =>
        set((s) => ({ foods: { ...s.foods, [day]: (s.foods[day] ?? []).filter((x) => x.id !== id) } })),
      clearAll: () => set({ water: {}, foods: {} }),
    }),
    { name: "lrh-nutrition", version: 1 },
  ),
);

export const sumMacros = (list: FoodEntry[]) =>
  list.reduce(
    (a, f) => ({ kcal: a.kcal + f.kcal, proteinG: a.proteinG + f.proteinG, carbsG: a.carbsG + f.carbsG, fatG: a.fatG + f.fatG }),
    { kcal: 0, proteinG: 0, carbsG: 0, fatG: 0 },
  );

/** Referências estáveis para seletores (evita re-render infinito com `?? []`). */
export const EMPTY_FOODS: FoodEntry[] = [];
export const EMPTY_WATER: WaterEntry[] = [];
