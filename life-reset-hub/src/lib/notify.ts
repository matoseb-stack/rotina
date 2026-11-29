import { create } from "zustand";
import { uid } from "@/lib/utils";

export interface Toast {
  id: string;
  title: string;
  body?: string;
  icon?: string;
}

interface ToastState {
  toasts: Toast[];
  push: (t: Omit<Toast, "id">) => void;
  dismiss: (id: string) => void;
}

export const useToasts = create<ToastState>()((set) => ({
  toasts: [],
  push: (t) => {
    const id = uid();
    set((s) => ({ toasts: [...s.toasts.slice(-3), { ...t, id }] }));
    window.setTimeout(() => set((s) => ({ toasts: s.toasts.filter((x) => x.id !== id) })), 6000);
  },
  dismiss: (id) => set((s) => ({ toasts: s.toasts.filter((x) => x.id !== id) })),
}));

export const notificationsSupported = () => typeof window !== "undefined" && "Notification" in window;

export async function requestNotificationPermission(): Promise<boolean> {
  if (!notificationsSupported()) return false;
  if (Notification.permission === "granted") return true;
  if (Notification.permission === "denied") return false;
  return (await Notification.requestPermission()) === "granted";
}

/** Mostra um aviso dentro do app e, se permitido, uma notificação do sistema. */
export function notify(title: string, body?: string, icon?: string, system = true) {
  useToasts.getState().push({ title, body, icon });
  if (system && notificationsSupported() && Notification.permission === "granted") {
    try {
      new Notification(title, { body, icon: "./favicon.svg", tag: title });
    } catch {
      /* alguns navegadores móveis só permitem via service worker */
    }
  }
}

let ctx: AudioContext | null = null;
/** Toque curto sintetizado (sem arquivo de áudio). */
export function chime(kind: "focus" | "break" = "focus") {
  try {
    ctx ??= new AudioContext();
    const notes = kind === "focus" ? [880, 1175, 1568] : [784, 659];
    notes.forEach((f, i) => {
      const o = ctx!.createOscillator();
      const g = ctx!.createGain();
      o.type = "sine";
      o.frequency.value = f;
      const t = ctx!.currentTime + i * 0.18;
      g.gain.setValueAtTime(0.0001, t);
      g.gain.exponentialRampToValueAtTime(0.18, t + 0.02);
      g.gain.exponentialRampToValueAtTime(0.0001, t + 0.35);
      o.connect(g).connect(ctx!.destination);
      o.start(t);
      o.stop(t + 0.4);
    });
  } catch {
    /* áudio indisponível */
  }
}
