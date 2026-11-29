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
      set: (patch) => set(patch),
    }),
    { name: "lrh-settings", version: 1 },
  ),
);
