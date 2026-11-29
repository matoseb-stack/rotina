import { Activity, Apple, Bike, Building2, Dumbbell, Flame, Home, Mountain, Trees } from "lucide-react";
import type { ActivityLevel, CalorieStrategy, FitnessGoal, FitnessLevel, MacroPreset, Profile, TrainingPlace } from "@/types";
import { ChoiceCard, Field, Input, NumberStepper, Select, Stat } from "@/components/ui";
import { ACTIVITY_LABEL, GOAL_LABEL, LEVEL_LABEL, MACRO_LABEL, PLACE_LABEL, STRATEGY_LABEL } from "@/lib/labels";
import { bmi, bmr, kcalFromMacros, recalcNutrition, strategyForGoal, tdee } from "@/lib/calc";
import { cn, fmtInt, fmtMl, WEEKDAYS_SHORT } from "@/lib/utils";

export interface StepProps {
  draft: Profile;
  setDraft: (fn: (p: Profile) => Profile) => void;
}

/** Recalcula as metas de alimentação sempre que dados do corpo ou do treino mudam. */
export const withRecalc = (p: Profile): Profile => ({ ...p, nutrition: recalcNutrition(p.body, p.fitness, p.nutrition) });

// ------------------------------------------------------------------ 1. Você
export function StepBody({ draft, setDraft }: StepProps) {
  const b = draft.body;
  const setBody = (patch: Partial<Profile["body"]>) => setDraft((p) => withRecalc({ ...p, body: { ...p.body, ...patch } }));
  return (
    <div className="space-y-5">
      <Field label="Como podemos te chamar?">
        <Input value={b.name} onChange={(e) => setBody({ name: e.target.value })} placeholder="Seu nome" autoComplete="given-name" />
      </Field>
      <div className="grid grid-cols-2 gap-3">
        <Field label="Sexo biológico" hint="Usado no cálculo do metabolismo">
          <Select value={b.sex} onChange={(e) => setBody({ sex: e.target.value as "male" | "female" })}>
            <option value="male">Masculino</option>
            <option value="female">Feminino</option>
          </Select>
        </Field>
        <Field label="Idade">
          <NumberStepper value={b.age} min={12} max={100} onChange={(age) => setBody({ age })} suffix="anos" />
        </Field>
        <Field label="Peso">
          <NumberStepper value={b.weightKg} step={0.5} min={30} max={300} onChange={(weightKg) => setBody({ weightKg })} suffix="kg" />
        </Field>
        <Field label="Altura">
          <NumberStepper value={b.heightCm} min={120} max={230} onChange={(heightCm) => setBody({ heightCm })} suffix="cm" />
        </Field>
      </div>
      <div>
        <div className="mb-2 text-xs font-semibold text-muted">Nível de atividade no dia a dia</div>
        <div className="grid gap-2 sm:grid-cols-2">
          {(Object.keys(ACTIVITY_LABEL) as ActivityLevel[]).map((a) => (
            <ChoiceCard key={a} selected={b.activity === a} onClick={() => setBody({ activity: a })} icon={<Activity className="size-4" />} title={ACTIVITY_LABEL[a].title} desc={ACTIVITY_LABEL[a].desc} />
          ))}
        </div>
      </div>
      <div className="grid grid-cols-3 gap-2">
        <Stat label="IMC" value={bmi(b).toFixed(1).replace(".", ",")} />
        <Stat label="Basal" value={`${fmtInt(bmr(b))}`} sub="kcal/dia" />
        <Stat label="Gasto total" value={`${fmtInt(tdee(b))}`} sub="kcal/dia" />
      </div>
    </div>
  );
}

