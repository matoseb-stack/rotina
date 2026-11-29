import type { FitnessGoal, FitnessLevel, WeekPlan, Workout, WorkoutItem } from "@/types";

const it = (exerciseId: string, sets: number, reps: string, restSec = 90): WorkoutItem => ({ exerciseId, sets, reps, restSec });

export interface WorkoutTemplate {
  id: string;
  name: string;
  tagline: string;
  goals: FitnessGoal[];
  level: FitnessLevel;
  daysPerWeek: number;
  description: string;
  workouts: Omit<Workout, "id">[];
  /** Para cada dia (0 = dom … 6 = sáb): índices dos treinos, "rest", e cardio opcional. */
  schedule: Array<{ w?: number[]; cardio?: Array<{ id: string; min: number }> } | "rest">;
}

export const TEMPLATES: WorkoutTemplate[] = [
  {
    id: "ppl", name: "Push / Pull / Legs (PPL)", tagline: "Clássico de hipertrofia, 6×/semana",
    goals: ["hypertrophy", "recomposition"], level: "intermediate", daysPerWeek: 6,
    description: "Divide o corpo em empurrar (peito, ombro, tríceps), puxar (costas, bíceps) e pernas. Cada grupo é treinado 2× por semana — o padrão mais usado para ganho de massa muscular.",
    workouts: [
      { name: "Push — Peito, ombros e tríceps", color: "primary", items: [it("supino-reto-barra", 4, "6-10", 120), it("supino-inclinado-halteres", 3, "8-12"), it("desenvolvimento-halteres", 3, "8-12"), it("elevacao-lateral", 4, "12-15", 60), it("triceps-polia", 3, "10-15", 60), it("triceps-frances", 3, "10-12", 60)] },
      { name: "Pull — Costas e bíceps", color: "secondary", items: [it("barra-fixa", 4, "6-10", 120), it("remada-curvada", 4, "8-10", 120), it("remada-sentada", 3, "10-12"), it("face-pull", 3, "15", 60), it("rosca-direta", 3, "8-12", 60), it("rosca-martelo", 3, "10-12", 60)] },
      { name: "Legs — Pernas e core", color: "success", items: [it("agachamento-livre", 4, "6-10", 150), it("stiff", 3, "8-10", 120), it("leg-press", 3, "10-12"), it("mesa-flexora", 3, "10-12", 60), it("panturrilha", 4, "12-15", 60), it("prancha", 3, "45s", 45)] },
    ],
    schedule: ["rest", { w: [0] }, { w: [1] }, { w: [2] }, { w: [0] }, { w: [1] }, { w: [2] }],
  },
  {
    id: "upper-lower", name: "Upper / Lower", tagline: "Força + hipertrofia, 4×/semana",
    goals: ["hypertrophy", "recomposition", "health"], level: "intermediate", daysPerWeek: 4,
    description: "Alterna superiores e inferiores. Excelente equilíbrio entre volume, frequência e recuperação para quem treina 4 dias.",
    workouts: [
      { name: "Upper A — Força", color: "primary", items: [it("supino-reto-barra", 4, "5-8", 150), it("remada-curvada", 4, "6-8", 120), it("desenvolvimento-militar", 3, "6-8", 120), it("puxada-frente", 3, "8-10"), it("rosca-direta", 2, "10-12", 60), it("triceps-polia", 2, "10-12", 60)] },
      { name: "Lower A — Força", color: "success", items: [it("agachamento-livre", 4, "5-8", 150), it("stiff", 3, "8-10", 120), it("afundo", 3, "10/lado"), it("panturrilha", 4, "10-15", 60), it("elevacao-pernas", 3, "10-12", 60)] },
      { name: "Upper B — Volume", color: "secondary", items: [it("supino-inclinado-halteres", 3, "8-12"), it("remada-unilateral", 3, "10-12"), it("arnold-press", 3, "10-12"), it("crucifixo-halteres", 3, "12-15", 60), it("face-pull", 3, "15", 60), it("rosca-martelo", 3, "12", 60)] },
      { name: "Lower B — Volume", color: "warning", items: [it("leg-press", 4, "10-12"), it("elevacao-pelvica", 4, "8-12"), it("bulgaro", 3, "10/lado"), it("cadeira-extensora", 3, "12-15", 60), it("mesa-flexora", 3, "12-15", 60), it("prancha", 3, "45s", 45)] },
    ],
    schedule: ["rest", { w: [0] }, { w: [1] }, { cardio: [{ id: "caminhada", min: 30 }] }, { w: [2] }, { w: [3] }, "rest"],
  },
  {
    id: "abc", name: "ABC clássico", tagline: "Divisão tradicional de academia, 3–6×/semana",
    goals: ["hypertrophy"], level: "beginner", daysPerWeek: 5,
    description: "A: peito e tríceps · B: costas e bíceps · C: pernas e ombros. Simples de seguir e muito popular nas academias brasileiras.",
    workouts: [
      { name: "A — Peito e tríceps", color: "primary", items: [it("supino-halteres", 4, "8-12"), it("supino-inclinado-halteres", 3, "10-12"), it("crucifixo-halteres", 3, "12-15", 60), it("triceps-polia", 3, "12", 60), it("mergulho-banco", 3, "12", 60)] },
      { name: "B — Costas e bíceps", color: "secondary", items: [it("puxada-frente", 4, "10-12"), it("remada-sentada", 3, "10-12"), it("remada-unilateral", 3, "10-12"), it("rosca-direta", 3, "10-12", 60), it("rosca-martelo", 3, "12", 60)] },
      { name: "C — Pernas e ombros", color: "success", items: [it("agachamento-goblet", 4, "10-12"), it("leg-press", 3, "12"), it("cadeira-extensora", 3, "12-15", 60), it("mesa-flexora", 3, "12-15", 60), it("desenvolvimento-halteres", 3, "10-12"), it("elevacao-lateral", 3, "15", 60)] },
    ],
    schedule: ["rest", { w: [0] }, { w: [1] }, { w: [2] }, { w: [0] }, { w: [1] }, "rest"],
  },
  {
    id: "fullbody-iniciante", name: "Full Body iniciante", tagline: "Corpo inteiro, 3×/semana",
    goals: ["health", "recomposition", "weight_loss", "hypertrophy"], level: "beginner", daysPerWeek: 3,
    description: "Treina o corpo todo em cada sessão com exercícios básicos. Ideal para quem está começando ou voltando a treinar.",
    workouts: [
      { name: "Full Body A", color: "primary", items: [it("agachamento-goblet", 3, "10-12"), it("supino-halteres", 3, "10-12"), it("puxada-frente", 3, "10-12"), it("ponte-gluteo", 3, "15", 60), it("prancha", 3, "30s", 45)] },
      { name: "Full Body B", color: "secondary", items: [it("leg-press", 3, "12"), it("flexao", 3, "máx."), it("remada-unilateral", 3, "10-12"), it("desenvolvimento-halteres", 3, "10-12"), it("dead-bug", 3, "10/lado", 45)] },
    ],
    schedule: ["rest", { w: [0] }, { cardio: [{ id: "caminhada", min: 30 }] }, { w: [1] }, "rest", { w: [0] }, { cardio: [{ id: "bike", min: 30 }] }],
  },
  {
    id: "emagrecimento", name: "Queima total (emagrecimento)", tagline: "Musculação + cardio, 5×/semana",
    goals: ["weight_loss", "recomposition"], level: "beginner", daysPerWeek: 5,
    description: "Treinos metabólicos de corpo inteiro com pausas curtas, combinados com HIIT e cardio em zona 2. Preserva massa muscular enquanto aumenta o gasto calórico.",
    workouts: [
      { name: "Metabólico A — Inferiores", color: "warning", items: [it("agachamento-goblet", 4, "15", 45), it("afundo", 3, "12/lado", 45), it("kettlebell-swing", 4, "15", 45), it("ponte-gluteo", 3, "15", 45), it("mountain-climber", 3, "40s", 30)] },
      { name: "Metabólico B — Superiores", color: "danger", items: [it("flexao", 4, "máx.", 45), it("remada-unilateral", 4, "12", 45), it("desenvolvimento-halteres", 3, "12", 45), it("puxada-frente", 3, "12", 45), it("russian-twist", 3, "20", 30)] },
    ],
    schedule: [
      { cardio: [{ id: "caminhada", min: 40 }] },
      { w: [0], cardio: [{ id: "corrida-leve", min: 20 }] },
      { cardio: [{ id: "hiit", min: 20 }] },
      { w: [1], cardio: [{ id: "bike", min: 20 }] },
      "rest",
      { w: [0], cardio: [{ id: "hiit", min: 15 }] },
      { w: [1], cardio: [{ id: "caminhada", min: 30 }] },
    ],
  },
  {
    id: "corrida-5k", name: "Rumo aos 5 km", tagline: "Condicionamento e corrida, 4×/semana",
    goals: ["conditioning", "weight_loss", "health"], level: "beginner", daysPerWeek: 4,
    description: "Plano de corrida progressivo com fortalecimento de pernas e core para prevenir lesões. Combina rodagem leve, intervalados e longão.",
    workouts: [
      { name: "Fortalecimento do corredor", color: "success", items: [it("agachamento-livre-peso-corporal", 3, "15", 45), it("bulgaro", 3, "10/lado"), it("ponte-gluteo", 3, "15", 45), it("panturrilha", 3, "20", 45), it("prancha", 3, "40s", 30), it("dead-bug", 3, "10/lado", 30)] },
    ],
    schedule: [
      { cardio: [{ id: "longao", min: 40 }] },
      "rest",
      { cardio: [{ id: "corrida-leve", min: 25 }] },
      { w: [0] },
      { cardio: [{ id: "corrida-intervalada", min: 25 }] },
      "rest",
      { w: [0], cardio: [{ id: "caminhada", min: 30 }] },
    ],
  },
  {
    id: "casa-sem-equipamento", name: "Em casa, sem equipamento", tagline: "Peso corporal, 3–4×/semana",
    goals: ["health", "weight_loss", "conditioning"], level: "beginner", daysPerWeek: 4,
    description: "Rotina eficiente para fazer em qualquer lugar, só com o peso do corpo e um banco/cadeira.",
    workouts: [
      { name: "Casa — Corpo inteiro", color: "primary", items: [it("agachamento-livre-peso-corporal", 4, "20", 45), it("flexao", 4, "máx.", 60), it("afundo", 3, "12/lado", 45), it("mergulho-banco", 3, "12", 45), it("ponte-gluteo", 3, "15", 45), it("mountain-climber", 3, "40s", 30), it("prancha", 3, "45s", 30)] },
      { name: "Mobilidade e core", color: "secondary", items: [it("worlds-greatest", 2, "5/lado", 30), it("gato-vaca", 2, "10", 30), it("flexor-quadril", 2, "30s/lado", 15), it("dead-bug", 3, "10/lado", 30), it("russian-twist", 3, "20", 30), it("postura-crianca", 2, "45s", 15)] },
    ],
    schedule: ["rest", { w: [0] }, { w: [1], cardio: [{ id: "caminhada", min: 30 }] }, { w: [0] }, "rest", { w: [0], cardio: [{ id: "pular-corda", min: 10 }] }, { w: [1] }],
  },
];

export const emptyWeek = (): WeekPlan =>
  Array.from({ length: 7 }, () => ({ rest: false, workoutIds: [], cardio: [] }));
