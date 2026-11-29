import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowLeft, ArrowRight, BookOpen, Check, Dumbbell, Sparkles, UserRound, Utensils } from "lucide-react";
import { useProfile } from "@/store/profile";
import { useTraining } from "@/store/training";
import { starterRoutine, useRoutine } from "@/store/routine";
import { Button, Card, Stat } from "@/components/ui";
import { StepBody, StepFitness, StepNutrition, StepStudy } from "./onboardingSteps";
import { recommendTemplate } from "@/lib/recommend";
import { GOAL_LABEL, LEVEL_LABEL, STRATEGY_LABEL } from "@/lib/labels";
import { cn, fmtInt, fmtMl } from "@/lib/utils";
import type { Profile } from "@/types";

const STEPS = [
  { key: "body", title: "Sobre você", subtitle: "Dados para calibrar metabolismo, calorias e hidratação.", icon: UserRound },
  { key: "study", title: "Estudos", subtitle: "Foco, carga horária e consistência — integrado ao Logic Academy.", icon: BookOpen },
  { key: "fitness", title: "Treinos", subtitle: "Objetivo, nível, frequência e disponibilidade.", icon: Dumbbell },
  { key: "nutrition", title: "Alimentação", subtitle: "Objetivo calórico, macros e meta de água (ajuste se quiser).", icon: Utensils },
  { key: "summary", title: "Seu plano", subtitle: "Confira tudo. Você pode editar a triagem quando quiser no Perfil.", icon: Sparkles },
] as const;

