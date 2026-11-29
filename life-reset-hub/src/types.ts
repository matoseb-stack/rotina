// Tipos de domínio compartilhados pelo app.

export type Sex = "male" | "female";
export type ActivityLevel = "sedentary" | "light" | "moderate" | "active" | "very_active";
export type FitnessGoal = "hypertrophy" | "weight_loss" | "conditioning" | "recomposition" | "health";
export type FitnessLevel = "beginner" | "intermediate" | "advanced";
export type TrainingPlace = "gym" | "home" | "outdoor";
export type CalorieStrategy = "deficit" | "maintenance" | "surplus";
export type MacroPreset = "balanced" | "high_protein" | "low_carb" | "custom";

export interface BodyProfile {
  name: string;
  sex: Sex;
  age: number;
  weightKg: number;
  heightCm: number;
  activity: ActivityLevel;
}

export interface StudyGoals {
  focus: string; // área / tema principal
  hoursPerWeek: number;
  studyDays: number[]; // 0 = domingo … 6 = sábado
  dailyMinutes: number;
  streakGoal: number; // dias seguidos desejados
  logicAcademyUrl: string;
}

export interface FitnessGoals {
  goal: FitnessGoal;
  level: FitnessLevel;
  daysPerWeek: number;
  minutesPerSession: number;
  place: TrainingPlace;
}

export interface NutritionGoals {
  strategy: CalorieStrategy;
  macroPreset: MacroPreset;
  kcal: number;
  proteinG: number;
  carbsG: number;
  fatG: number;
  waterMl: number;
  /** true quando o usuário ajustou manualmente (não recalcula sozinho). */
  manualKcal: boolean;
  manualWater: boolean;
  wakeHour: number;
  sleepHour: number;
}

export interface Profile {
  body: BodyProfile;
  study: StudyGoals;
  fitness: FitnessGoals;
  nutrition: NutritionGoals;
  completedAt: string | null;
}

// ---------- Treinos ----------
export type ExerciseCategory = "strength" | "mobility" | "accessory" | "core" | "cardio";
export type Muscle =
  | "peito" | "costas" | "ombros" | "bíceps" | "tríceps" | "antebraço"
  | "quadríceps" | "posteriores" | "glúteos" | "panturrilhas" | "abdômen" | "lombar" | "trapézio" | "corpo todo";

export interface Exercise {
  id: string;
  name: string;
  aka?: string;
  category: ExerciseCategory;
  muscles: Muscle[];
  equipment: string;
  level: FitnessLevel;
  /** Pasta da imagem no free-exercise-db (fotos 0.jpg/1.jpg). */
  imageId: string;
  steps: string[];
  posture: string[];
  cautions: string[];
  variations?: string[];
}

export interface WorkoutItem {
  exerciseId: string;
  sets: number;
  reps: string; // "8-12", "30s"…
  restSec: number;
}

export interface Workout {
  id: string;
  name: string;
  color: string; // token de cor (primary, secondary…)
  items: WorkoutItem[];
  notes?: string;
}

export interface CardioOption {
  id: string;
  name: string;
  kind: "run" | "walk" | "bike" | "row" | "hiit" | "swim" | "jump" | "other";
  intensity: "leve" | "moderada" | "alta";
  durationMin: number;
  description: string;
  howTo: string[];
  kcalPerMin: number; // estimativa para ~70 kg
  imageId?: string;
}

export interface CardioEntry {
  cardioId: string;
  durationMin: number;
}

export interface DayPlan {
  rest: boolean;
  workoutIds: string[];
  cardio: CardioEntry[];
}

/** índice 0 = domingo … 6 = sábado */
export type WeekPlan = DayPlan[];

// ---------- Alimentação ----------
export interface Macros {
  kcal: number;
  proteinG: number;
  carbsG: number;
  fatG: number;
  fiberG?: number;
  sugarG?: number;
  sodiumMg?: number;
}

export type MealSlot = "breakfast" | "lunch" | "snack" | "dinner" | "other";

export interface FoodEntry extends Macros {
  id: string;
  name: string;
  grams?: number;
  slot: MealSlot;
  source: "manual" | "ai" | "openfoodfacts" | "usda";
  brand?: string;
  at: string; // ISO
}

export interface WaterEntry {
  id: string;
  ml: number;
  at: string; // ISO
}
