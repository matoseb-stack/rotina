import { create } from "zustand";
import { persist } from "zustand/middleware";

export type ThemePref = "light" | "dark" | "system";

interface SettingsState {
  theme: ThemePref;
  /** Chave pessoal da Anthropic usada direto do navegador (opcional, modo "traga sua chave"). */
  anthropicKey: string;
  /** URL base da API (vazio = mesmo domínio). */
  apiBase: string;
  usdaKey: string;
  sidebarCollapsed: boolean;
  /** Seções da barra lateral recolhidas. */
  closedGroups: string[];
  /** Lembretes (notificações do navegador enquanto o app está aberto). */
  notify: boolean;
  waterEveryMin: number; // 0 = desligado
  routineReminders: boolean;
  focusSound: boolean;
  set: (patch: Partial<Omit<SettingsState, "set">>) => void;
}

export const useSettings = create<SettingsState>()(
  persist(
    (set) => ({
      theme: "system",
      anthropicKey: "",
      apiBase: (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "",
      usdaKey: "",
      sidebarCollapsed: false,
      closedGroups: [],
      notify: false,
      waterEveryMin: 90,
      routineReminders: true,
      focusSound: true,
      set: (patch) => set(patch),
    }),
    { name: "lrh-settings", version: 1 },
  ),
);