export function OnboardingPage() {
  const stored = useProfile((s) => s.profile);
  const save = useProfile((s) => s.save);
  const applyTemplate = useTraining((s) => s.applyTemplate);
  const hasWorkouts = useTraining((s) => s.workouts.length > 0);
  const navigate = useNavigate();
  const [draft, setDraftState] = useState<Profile>(stored);
  const [step, setStep] = useState(0);
  const [applyTpl, setApplyTpl] = useState(!hasWorkouts);
  const setDraft = (fn: (p: Profile) => Profile) => setDraftState((p) => fn(p));
  const editing = Boolean(stored.completedAt);

  const tpl = recommendTemplate(draft.fitness);
  const S = STEPS[step];
  const last = step === STEPS.length - 1;

  const finish = () => {
    save({ ...draft, completedAt: draft.completedAt ?? new Date().toISOString() });
    if (applyTpl) applyTemplate(tpl.id);
    const routine = useRoutine.getState();
    if (!routine.seeded && routine.tasks.length === 0) {
      const r = starterRoutine({ wakeHour: draft.nutrition.wakeHour, sleepHour: draft.nutrition.sleepHour, studyDays: draft.study.studyDays, studyMinutes: draft.study.dailyMinutes });
      routine.seed(r.tasks, r.habits);
    }
    navigate("/", { replace: true });
  };

  return (
    <div className="min-h-dvh bg-bg">
      <div className="mx-auto flex min-h-dvh max-w-2xl flex-col px-4 pb-6 pt-6 sm:pt-10">
        <div className="mb-6 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="grid size-9 place-items-center rounded-xl bg-gradient-to-br from-primary to-secondary text-on-primary">
              <Sparkles className="size-4" />
            </div>
            <div>
              <div className="text-sm font-bold">Triagem inicial</div>
              <div className="text-[11px] text-faint">Etapa {step + 1} de {STEPS.length}</div>
            </div>
          </div>
          {editing && <Button variant="ghost" size="sm" onClick={() => navigate(-1)}>Cancelar</Button>}
        </div>

        {/* progresso */}
        <div className="mb-6 flex gap-1.5">
          {STEPS.map((s, i) => (
            <button key={s.key} onClick={() => setStep(i)} className="h-1.5 flex-1 cursor-pointer overflow-hidden rounded-full bg-surface-2" aria-label={s.title}>
              <div className={cn("h-full rounded-full bg-primary transition-all duration-500", i <= step ? "w-full" : "w-0")} />
            </button>
          ))}
        </div>

        <div key={S.key} className="page-in flex-1">
          <div className="mb-5 flex items-center gap-3">
            <div className="grid size-11 place-items-center rounded-2xl bg-primary-soft text-primary"><S.icon className="size-5" /></div>
            <div>
              <h1 className="text-xl font-bold tracking-tight sm:text-2xl">{S.title}</h1>
              <p className="text-sm text-muted">{S.subtitle}</p>
            </div>
          </div>

          {S.key === "body" && <StepBody draft={draft} setDraft={setDraft} />}
          {S.key === "study" && <StepStudy draft={draft} setDraft={setDraft} />}
          {S.key === "fitness" && <StepFitness draft={draft} setDraft={setDraft} />}
          {S.key === "nutrition" && <StepNutrition draft={draft} setDraft={setDraft} />}
          {S.key === "summary" && (
            <div className="space-y-4">
              <Card>
                <div className="mb-3 flex items-center gap-2 text-sm font-semibold"><BookOpen className="size-4 text-primary" /> Estudos</div>
                <div className="grid grid-cols-3 gap-2">
                  <Stat label="Meta semanal" value={`${String(draft.study.hoursPerWeek).replace(".", ",")} h`} />
                  <Stat label="Por dia" value={`${draft.study.dailyMinutes} min`} />
                  <Stat label="Sequência" value={`${draft.study.streakGoal} dias`} />
                </div>
                {draft.study.focus && <p className="mt-3 text-sm text-muted">Foco: <b className="text-ink">{draft.study.focus}</b></p>}
              </Card>
              <Card>
                <div className="mb-3 flex items-center gap-2 text-sm font-semibold"><Dumbbell className="size-4 text-primary" /> Treinos</div>
                <p className="text-sm text-muted">
                  {GOAL_LABEL[draft.fitness.goal].emoji} <b className="text-ink">{GOAL_LABEL[draft.fitness.goal].title}</b> · {LEVEL_LABEL[draft.fitness.level]} · {draft.fitness.daysPerWeek}×/semana · {draft.fitness.minutesPerSession} min
                </p>
                <label className="mt-3 flex cursor-pointer items-start gap-3 rounded-xl border border-line p-3">
                  <input type="checkbox" className="mt-1 size-4 accent-[var(--c-primary)]" checked={applyTpl} onChange={(e) => setApplyTpl(e.target.checked)} />
                  <span className="text-sm">
                    Aplicar o modelo sugerido <b>{tpl.name}</b>
                    <span className="block text-xs text-muted">{tpl.tagline} — você pode customizar tudo depois.</span>
                  </span>
                </label>
              </Card>
              <Card>
                <div className="mb-3 flex items-center gap-2 text-sm font-semibold"><Utensils className="size-4 text-primary" /> Alimentação</div>
                <p className="mb-3 text-sm text-muted">{STRATEGY_LABEL[draft.nutrition.strategy].title}</p>
                <div className="grid grid-cols-2 gap-2 sm:grid-cols-5">
                  <Stat label="Calorias" value={fmtInt(draft.nutrition.kcal)} sub="kcal" color="var(--c-kcal)" />
                  <Stat label="Proteínas" value={`${draft.nutrition.proteinG} g`} color="var(--c-protein)" />
                  <Stat label="Carbos" value={`${draft.nutrition.carbsG} g`} color="var(--c-carbs)" />
                  <Stat label="Gorduras" value={`${draft.nutrition.fatG} g`} color="var(--c-fat)" />
                  <Stat label="Água" value={fmtMl(draft.nutrition.waterMl)} color="var(--c-water)" />
                </div>
              </Card>
              <Card>
                <div className="mb-1 flex items-center gap-2 text-sm font-semibold"><Sparkles className="size-4 text-primary" /> Rotina e hábitos</div>
                <p className="text-sm text-muted">Vamos montar uma rotina inicial com seus horários (acordar às {draft.nutrition.wakeHour}h, dormir às {draft.nutrition.sleepHour}h, estudo no Logic Academy) e 4 hábitos simples. Você ajusta tudo depois.</p>
              </Card>
              <p className="text-center text-[11px] text-faint">Estimativas baseadas em fórmulas científicas (Mifflin-St Jeor). Não substituem a orientação de um profissional.</p>
            </div>
          )}
        </div>

        <div className="pb-safe sticky bottom-0 mt-6 flex gap-3 bg-bg/90 py-3 backdrop-blur">
          {step > 0 && (
            <Button variant="outline" size="lg" onClick={() => setStep(step - 1)}>
              <ArrowLeft className="size-4" />
            </Button>
          )}
          <Button size="lg" className="flex-1" onClick={() => (last ? finish() : setStep(step + 1))} disabled={step === 0 && !draft.body.name.trim()}>
            {last ? (<><Check className="size-4" /> {editing ? "Salvar alterações" : "Começar minha mudança"}</>) : (<>Continuar <ArrowRight className="size-4" /></>)}
          </Button>
        </div>
      </div>
    </div>
  );
}
