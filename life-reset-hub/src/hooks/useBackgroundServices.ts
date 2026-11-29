import { useEffect, useRef } from "react";
import { useFocus } from "@/store/focus";
import { useStudy } from "@/store/study";
import { useRoutine } from "@/store/routine";
import { useNutrition } from "@/store/nutrition";
import { useProfile } from "@/store/profile";
import { useSettings } from "@/store/settings";
import { chime, notify } from "@/lib/notify";
import { dayKey } from "@/lib/utils";

const hhmm = (d: Date) => `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;

/**
 * Serviços que rodam enquanto o app está aberto:
 *  - relógio do cronômetro de foco (registra a sessão de estudo ao terminar);
 *  - lembretes das tarefas da rotina no horário;
 *  - lembrete periódico de água dentro do horário acordado.
 */
export function useBackgroundServices() {
  const notified = useRef<Set<string>>(new Set());
  const lastWaterReminder = useRef<number>(Date.now());

  useEffect(() => {
    const id = window.setInterval(() => {
      const done = useFocus.getState().tick();
      if (!done) return;
      const { focusMin, topic, breakMin } = useFocus.getState();
      const sound = useSettings.getState().focusSound;
      if (done === "focus") {
        useStudy.getState().logSession(focusMin, topic || "Sessão de foco");
        if (sound) chime("focus");
        notify("Foco concluído! 🎉", `${focusMin} min registrados. Pausa de ${breakMin} min.`, "⏱️");
        try { navigator.vibrate?.([200, 100, 200]); } catch { /* sem vibração */ }
      } else {
        if (sound) chime("break");
        notify("Pausa terminou", "Bora para o próximo bloco de foco?", "☕");
      }
    }, 500);
    return () => window.clearInterval(id);
  }, []);

  useEffect(() => {
    const check = () => {
      const now = new Date();
      const s = useSettings.getState();
      const day = dayKey(now);
      const time = hhmm(now);

      if (s.routineReminders) {
        const { tasks, taskDone } = useRoutine.getState();
        for (const t of tasks) {
          const key = `${day}|${t.id}`;
          if (!t.remind || !t.days.includes(now.getDay()) || t.time !== time || notified.current.has(key)) continue;
          if ((taskDone[day] ?? []).includes(t.id)) continue;
          notified.current.add(key);
          notify(`${t.emoji} ${t.title}`, `Agora · ${t.time}${t.durationMin ? ` · ${t.durationMin} min` : ""}`, t.emoji, s.notify);
        }
      }

      if (s.waterEveryMin > 0) {
        const { wakeHour, sleepHour, waterMl } = useProfile.getState().profile.nutrition;
        const h = now.getHours();
        const awake = sleepHour > wakeHour ? h >= wakeHour && h < sleepHour - 1 : h >= wakeHour || h < sleepHour - 1;
        const entries = useNutrition.getState().water[day] ?? [];
        const total = entries.reduce((a, e) => a + e.ml, 0);
        const last = entries.length ? new Date(entries[entries.length - 1].at).getTime() : 0;
        const gap = s.waterEveryMin * 60_000;
        if (awake && total < waterMl && Date.now() - Math.max(last, lastWaterReminder.current) >= gap) {
          lastWaterReminder.current = Date.now();
          notify("Hora de beber água 💧", `Faltam ${Math.max(0, waterMl - total)} ml para a meta de hoje.`, "💧", s.notify);
        }
      }
    };
    check();
    const id = window.setInterval(check, 20_000);
    return () => window.clearInterval(id);
  }, []);
}
