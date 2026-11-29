import type { FitnessGoals } from "@/types";
import { TEMPLATES, type WorkoutTemplate } from "@/data/templates";

/** Escolhe o modelo de treino mais adequado ao objetivo, nível, frequência e local. */
export function recommendTemplate(f: FitnessGoals): WorkoutTemplate {
  const score = (t: WorkoutTemplate) => {
    let s = 0;
    if (t.goals[0] === f.goal) s += 6;
    else if (t.goals.includes(f.goal)) s += 4;
    s -= Math.abs(t.daysPerWeek - f.daysPerWeek) * 1.5;
    if (t.level === f.level) s += 1;
    if (f.level === "beginner" && t.level !== "beginner") s -= 1.5;
    if (f.place === "home" && t.id === "casa-sem-equipamento") s += 5;
    if (f.place !== "gym" && ["ppl", "upper-lower", "abc"].includes(t.id)) s -= 3;
    if (f.place === "outdoor" && t.id === "corrida-5k") s += 3;
    return s;
  };
  return [...TEMPLATES].sort((a, b) => score(b) - score(a))[0];
}
