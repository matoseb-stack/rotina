import type { CardioOption } from "@/types";

export const CARDIO: CardioOption[] = [
  {
    id: "caminhada", name: "Caminhada leve", kind: "walk", intensity: "leve", durationMin: 30, kcalPerMin: 4,
    imageId: "Walking_Treadmill",
    description: "Base aeróbica de baixo impacto, ótima para recuperação ativa e dias de descanso.",
    howTo: ["Ritmo em que você consegue conversar normalmente.", "Passadas naturais, braços acompanhando.", "Ideal após as refeições ou em dias de descanso ativo."],
  },
  {
    id: "corrida-leve", name: "Corrida leve (zona 2)", kind: "run", intensity: "moderada", durationMin: 30, kcalPerMin: 9,
    imageId: "Jogging_Treadmill",
    description: "Corrida contínua em ritmo confortável — melhora o condicionamento e a queima de gordura.",
    howTo: ["Aqueça 5 min caminhando.", "Corra em ritmo que permita falar frases curtas (60–70% da FC máx.).", "Desaquecimento de 5 min."],
  },
  {
    id: "corrida-intervalada", name: "Corrida intervalada", kind: "run", intensity: "alta", durationMin: 25, kcalPerMin: 12,
    imageId: "Running_Treadmill",
    description: "Tiros de corrida intercalados com recuperação para ganhar velocidade e VO₂ máx.",
    howTo: ["Aqueça 8 min em ritmo leve.", "8 × (1 min forte + 1 min trote/caminhada).", "Desaqueça 5 min."],
  },
  {
    id: "longao", name: "Longão (corrida longa)", kind: "run", intensity: "moderada", durationMin: 60, kcalPerMin: 9,
    imageId: "Trail_Running_Walking",
    description: "Corrida longa e lenta, base dos planos de 10 km e meia maratona.",
    howTo: ["Ritmo bem confortável, conversando.", "Hidrate-se a cada 20–30 min.", "Aumente no máximo 10% por semana."],
  },
  {
    id: "sprints", name: "Sprints (tiros curtos)", kind: "run", intensity: "alta", durationMin: 20, kcalPerMin: 13,
    imageId: "Wind_Sprints",
    description: "Tiros curtos de alta velocidade para potência e condicionamento anaeróbio.",
    howTo: ["Aqueça bem (10 min + educativos).", "6–10 × 20–30 s em velocidade alta.", "Recupere 1–2 min caminhando entre os tiros."],
  },
  {
    id: "hiit", name: "HIIT funcional", kind: "hiit", intensity: "alta", durationMin: 20, kcalPerMin: 12,
    imageId: "Battling_Ropes",
    description: "Circuito de alta intensidade (escalador, swing, corda naval, saltos) com pausas curtas.",
    howTo: ["40 s de trabalho / 20 s de descanso.", "4–5 exercícios por rodada, 4 rodadas.", "Mantenha a técnica mesmo cansado."],
  },
  {
    id: "bike", name: "Bicicleta ergométrica", kind: "bike", intensity: "moderada", durationMin: 30, kcalPerMin: 8,
    imageId: "Bicycling_Stationary",
    description: "Cardio de baixo impacto articular, ótimo após treino de pernas leve ou para iniciantes.",
    howTo: ["Ajuste o banco na altura do quadril.", "Cadência de 80–90 rpm.", "Varie a resistência a cada 5 min."],
  },
  {
    id: "remo", name: "Remo ergômetro", kind: "row", intensity: "moderada", durationMin: 20, kcalPerMin: 10,
    imageId: "Rowing_Stationary",
    description: "Cardio de corpo inteiro que também trabalha costas e pernas.",
    howTo: ["Sequência: pernas → tronco → braços.", "Retorno: braços → tronco → pernas.", "Costas neutras o tempo todo."],
  },
  {
    id: "eliptico", name: "Elíptico (transport)", kind: "other", intensity: "moderada", durationMin: 30, kcalPerMin: 8,
    imageId: "Elliptical_Trainer",
    description: "Movimento de corrida sem impacto, bom para quem tem dores articulares.",
    howTo: ["Postura ereta, use as alavancas.", "Mantenha um ritmo contínuo.", "Aumente a resistência para mais intensidade."],
  },
  {
    id: "escada", name: "Escada (stairmaster)", kind: "other", intensity: "alta", durationMin: 20, kcalPerMin: 10,
    imageId: "Stairmaster",
    description: "Excelente para glúteos, pernas e condicionamento cardiovascular.",
    howTo: ["Não se apoie com força no corrimão.", "Passos completos, tronco levemente inclinado.", "Comece com 10–15 min."],
  },
  {
    id: "pular-corda", name: "Pular corda", kind: "jump", intensity: "alta", durationMin: 15, kcalPerMin: 12,
    imageId: "Rope_Jumping",
    description: "Cardio intenso e portátil que melhora coordenação e panturrilhas.",
    howTo: ["Saltos baixos na ponta dos pés.", "Giro da corda pelos punhos.", "Blocos de 1 min com 30 s de pausa."],
  },
  {
    id: "natacao", name: "Natação", kind: "swim", intensity: "moderada", durationMin: 40, kcalPerMin: 9,
    description: "Cardio completo e sem impacto, ótimo para recuperação e condicionamento geral.",
    howTo: ["Aqueça com 200 m leves.", "Séries de 4 × 100 m com 30 s de pausa.", "Varie os estilos."],
  },
];

export const cardioById = (id: string) => CARDIO.find((c) => c.id === id);
export const CARDIO_INTENSITY_COLOR = { leve: "success", moderada: "warning", alta: "danger" } as const;
