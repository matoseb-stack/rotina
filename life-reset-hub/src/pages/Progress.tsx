import { useMemo, useState } from "react";
import { ArrowDownRight, ArrowUpRight, Award, BarChart3, Minus, Scale, Trash2 } from "lucide-react";
import { useStudy } from "@/store/study";
import { useTraining } from "@/store/training";
import { useNutrition } from "@/store/nutrition";
import { useProfile } from "@/store/profile";
import { isHabitDone, useRoutine } from "@/store/routine";
import { useWellbeing } from "@/store/wellbeing";
import { Badge, Button, Card, CardTitle, EmptyState, Field, Input, NumberStepper, PageHeader, Segmented, Stat } from "@/components/ui";
import { LineChart } from "@/components/charts";
import { withRecalc } from "./onboardingSteps";
import { cn, dayKey, fmtMl, weekKeys } from "@/lib/utils";
import { bmi } from "@/lib/calc";

interface WeekStats {
  studyMin: number;
  workoutsDone: number;
  workoutsPlanned: number;
  waterAvgPct: number;
  kcalDays: number;
  kcalOnTarget: number;
  habitsPct: number;
  routinePct: number;
  sleepAvg: number;
  moodAvg: number;
}

function useWeekStats(keys: string[]): WeekStats {
  const sessions = useStudy((s) => s.sessions);
  const { week, done } = useTraining();
  const { water, foods } = useNutrition();
  const goals = useProfile((s) => s.profile.nutrition);
  const { habits, habitLog, tasks, taskDone } = useRoutine();
  const { sleep, mood } = useWellbeing();
  return useMemo(() => {
    const today = dayKey();
    const past = keys.filter((k) => k <= today);
    const studyMin = sessions.filter((s) => keys.includes(s.day)).reduce((a, s) => a + s.minutes, 0);
    let workoutsPlanned = 0, workoutsDone = 0;
    keys.forEach((k, i) => {
      const d = week[i];
      if (!d || d.rest) return;
      workoutsPlanned += d.workoutIds.length + d.cardio.length;
      workoutsDone += (done[k]?.workouts.length ?? 0) + (done[k]?.cardio.length ?? 0);
    });
    const waterPcts = past.map((k) => Math.min(1, (water[k] ?? []).reduce((a, e) => a + e.ml, 0) / Math.max(1, goals.waterMl)));
    const kcalLogged = past.map((k) => (foods[k] ?? []).reduce((a, f) => a + f.kcal, 0)).filter((v) => v > 0);
    let hSched = 0, hDone = 0, tSched = 0, tDone = 0;
    for (const k of past) {
      const wd = new Date(k + "T12:00").getDay();
      for (const h of habits) if (h.days.includes(wd) && h.createdAt.slice(0, 10) <= k) { hSched++; if (isHabitDone(h, habitLog[k])) hDone++; }
      for (const t of tasks) if (t.days.includes(wd)) { tSched++; if ((taskDone[k] ?? []).includes(t.id)) tDone++; }
    }
    const sl = past.map((k) => sleep[k]?.hours).filter((v): v is number => !!v);
    const md = past.map((k) => mood[k]?.mood).filter((v): v is number => !!v);
    return {
      studyMin,
      workoutsDone,
      workoutsPlanned,
      waterAvgPct: waterPcts.length ? waterPcts.reduce((a, b) => a + b, 0) / waterPcts.length : 0,
      kcalDays: kcalLogged.length,
      kcalOnTarget: kcalLogged.filter((v) => Math.abs(v - goals.kcal) <= goals.kcal * 0.1).length,
      habitsPct: hSched ? hDone / hSched : 0,
      routinePct: tSched ? tDone / tSched : 0,
      sleepAvg: sl.length ? sl.reduce((a, b) => a + b, 0) / sl.length : 0,
      moodAvg: md.length ? md.reduce((a, b) => a + b, 0) / md.length : 0,
    };
  }, [keys, sessions, week, done, water, foods, goals, habits, habitLog, tasks, taskDone, sleep, mood]);
}