// ------------------------------------------------------------------ 2. Estudos
export function StepStudy({ draft, setDraft }: StepProps) {
  const s = draft.study;
  const setStudy = (patch: Partial<Profile["study"]>) => setDraft((p) => ({ ...p, study: { ...p.study, ...patch } }));
  const toggleDay = (d: number) => setStudy({ studyDays: s.studyDays.includes(d) ? s.studyDays.filter((x) => x !== d) : [...s.studyDays, d].sort() });
  return (
    <div className="space-y-5">
      <Field label="Foco principal dos estudos" hint="Ex.: lógica de programação, raciocínio lógico para concursos, inglês…">
        <Input value={s.focus} onChange={(e) => setStudy({ focus: e.target.value })} placeholder="O que você quer dominar?" />
      </Field>
      <div>
        <div className="mb-2 text-xs font-semibold text-muted">Dias de estudo</div>
        <div className="grid grid-cols-7 gap-1.5">
          {WEEKDAYS_SHORT.map((d, i) => (
            <button
              key={d}
              type="button"
              onClick={() => toggleDay(i)}
              className={cn("h-11 cursor-pointer rounded-xl text-xs font-semibold transition", s.studyDays.includes(i) ? "bg-primary text-on-primary" : "bg-surface-2 text-muted hover:text-ink")}
            >
              {d}
            </button>
          ))}
        </div>
      </div>
      <div className="grid grid-cols-2 gap-3">
        <Field label="Minutos por dia de estudo">
          <NumberStepper value={s.dailyMinutes} step={15} min={15} max={600} onChange={(dailyMinutes) => setStudy({ dailyMinutes, hoursPerWeek: +((dailyMinutes * s.studyDays.length) / 60).toFixed(1) })} suffix="min" />
        </Field>
        <Field label="Meta semanal">
          <NumberStepper value={s.hoursPerWeek} step={0.5} min={0.5} max={80} onChange={(hoursPerWeek) => setStudy({ hoursPerWeek })} suffix="h" />
        </Field>
        <Field label="Meta de consistência" hint="Dias seguidos estudando">
          <NumberStepper value={s.streakGoal} step={1} min={3} max={365} onChange={(streakGoal) => setStudy({ streakGoal })} suffix="dias" />
        </Field>
      </div>
      <Field label="Link do Logic Academy" hint="Endereço da sua área de aluno. O botão de acesso direto abre esse link.">
        <Input value={s.logicAcademyUrl} onChange={(e) => setStudy({ logicAcademyUrl: e.target.value })} placeholder="https://..." inputMode="url" />
      </Field>
    </div>
  );
}

// ------------------------------------------------------------------ 3. Treinos
const PLACE_ICON: Record<TrainingPlace, typeof Home> = { gym: Building2, home: Home, outdoor: Trees };

export function StepFitness({ draft, setDraft }: StepProps) {
  const f = draft.fitness;
  const setFit = (patch: Partial<Profile["fitness"]>) =>
    setDraft((p) => {
      const fitness = { ...p.fitness, ...patch };
      const nutrition = patch.goal && !p.nutrition.manualKcal ? { ...p.nutrition, strategy: strategyForGoal(patch.goal) } : p.nutrition;
      return withRecalc({ ...p, fitness, nutrition });
    });
  return (
    <div className="space-y-5">
      <div>
        <div className="mb-2 text-xs font-semibold text-muted">Objetivo principal</div>
        <div className="grid gap-2 sm:grid-cols-2">
          {(Object.keys(GOAL_LABEL) as FitnessGoal[]).map((g) => (
            <ChoiceCard key={g} selected={f.goal === g} onClick={() => setFit({ goal: g })} icon={<span className="text-base">{GOAL_LABEL[g].emoji}</span>} title={GOAL_LABEL[g].title} desc={GOAL_LABEL[g].desc} />
          ))}
        </div>
      </div>
      <div className="grid gap-3 sm:grid-cols-3">
        {(Object.keys(LEVEL_LABEL) as FitnessLevel[]).map((l) => (
          <ChoiceCard key={l} selected={f.level === l} onClick={() => setFit({ level: l })} icon={l === "beginner" ? <Bike className="size-4" /> : l === "intermediate" ? <Dumbbell className="size-4" /> : <Mountain className="size-4" />} title={LEVEL_LABEL[l]} />
        ))}
      </div>
      <div className="grid grid-cols-2 gap-3">
        <Field label="Treinos por semana">
          <NumberStepper value={f.daysPerWeek} min={1} max={7} onChange={(daysPerWeek) => setFit({ daysPerWeek })} suffix="dias" />
        </Field>
        <Field label="Tempo por sessão">
          <NumberStepper value={f.minutesPerSession} step={15} min={15} max={180} onChange={(minutesPerSession) => setFit({ minutesPerSession })} suffix="min" />
        </Field>
      </div>
      <div>
        <div className="mb-2 text-xs font-semibold text-muted">Onde você treina</div>
        <div className="grid grid-cols-3 gap-2">
          {(Object.keys(PLACE_LABEL) as TrainingPlace[]).map((pl) => {
            const Icon = PLACE_ICON[pl];
            return <ChoiceCard key={pl} selected={f.place === pl} onClick={() => setFit({ place: pl })} icon={<Icon className="size-4" />} title={PLACE_LABEL[pl]} />;
          })}
        </div>
      </div>
    </div>
  );
}

