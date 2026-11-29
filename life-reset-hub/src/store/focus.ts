import { create } from "zustand";
import { persist } from "zustand/middleware";

/**
 * Cronômetro de foco global (estilo Pomodoro): continua contando ao trocar de página
 * e aparece em miniatura na barra lateral, como no Logic Academy.
 */
export type FocusPhase = "focus" | "break";

interface FocusState {
  focusMin: number;
  breakMin: number;
  phase: FocusPhase;
  total: number; // segundos da fase atual
  left: number; // segundos restantes quando pausado
  endAt: number | null; // timestamp quando rodando
  topic: string;
  cycles: number; // focos concluídos hoje (contagem simples)
  autoBreak: boolean;
  setDurations: (focusMin: number, breakMin?: number) => void;
  setTopic: (t: string) => void;
  start: () => void;
  pause: () => void;
  reset: () => void;
  /** Chamado pelo relógio global; devolve a fase concluída (se terminou). */
  tick: () => FocusPhase | null;
  skip: () => void;
}

const remaining = (s: Pick<FocusState, "endAt" | "left">) => (s.endAt ? Math.max(0, Math.round((s.endAt - Date.now()) / 1000)) : s.left);

export const useFocus = create<FocusState>()(
  persist(
    (set, get) => ({
      focusMin: 25,
      breakMin: 5,
      phase: "focus",
      total: 25 * 60,
      left: 25 * 60,
      endAt: null,
      topic: "",
      cycles: 0,
      autoBreak: true,
      setDurations: (focusMin, breakMin = get().breakMin) =>
        set((s) => ({ focusMin, breakMin, endAt: null, phase: "focus", total: focusMin * 60, left: focusMin * 60, cycles: s.cycles })),
      setTopic: (topic) => set({ topic }),
      start: () => set((s) => ({ endAt: Date.now() + s.left * 1000 })),
      pause: () => set((s) => ({ left: remaining(s), endAt: null })),
      reset: () => set((s) => ({ endAt: null, phase: "focus", total: s.focusMin * 60, left: s.focusMin * 60 })),
      skip: () =>
        set((s) => {
          const next: FocusPhase = s.phase === "focus" ? "break" : "focus";
          const total = (next === "focus" ? s.focusMin : s.breakMin) * 60;
          return { phase: next, total, left: total, endAt: null };
        }),
      tick: () => {
        const s = get();
        if (!s.endAt) return null;
        const left = remaining(s);
        if (left > 0) return null;
        const done = s.phase;
        const next: FocusPhase = done === "focus" ? "break" : "focus";
        const total = (next === "focus" ? s.focusMin : s.breakMin) * 60;
        set({
          phase: next,
          total,
          left: total,
          endAt: done === "focus" && s.autoBreak ? Date.now() + total * 1000 : null,
          cycles: done === "focus" ? s.cycles + 1 : s.cycles,
        });
        return done;
      },
    }),
    { name: "lrh-focus", version: 1 },
  ),
);

export const focusRemaining = remaining;
