import { Link } from "react-router-dom";
import { ArrowRight, BedDouble, BookOpen, Camera, Droplets, Dumbbell, Flame, GlassWater, HeartPulse, Utensils } from "lucide-react";
import { useProfile } from "@/store/profile";
import { useTraining } from "@/store/training";
import { studyStreak, useStudy } from "@/store/study";
import { useNutrition } from "@/store/nutrition";
import { cardioById } from "@/data/cardio";
import { Badge, Button, Card, ProgressBar, ProgressRing } from "@/components/ui";
import { LogicAcademyButton } from "@/components/LogicAcademyButton";
import { GOAL_LABEL } from "@/lib/labels";
import { dayKey, fmtInt, fmtMl, greeting, WEEKDAYS } from "@/lib/utils";
import { useWaterToday } from "./nutrition/WaterView";
import { MacroBars, useMacrosToday } from "./nutrition/MacrosView";
import { colorVar } from "./training/WorkoutEditor";

export function DashboardPage() {
  const profile = useProfile((s) => s.profile);
  const { week, workouts, done, toggleDone } = useTraining();
  const sessions = useStudy((s) => s.sessions);
  const addWater = useNutrition((s) => s.addWater);
  const water = useWaterToday();
  const { totals, goals } = useMacrosToday();

  const todayIdx = new Date().getDay();
  const today = week[todayIdx];
  const key = dayKey();
  const doneToday = done[key] ?? { workouts: [], cardio: [] };
  const studyMin = sessions.filter((s) => s.day === key).reduce((a, s) => a + s.minutes, 0);
  const streak = studyStreak(sessions);
  const todayWorkouts = today.workoutIds.map((id) => workouts.find((w) => w.id === id)).filter(Boolean) as typeof workouts;

  const checks = [
    studyMin >= profile.study.dailyMinutes || !profile.study.studyDays.includes(todayIdx),
    water.total >= water.goal,
    today.rest || (today.workoutIds.every((id) => doneToday.workouts.includes(id)) && today.cardio.every((c) => doneToday.cardio.includes(c.cardioId))),
    totals.kcal > 0 && Math.abs(totals.kcal - goals.kcal) <= goals.kcal * 0.1,
  ];
  const score = Math.round((checks.filter(Boolean).length / checks.length) * 100);

  return (
    <>
      <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-sm text-muted">{WEEKDAYS[todayIdx]}, {new Date().toLocaleDateString("pt-BR", { day: "2-digit", month: "long" })}</p>
          <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">{greeting()}, {profile.body.name || "campeão"} 👋</h1>
          <div className="mt-2 flex flex-wrap gap-1.5">
            <Badge>{GOAL_LABEL[profile.fitness.goal].emoji} {GOAL_LABEL[profile.fitness.goal].title}</Badge>
            <Badge tone="warning"><Flame className="size-3" /> {streak} dias de estudo seguidos</Badge>
          </div>
        </div>
        <Card className="flex items-center gap-4 p-3 sm:p-3">
          <ProgressRing value={score} max={100} size={64} stroke={7} color="var(--c-success)">
            <span className="text-sm font-bold">{score}%</span>
          </ProgressRing>
          <div className="pr-2">
            <div className="text-xs font-semibold text-muted">Seu dia</div>
            <div className="text-sm font-bold">{checks.filter(Boolean).length} de {checks.length} metas</div>
          </div>
        </Card>
      </div>

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {/* Treino de hoje */}
        <Card className="xl:row-span-2">
          <div className="mb-4 flex items-center justify-between">
            <div className="flex items-center gap-2 font-semibold"><Dumbbell className="size-4 text-primary" /> Treino de hoje</div>
            <Link to="/treinos" className="text-xs font-semibold text-primary">Semana →</Link>
          </div>
          {today.rest ? (
            <div className="rounded-2xl bg-surface-2 p-5 text-center">
              <BedDouble className="mx-auto mb-2 size-8 text-rest" />
              <div className="font-semibold">Dia de descanso</div>
              <p className="mt-1 text-sm text-muted">Recupere-se: sono, hidratação e mobilidade leve.</p>
            </div>
          ) : todayWorkouts.length === 0 && today.cardio.length === 0 ? (
            <div className="rounded-2xl bg-surface-2 p-5 text-center">
              <p className="text-sm text-muted">Nada planejado para hoje.</p>
              <Link to="/treinos"><Button size="sm" variant="soft" className="mt-3">Montar minha semana</Button></Link>
            </div>
          ) : (
            <div className="space-y-2">
              {todayWorkouts.map((w) => {
                const ok = doneToday.workouts.includes(w.id);
                return (
                  <button key={w.id} onClick={() => toggleDone(key, "workouts", w.id)} className="flex w-full cursor-pointer items-center gap-3 rounded-2xl border border-line p-3 text-left transition hover:border-primary/40">
                    <div className="grid size-10 place-items-center rounded-xl text-white" style={{ background: colorVar(w.color) }}><Dumbbell className="size-4" /></div>
                    <div className="min-w-0 flex-1">
                      <div className="truncate text-sm font-semibold">{w.name}</div>
                      <div className="text-[11px] text-muted">{w.items.length} exercícios</div>
                    </div>
                    <Badge tone={ok ? "success" : "neutral"}>{ok ? "Feito ✓" : "Pendente"}</Badge>
                  </button>
                );
              })}
              {today.cardio.map((c) => {
                const ok = doneToday.cardio.includes(c.cardioId);
                return (
                  <button key={c.cardioId} onClick={() => toggleDone(key, "cardio", c.cardioId)} className="flex w-full cursor-pointer items-center gap-3 rounded-2xl border border-line p-3 text-left transition hover:border-primary/40">
                    <div className="grid size-10 place-items-center rounded-xl bg-danger/12 text-danger"><HeartPulse className="size-4" /></div>
                    <div className="min-w-0 flex-1">
                      <div className="truncate text-sm font-semibold">{cardioById(c.cardioId)?.name}</div>
                      <div className="text-[11px] text-muted">{c.durationMin} min</div>
                    </div>
                    <Badge tone={ok ? "success" : "neutral"}>{ok ? "Feito ✓" : "Pendente"}</Badge>
                  </button>
                );
              })}
            </div>
          )}
        </Card>

        {/* Água */}
        <Card>
          <div className="mb-4 flex items-center justify-between">
            <div className="flex items-center gap-2 font-semibold"><Droplets className="size-4 text-water" /> Água</div>
            <Link to="/alimentacao" className="text-xs font-semibold text-primary">Detalhes →</Link>
          </div>
          <div className="flex items-center gap-4">
            <ProgressRing value={water.total} max={water.goal} size={92} stroke={9} color="var(--c-water)">
              <span className="text-sm font-bold">{Math.round((water.total / Math.max(1, water.goal)) * 100)}%</span>
            </ProgressRing>
            <div className="flex-1">
              <div className="text-xl font-bold">{fmtMl(water.total)}</div>
              <div className="text-xs text-muted">{water.remaining ? `faltam ${fmtMl(water.remaining)}` : "meta batida! 🎉"}</div>
              <div className="mt-2 flex gap-1.5">
                {[250, 500].map((ml) => (
                  <Button key={ml} size="sm" variant="outline" onClick={() => addWater(ml)}><GlassWater className="size-3.5 text-water" /> +{ml}</Button>
                ))}
              </div>
            </div>
          </div>
        </Card>

        {/* Estudos */}
        <Card>
          <div className="mb-4 flex items-center justify-between">
            <div className="flex items-center gap-2 font-semibold"><BookOpen className="size-4 text-primary" /> Estudos</div>
            <Link to="/estudos" className="text-xs font-semibold text-primary">Abrir →</Link>
          </div>
          <div className="mb-1 flex justify-between text-sm"><span className="text-muted">Hoje</span><b>{studyMin} / {profile.study.dailyMinutes} min</b></div>
          <ProgressBar value={studyMin} max={profile.study.dailyMinutes} />
          <LogicAcademyButton className="mt-4 w-full" />
        </Card>

        {/* Calorias e macros */}
        <Card className="md:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <div className="flex items-center gap-2 font-semibold"><Utensils className="size-4 text-kcal" /> Calorias e macros</div>
            <Link to="/alimentacao"><Button size="sm" variant="soft"><Camera className="size-4" /> Registrar refeição</Button></Link>
          </div>
          <div className="grid items-center gap-5 sm:grid-cols-[auto_1fr]">
            <ProgressRing value={totals.kcal} max={goals.kcal} size={120} stroke={11} color="var(--c-kcal)">
              <div>
                <div className="text-xl font-bold">{fmtInt(totals.kcal)}</div>
                <div className="text-[10px] text-muted">/ {fmtInt(goals.kcal)} kcal</div>
              </div>
            </ProgressRing>
            <MacroBars totals={totals} goals={goals} />
          </div>
        </Card>
      </div>

      <Link to="/treinos" className="mt-5 flex items-center justify-between rounded-2xl border border-dashed border-line p-4 text-sm text-muted transition hover:border-primary hover:text-primary">
        <span>Explore o catálogo com {">"}50 exercícios, cardios e modelos de treino prontos</span>
        <ArrowRight className="size-4" />
      </Link>
    </>
  );
}
