import { CalendarDays, Check, Sparkles } from "lucide-react";
import { TEMPLATES } from "@/data/templates";
import { useTraining } from "@/store/training";
import { useProfile } from "@/store/profile";
import { recommendTemplate } from "@/lib/recommend";
import { GOAL_LABEL, LEVEL_LABEL } from "@/lib/labels";
import { Badge, Button, Card } from "@/components/ui";
import { cn, WEEKDAYS_SHORT } from "@/lib/utils";

export function TemplatesView({ onApplied }: { onApplied: () => void }) {
  const { templateId, applyTemplate, workouts } = useTraining();
  const fitness = useProfile((s) => s.profile.fitness);
  const rec = recommendTemplate(fitness);

  return (
    <>
      <p className="mb-4 text-sm text-muted">Rotinas famosas e funcionais, prontas para aplicar. Depois de aplicar, personalize exercícios, dias e cardio à vontade.</p>
      <div className="grid gap-4 md:grid-cols-2">
        {[rec, ...TEMPLATES.filter((t) => t.id !== rec.id)].map((t) => (
          <Card key={t.id} className={cn("flex flex-col", t.id === rec.id && "border-primary/50 ring-4 ring-primary/10")}>
            <div className="mb-2 flex flex-wrap items-center gap-1.5">
              {t.id === rec.id && <Badge><Sparkles className="size-3" /> Recomendado para você</Badge>}
              {templateId === t.id && <Badge tone="success"><Check className="size-3" /> Em uso</Badge>}
              <Badge tone="neutral">{LEVEL_LABEL[t.level]}</Badge>
            </div>
            <h3 className="text-lg font-bold">{t.name}</h3>
            <p className="text-sm font-medium text-primary">{t.tagline}</p>
            <p className="mt-2 flex-1 text-sm text-muted">{t.description}</p>
            <div className="mt-3 flex flex-wrap gap-1.5">
              {t.goals.map((g) => <Badge key={g} tone="secondary">{GOAL_LABEL[g].emoji} {GOAL_LABEL[g].title}</Badge>)}
            </div>
            <div className="mt-4 grid grid-cols-7 gap-1">
              {t.schedule.map((s, i) => {
                const label = s === "rest" ? "—" : s.w?.length ? t.workouts[s.w[0]].name.split(/[—-]/)[0].trim().slice(0, 8) : "Cardio";
                return (
                  <div key={i} className={cn("rounded-lg px-1 py-1.5 text-center", s === "rest" ? "bg-surface-2 text-faint" : "bg-primary-soft text-primary")}>
                    <div className="text-[9px] font-semibold uppercase opacity-70">{WEEKDAYS_SHORT[i]}</div>
                    <div className="truncate text-[10px] font-bold">{label}</div>
                  </div>
                );
              })}
            </div>
            <Button
              className="mt-4"
              variant={templateId === t.id ? "outline" : "primary"}
              onClick={() => {
                if (workouts.length && !confirm("Aplicar o modelo substitui seus treinos e sua semana atuais. Continuar?")) return;
                applyTemplate(t.id);
                onApplied();
              }}
            >
              <CalendarDays className="size-4" /> {templateId === t.id ? "Reaplicar modelo" : "Aplicar modelo"}
            </Button>
          </Card>
        ))}
      </div>
    </>
  );
}
