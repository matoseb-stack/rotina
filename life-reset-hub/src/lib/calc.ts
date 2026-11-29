import type {
  ActivityLevel, BodyProfile, CalorieStrategy, FitnessGoal, FitnessGoals, MacroPreset, NutritionGoals,
} from "@/types";

export const ACTIVITY_FACTOR: Record<ActivityLevel, number> = {
  sedentary: 1.2,
  light: 1.375,
  moderate: 1.55,
  active: 1.725,
  very_active: 1.9,
};

/** Taxa metabólica basal — equação de Mifflin-St Jeor. */
export function bmr(b: BodyProfile): number {
  const base = 10 * b.weightKg + 6.25 * b.heightCm - 5 * b.age;
  return b.sex === "male" ? base + 5 : base - 161;
}

/** Gasto energético diário total. */
export function tdee(b: BodyProfile): number {
  return bmr(b) * ACTIVITY_FACTOR[b.activity];
}

export function strategyForGoal(goal: FitnessGoal): CalorieStrategy {
  if (goal === "weight_loss" || goal === "recomposition") return "deficit";
  if (goal === "hypertrophy") return "surplus";
  return "maintenance";
}

const STRATEGY_FACTOR: Record<CalorieStrategy, number> = {
  deficit: 0.8, // ~20% abaixo do gasto
  maintenance: 1,
  surplus: 1.1, // ~10% acima do gasto (superávit "limpo")
};

/** Proteína em g/kg conforme objetivo. */
const PROTEIN_PER_KG: Record<FitnessGoal, number> = {
  hypertrophy: 2.0,
  weight_loss: 2.2,
  recomposition: 2.2,
  conditioning: 1.6,
  health: 1.6,
};

export function targetKcal(b: BodyProfile, strategy: CalorieStrategy, goal: FitnessGoal): number {
  let factor = STRATEGY_FACTOR[strategy];
  if (goal === "recomposition" && strategy === "deficit") factor = 0.9; // déficit leve
  const kcal = tdee(b) * factor;
  const floor = b.sex === "male" ? 1500 : 1200;
  return Math.round(Math.max(kcal, floor) / 10) * 10;
}

export function macrosFor(
  kcal: number, b: BodyProfile, goal: FitnessGoal, preset: MacroPreset,
): { proteinG: number; carbsG: number; fatG: number } {
  let proteinG = PROTEIN_PER_KG[goal] * b.weightKg;
  let fatG = 0.9 * b.weightKg;
  if (preset === "high_protein") proteinG = Math.max(proteinG, 2.4 * b.weightKg);
  if (preset === "low_carb") fatG = (kcal * 0.4) / 9;
  if (preset === "balanced") fatG = (kcal * 0.27) / 9;

  let carbsKcal = kcal - proteinG * 4 - fatG * 9;
  if (preset === "low_carb") carbsKcal = Math.min(carbsKcal, kcal * 0.2);
  // Ajuste para garantir um mínimo de carboidratos.
  if (carbsKcal < 400) {
    carbsKcal = 400;
    fatG = Math.max(30, (kcal - proteinG * 4 - carbsKcal) / 9);
  }
  return {
    proteinG: Math.round(proteinG),
    carbsG: Math.round(carbsKcal / 4),
    fatG: Math.round(fatG),
  };
}

/**
 * Meta diária de água: 35 ml/kg + extra pela frequência de treino
 * (~500 ml por sessão, distribuídos na semana) + ajuste pelo nível de atividade.
 */
export function waterGoalMl(b: BodyProfile, f: FitnessGoals): number {
  const base = 35 * b.weightKg;
  const training = (f.daysPerWeek * 500 * (f.minutesPerSession / 60)) / 7;
  const activityBonus = b.activity === "active" ? 250 : b.activity === "very_active" ? 500 : 0;
  return Math.round((base + training + activityBonus) / 50) * 50;
}

export function recalcNutrition(
  b: BodyProfile, f: FitnessGoals, current: NutritionGoals,
): NutritionGoals {
  const kcal = current.manualKcal ? current.kcal : targetKcal(b, current.strategy, f.goal);
  const macros = current.manualKcal && current.macroPreset === "custom"
    ? { proteinG: current.proteinG, carbsG: current.carbsG, fatG: current.fatG }
    : macrosFor(kcal, b, f.goal, current.macroPreset === "custom" ? "balanced" : current.macroPreset);
  return {
    ...current,
    kcal,
    ...macros,
    waterMl: current.manualWater ? current.waterMl : waterGoalMl(b, f),
  };
}

export function bmi(b: BodyProfile): number {
  const m = b.heightCm / 100;
  return b.weightKg / (m * m);
}

/**
 * Quanto de água "deveria" ter sido bebido até agora para chegar à meta
 * distribuindo de forma linear entre a hora de acordar e 1h antes de dormir.
 */
export function waterPace(goalMl: number, wakeHour: number, sleepHour: number, now = new Date()): number {
  const end = (sleepHour <= wakeHour ? sleepHour + 24 : sleepHour) - 1;
  let h = now.getHours() + now.getMinutes() / 60;
  if (h < wakeHour && sleepHour <= wakeHour) h += 24;
  if (h <= wakeHour) return 0;
  if (h >= end) return goalMl;
  return Math.round((goalMl * (h - wakeHour)) / (end - wakeHour));
}

export const kcalFromMacros = (p: number, c: number, f: number) => Math.round(p * 4 + c * 4 + f * 9);
