import type { ActivityLevel, CalorieStrategy, FitnessGoal, FitnessLevel, MacroPreset, MealSlot, TrainingPlace } from "@/types";

export const ACTIVITY_LABEL: Record<ActivityLevel, { title: string; desc: string }> = {
  sedentary: { title: "Sedentário", desc: "Trabalho sentado, pouco movimento" },
  light: { title: "Levemente ativo", desc: "Caminhadas, 1–2 treinos/semana" },
  moderate: { title: "Moderado", desc: "3–4 treinos/semana" },
  active: { title: "Ativo", desc: "5–6 treinos/semana ou trabalho físico" },
  very_active: { title: "Muito ativo", desc: "Treino 2×/dia ou atleta" },
};

export const GOAL_LABEL: Record<FitnessGoal, { title: string; desc: string; emoji: string }> = {
  hypertrophy: { title: "Hipertrofia", desc: "Ganhar massa muscular", emoji: "💪" },
  weight_loss: { title: "Emagrecimento", desc: "Perder peso e gordura", emoji: "🔥" },
  recomposition: { title: "Recomposição", desc: "Perder gordura e ganhar músculo", emoji: "⚖️" },
  conditioning: { title: "Condicionamento", desc: "Fôlego, corrida e resistência", emoji: "🏃" },
  health: { title: "Saúde e bem-estar", desc: "Disposição e qualidade de vida", emoji: "🌿" },
};

export const LEVEL_LABEL: Record<FitnessLevel, string> = { beginner: "Iniciante", intermediate: "Intermediário", advanced: "Avançado" };
export const PLACE_LABEL: Record<TrainingPlace, string> = { gym: "Academia", home: "Em casa", outdoor: "Ao ar livre" };

export const STRATEGY_LABEL: Record<CalorieStrategy, { title: string; desc: string }> = {
  deficit: { title: "Déficit calórico", desc: "Comer menos do que gasta → perder gordura" },
  maintenance: { title: "Manutenção", desc: "Manter o peso, melhorar composição" },
  surplus: { title: "Superávit calórico", desc: "Comer um pouco mais → ganhar massa" },
};

export const MACRO_LABEL: Record<MacroPreset, { title: string; desc: string }> = {
  balanced: { title: "Equilibrada", desc: "Proteína alta, ~27% gordura, resto carboidrato" },
  high_protein: { title: "Alta proteína", desc: "2,4 g/kg de proteína — saciedade e massa magra" },
  low_carb: { title: "Low carb", desc: "Até 20% de carboidratos, mais gordura" },
  custom: { title: "Personalizada", desc: "Defina gramas manualmente" },
};

export const SLOT_LABEL: Record<MealSlot, string> = {
  breakfast: "Café da manhã",
  lunch: "Almoço",
  snack: "Lanche",
  dinner: "Jantar",
  other: "Outros",
};

export function slotForNow(d = new Date()): MealSlot {
  const h = d.getHours();
  if (h < 10) return "breakfast";
  if (h < 15) return "lunch";
  if (h < 18) return "snack";
  if (h < 23) return "dinner";
  return "other";
}