// ------------------------------------------------------------------ 4. Alimentação
export function StepNutrition({ draft, setDraft }: StepProps) {
  const n = draft.nutrition;
  const setN = (patch: Partial<Profile["nutrition"]>) => setDraft((p) => withRecalc({ ...p, nutrition: { ...p.nutrition, ...patch } }));
  const setManual = (patch: Partial<Profile["nutrition"]>) => setDraft((p) => ({ ...p, nutrition: { ...p.nutrition, ...patch } }));
  const macroKcal = kcalFromMacros(n.proteinG, n.carbsG, n.fatG);

  return (
    <div className="space-y-5">
      <div>
        <div className="mb-2 text-xs font-semibold text-muted">Objetivo calórico</div>
        <div className="grid gap-2 sm:grid-cols-3">
          {(Object.keys(STRATEGY_LABEL) as CalorieStrategy[]).map((s) => (
            <ChoiceCard key={s} selected={n.strategy === s} onClick={() => setN({ strategy: s, manualKcal: false })} icon={<Flame className="size-4" />} title={STRATEGY_LABEL[s].title} desc={STRATEGY_LABEL[s].desc} />
          ))}
        </div>
      </div>
      <div>
        <div className="mb-2 text-xs font-semibold text-muted">Estrutura de macronutrientes</div>
        <div className="grid gap-2 sm:grid-cols-2">
          {(Object.keys(MACRO_LABEL) as MacroPreset[]).map((m) => (
            <ChoiceCard key={m} selected={n.macroPreset === m} onClick={() => (m === "custom" ? setManual({ macroPreset: m, manualKcal: true }) : setN({ macroPreset: m }))} icon={<Apple className="size-4" />} title={MACRO_LABEL[m].title} desc={MACRO_LABEL[m].desc} />
          ))}
        </div>
      </div>

      <div className="rounded-2xl border border-line bg-surface-2/60 p-4">
        <div className="mb-3 flex items-center justify-between">
          <div className="text-sm font-semibold">Suas metas diárias</div>
          {(n.manualKcal || n.manualWater) && (
            <button className="cursor-pointer text-xs font-semibold text-primary" onClick={() => setN({ manualKcal: false, manualWater: false, macroPreset: n.macroPreset === "custom" ? "balanced" : n.macroPreset })}>
              Recalcular automaticamente
            </button>
          )}
        </div>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Field label="Calorias (kcal)">
            <NumberStepper value={n.kcal} step={50} min={1000} max={6000} onChange={(kcal) => (n.macroPreset === "custom" ? setManual({ kcal, manualKcal: true }) : setDraft((p) => withRecalc({ ...p, nutrition: { ...p.nutrition, kcal, manualKcal: true } })))} />
          </Field>
          <Field label="Proteínas (g)">
            <NumberStepper value={n.proteinG} step={5} max={500} onChange={(proteinG) => setManual({ proteinG, macroPreset: "custom", manualKcal: true })} />
          </Field>
          <Field label="Carboidratos (g)">
            <NumberStepper value={n.carbsG} step={5} max={900} onChange={(carbsG) => setManual({ carbsG, macroPreset: "custom", manualKcal: true })} />
          </Field>
          <Field label="Gorduras (g)">
            <NumberStepper value={n.fatG} step={5} max={400} onChange={(fatG) => setManual({ fatG, macroPreset: "custom", manualKcal: true })} />
          </Field>
        </div>
        {n.macroPreset === "custom" && Math.abs(macroKcal - n.kcal) > 60 && (
          <p className="mt-2 text-xs text-warning">Os macros somam {fmtInt(macroKcal)} kcal — diferente da meta de {fmtInt(n.kcal)} kcal.</p>
        )}
        <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Field label="Meta de água" hint={n.manualWater ? "Ajustada manualmente" : "35 ml/kg + treinos"}>
            <NumberStepper value={n.waterMl} step={100} min={1000} max={8000} onChange={(waterMl) => setManual({ waterMl, manualWater: true })} suffix="ml" />
          </Field>
          <Field label="Acorda às">
            <NumberStepper value={n.wakeHour} min={0} max={23} onChange={(wakeHour) => setManual({ wakeHour })} suffix="h" />
          </Field>
          <Field label="Dorme às">
            <NumberStepper value={n.sleepHour} min={0} max={23} onChange={(sleepHour) => setManual({ sleepHour })} suffix="h" />
          </Field>
          <Stat label="Água" value={fmtMl(n.waterMl)} sub="por dia" color="var(--c-water)" />
        </div>
      </div>
    </div>
  );
}