function Delta({ now, prev, better = "up", fmt = (v: number) => String(Math.round(v)) }: { now: number; prev: number; better?: "up" | "down"; fmt?: (v: number) => string }) {
  const diff = now - prev;
  if (!prev && !now) return null;
  if (Math.abs(diff) < 0.01) return <span className="flex items-center gap-0.5 text-[11px] text-faint"><Minus className="size-3" /> igual</span>;
  const good = better === "up" ? diff > 0 : diff < 0;
  const Icon = diff > 0 ? ArrowUpRight : ArrowDownRight;
  return <span className={cn("flex items-center gap-0.5 text-[11px] font-semibold", good ? "text-success" : "text-danger")}><Icon className="size-3" />{fmt(Math.abs(diff))} vs semana passada</span>;
}

function WeeklyReview() {
  const thisWeek = useMemo(() => weekKeys(), []);
  const lastWeek = useMemo(() => { const d = new Date(); d.setDate(d.getDate() - 7); return weekKeys(d); }, []);
  const a = useWeekStats(thisWeek);
  const b = useWeekStats(lastWeek);
  const studyGoal = useProfile((s) => s.profile.study.hoursPerWeek) * 60;
  const sessions = useStudy((s) => s.sessions);
  const done = useTraining((s) => s.done);
  const water = useNutrition((s) => s.water);
  const waterGoal = useProfile((s) => s.profile.nutrition.waterMl);
  const habitLog = useRoutine((s) => s.habitLog);
  const sleep = useWellbeing((s) => s.sleep);

  const pct = (v: number) => `${Math.round(v * 100)}%`;
  const parts = [
    studyGoal ? Math.min(1, a.studyMin / studyGoal) : 0,
    a.workoutsPlanned ? Math.min(1, a.workoutsDone / a.workoutsPlanned) : 0,
    a.waterAvgPct,
    a.habitsPct,
    a.routinePct,
  ];
  const score = Math.round((parts.reduce((x, y) => x + y, 0) / parts.length) * 100);

  const studyDays = new Set(sessions.map((s) => s.day)).size;
  const workoutsTotal = Object.values(done).reduce((x, d) => x + d.workouts.length + d.cardio.length, 0);
  const waterHits = Object.values(water).filter((list) => list.reduce((x, e) => x + e.ml, 0) >= waterGoal).length;
  const habitChecks = Object.values(habitLog).reduce((x, l) => x + Object.values(l).filter((v) => v > 0).length, 0);
  const sleepGood = Object.values(sleep).filter((s) => s.hours >= 7).length;
  const badges = [
    { ok: sessions.length > 0, icon: "📚", t: "Primeira sessão de estudo" },
    { ok: studyDays >= 7, icon: "🧠", t: "7 dias estudando" },
    { ok: studyDays >= 30, icon: "🎓", t: "30 dias estudando" },
    { ok: workoutsTotal >= 1, icon: "💪", t: "Primeiro treino concluído" },
    { ok: workoutsTotal >= 20, icon: "🏆", t: "20 treinos concluídos" },
    { ok: waterHits >= 5, icon: "💧", t: "Meta de água 5 vezes" },
    { ok: habitChecks >= 50, icon: "✅", t: "50 hábitos marcados" },
    { ok: sleepGood >= 7, icon: "😴", t: "7 noites com 7h+" },
  ];

  return (
    <div className="space-y-5">
      <Card className="flex flex-wrap items-center gap-5">
        <div className="grid size-20 place-items-center rounded-[18px] bg-primary text-2xl font-extrabold text-on-primary">{score}</div>
        <div className="min-w-0 flex-1">
          <div className="text-xs font-semibold uppercase tracking-wider text-faint">Pontuação da semana</div>
          <div className="text-lg font-bold">{score >= 80 ? "Semana de alta performance 🔥" : score >= 50 ? "Bom ritmo — dá para subir mais um degrau" : "Recomeçar faz parte. Foque em 1 ou 2 metas."}</div>
          <p className="text-xs text-muted">Média de estudo, treinos, água, hábitos e rotina cumpridos (domingo a sábado).</p>
        </div>
      </Card>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <div className="rounded-xl bg-surface-2 pb-2"><Stat label="Estudo" value={`${(a.studyMin / 60).toFixed(1).replace(".", ",")} h`} sub={`meta ${studyGoal / 60} h`} /><div className="-mt-1 px-3"><Delta now={a.studyMin / 60} prev={b.studyMin / 60} fmt={(v) => `${v.toFixed(1).replace(".", ",")} h`} /></div></div>
        <div className="rounded-xl bg-surface-2 pb-2"><Stat label="Treinos e cardio" value={`${a.workoutsDone}/${a.workoutsPlanned}`} sub="feitos / planejados" /><div className="-mt-1 px-3"><Delta now={a.workoutsDone} prev={b.workoutsDone} /></div></div>
        <div className="rounded-xl bg-surface-2 pb-2"><Stat label="Água (média)" value={pct(a.waterAvgPct)} sub={`da meta de ${fmtMl(waterGoal)}`} color="var(--c-water)" /><div className="-mt-1 px-3"><Delta now={a.waterAvgPct * 100} prev={b.waterAvgPct * 100} fmt={(v) => `${Math.round(v)} p.p.`} /></div></div>
        <div className="rounded-xl bg-surface-2 pb-2"><Stat label="Hábitos" value={pct(a.habitsPct)} sub="cumpridos" color="var(--c-success)" /><div className="-mt-1 px-3"><Delta now={a.habitsPct * 100} prev={b.habitsPct * 100} fmt={(v) => `${Math.round(v)} p.p.`} /></div></div>
        <div className="rounded-xl bg-surface-2 pb-2"><Stat label="Rotina" value={pct(a.routinePct)} sub="tarefas feitas" /><div className="-mt-1 px-3"><Delta now={a.routinePct * 100} prev={b.routinePct * 100} fmt={(v) => `${Math.round(v)} p.p.`} /></div></div>
        <div className="rounded-xl bg-surface-2 pb-2"><Stat label="Sono (média)" value={a.sleepAvg ? `${a.sleepAvg.toFixed(1).replace(".", ",")} h` : "—"} color="var(--c-sleep)" /><div className="-mt-1 px-3"><Delta now={a.sleepAvg} prev={b.sleepAvg} fmt={(v) => `${v.toFixed(1).replace(".", ",")} h`} /></div></div>
        <div className="rounded-xl bg-surface-2 pb-2"><Stat label="Calorias" value={`${a.kcalOnTarget}/${a.kcalDays}`} sub="dias na meta (±10%)" color="var(--c-kcal)" /></div>
        <div className="rounded-xl bg-surface-2 pb-2"><Stat label="Humor (média)" value={a.moodAvg ? ["😣", "😕", "😐", "🙂", "😄"][Math.round(a.moodAvg) - 1] : "—"} sub={a.moodAvg ? `${a.moodAvg.toFixed(1).replace(".", ",")} de 5` : "sem check-ins"} /></div>
      </div>

      <Card>
        <CardTitle icon={<Award className="size-4" />} title="Conquistas" subtitle={`${badges.filter((x) => x.ok).length} de ${badges.length} desbloqueadas`} />
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          {badges.map((x) => (
            <div key={x.t} className={cn("flex items-center gap-2.5 rounded-xl border p-3 text-sm", x.ok ? "border-primary/40 bg-primary-soft" : "border-line opacity-50 grayscale")}>
              <span className="text-2xl">{x.icon}</span>
              <span className="font-medium leading-tight">{x.t}</span>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}

function BodyView() {
  const { body, logBody, removeBody, goalWeightKg, setGoalWeight } = useWellbeing();
  const profile = useProfile((s) => s.profile);
  const update = useProfile((s) => s.update);
  const last = body[body.length - 1];
  const [day, setDay] = useState(dayKey());
  const [w, setW] = useState(last?.weightKg ?? profile.body.weightKg);
  const [waist, setWaist] = useState<number>(last?.waistCm ?? 0);
  const [fat, setFat] = useState<number>(last?.bodyFatPct ?? 0);
  const [syncProfile, setSyncProfile] = useState(true);
  const first = body[0];
  const pts = body.slice(-20).map((b) => ({ label: new Date(b.day + "T12:00").toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit" }), value: b.weightKg }));
  const change = first && last ? +(last.weightKg - first.weightKg).toFixed(1) : 0;
  const toGoal = goalWeightKg && last ? +(last.weightKg - goalWeightKg).toFixed(1) : null;
  const waistPts = body.filter((b) => b.waistCm).slice(-20).map((b) => ({ label: new Date(b.day + "T12:00").toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit" }), value: b.waistCm! }));

  return (
    <div className="grid gap-5 lg:grid-cols-5">
      <Card className="lg:col-span-2">
        <CardTitle icon={<Scale className="size-4" />} title="Registrar medidas" subtitle="Pese-se sempre no mesmo horário, de preferência ao acordar." />
        <div className="space-y-3">
          <Field label="Data"><Input type="date" value={day} max={dayKey()} onChange={(e) => setDay(e.target.value || day)} /></Field>
          <Field label="Peso"><NumberStepper value={w} step={0.1} min={30} max={300} onChange={setW} suffix="kg" /></Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Cintura (opcional)"><NumberStepper value={waist} step={0.5} min={0} max={250} onChange={setWaist} suffix="cm" /></Field>
            <Field label="% gordura (opcional)"><NumberStepper value={fat} step={0.5} min={0} max={70} onChange={setFat} suffix="%" /></Field>
          </div>
          <label className="flex cursor-pointer items-center gap-2 text-sm text-muted">
            <input type="checkbox" className="size-4 accent-[var(--c-primary)]" checked={syncProfile} onChange={(e) => setSyncProfile(e.target.checked)} />
            Atualizar o peso do perfil e recalcular metas
          </label>
          <Button className="w-full" onClick={() => {
            logBody({ day, weightKg: w, waistCm: waist || undefined, bodyFatPct: fat || undefined });
            if (syncProfile && day >= (last?.day ?? "")) update((p) => withRecalc({ ...p, body: { ...p.body, weightKg: w } }));
          }}>Salvar</Button>
          <Field label="Peso meta"><NumberStepper value={goalWeightKg ?? Math.round(profile.body.weightKg)} step={0.5} min={30} max={300} onChange={(v) => setGoalWeight(v)} suffix="kg" /></Field>
        </div>
      </Card>
      <div className="space-y-5 lg:col-span-3">
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Stat label="Atual" value={last ? `${last.weightKg} kg` : "—"} />
          <Stat label="Variação" value={body.length > 1 ? `${change > 0 ? "+" : ""}${change} kg` : "—"} color={change < 0 ? "var(--c-success)" : undefined} />
          <Stat label="Até a meta" value={toGoal === null ? "—" : toGoal === 0 ? "Na meta 🎯" : `${Math.abs(toGoal)} kg`} />
          <Stat label="IMC" value={bmi({ ...profile.body, weightKg: last?.weightKg ?? profile.body.weightKg }).toFixed(1).replace(".", ",")} />
        </div>
        <Card>
          <CardTitle title="Evolução do peso" />
          {pts.length ? <LineChart points={pts} goal={goalWeightKg} unit=" kg" /> : <EmptyState icon={<Scale className="size-5" />} title="Sem registros" desc="Registre seu peso uma vez por semana para ver a tendência." />}
        </Card>
        {waistPts.length > 1 && (
          <Card>
            <CardTitle title="Cintura (cm)" />
            <LineChart points={waistPts} color="var(--c-secondary)" height={150} />
          </Card>
        )}
        {body.length > 0 && (
          <Card>
            <CardTitle title="Registros" />
            <ul className="divide-y divide-line text-sm">
              {[...body].reverse().slice(0, 12).map((b) => (
                <li key={b.day} className="group flex items-center gap-3 py-2">
                  <span className="w-24 text-muted">{new Date(b.day + "T12:00").toLocaleDateString("pt-BR")}</span>
                  <span className="font-semibold">{b.weightKg} kg</span>
                  {b.waistCm ? <Badge tone="neutral">cintura {b.waistCm} cm</Badge> : null}
                  {b.bodyFatPct ? <Badge tone="neutral">{b.bodyFatPct}% gordura</Badge> : null}
                  <button onClick={() => removeBody(b.day)} className="ml-auto cursor-pointer text-faint opacity-0 group-hover:opacity-100 hover:text-danger" aria-label="Remover"><Trash2 className="size-4" /></button>
                </li>
              ))}
            </ul>
          </Card>
        )}
      </div>
    </div>
  );
}

export function ProgressPage() {
  const [tab, setTab] = useState<"week" | "body">("week");
  return (
    <>
      <PageHeader title="Progresso" subtitle="Revisão semanal de tudo e a evolução do seu corpo." />
      <Segmented className="mb-5" value={tab} onChange={setTab} options={[{ value: "week", label: <><BarChart3 className="size-4" /> Resumo da semana</> }, { value: "body", label: <><Scale className="size-4" /> Peso e medidas</> }]} />
      <div key={tab} className="page-in">{tab === "week" ? <WeeklyReview /> : <BodyView />}</div>
    </>
  );
}
