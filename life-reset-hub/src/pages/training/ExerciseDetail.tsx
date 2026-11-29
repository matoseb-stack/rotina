import { AlertTriangle, CheckCircle2, ListOrdered, PersonStanding, Shuffle } from "lucide-react";
import type { Exercise } from "@/types";
import { Badge, Modal } from "@/components/ui";
import { CATEGORY_LABEL } from "@/data/exercises";
import { LEVEL_LABEL } from "@/lib/labels";
import { ExerciseImage } from "./ExerciseImage";

export function ExerciseDetail({ exercise, onClose, footer }: { exercise: Exercise | null; onClose: () => void; footer?: React.ReactNode }) {
  if (!exercise) return null;
  const e = exercise;
  return (
    <Modal open onClose={onClose} title={e.name} wide footer={footer}>
      <div className="grid gap-5 md:grid-cols-2">
        <div>
          <ExerciseImage imageId={e.imageId} alt={e.name} animate className="aspect-[4/3] w-full rounded-2xl border border-line" />
          <p className="mt-1.5 text-center text-[10px] text-faint">Demonstração: posição inicial ↔ final</p>
          <div className="mt-3 flex flex-wrap gap-1.5">
            <Badge>{CATEGORY_LABEL[e.category]}</Badge>
            <Badge tone="neutral">{LEVEL_LABEL[e.level]}</Badge>
            <Badge tone="secondary">{e.equipment}</Badge>
          </div>
          <div className="mt-3 flex flex-wrap gap-1.5">
            {e.muscles.map((m) => <Badge key={m} tone="neutral" className="capitalize">{m}</Badge>)}
          </div>
          {e.aka && <p className="mt-3 text-xs text-faint">Também conhecido como: <i>{e.aka}</i></p>}
        </div>
        <div className="space-y-4">
          <section>
            <h4 className="mb-2 flex items-center gap-2 text-sm font-semibold"><ListOrdered className="size-4 text-primary" /> Execução passo a passo</h4>
            <ol className="space-y-2">
              {e.steps.map((s, i) => (
                <li key={i} className="flex gap-3 text-sm">
                  <span className="grid size-6 shrink-0 place-items-center rounded-full bg-primary-soft text-xs font-bold text-primary">{i + 1}</span>
                  <span className="pt-0.5 text-ink/90">{s}</span>
                </li>
              ))}
            </ol>
          </section>
          <section>
            <h4 className="mb-2 flex items-center gap-2 text-sm font-semibold"><PersonStanding className="size-4 text-success" /> Postura</h4>
            <ul className="space-y-1.5">
              {e.posture.map((s, i) => <li key={i} className="flex gap-2 text-sm text-muted"><CheckCircle2 className="mt-0.5 size-4 shrink-0 text-success" />{s}</li>)}
            </ul>
          </section>
          <section>
            <h4 className="mb-2 flex items-center gap-2 text-sm font-semibold"><AlertTriangle className="size-4 text-warning" /> Pontos de atenção</h4>
            <ul className="space-y-1.5">
              {e.cautions.map((s, i) => <li key={i} className="flex gap-2 text-sm text-muted"><AlertTriangle className="mt-0.5 size-4 shrink-0 text-warning" />{s}</li>)}
            </ul>
          </section>
          {e.variations && (
            <section>
              <h4 className="mb-2 flex items-center gap-2 text-sm font-semibold"><Shuffle className="size-4 text-secondary" /> Variações</h4>
              <div className="flex flex-wrap gap-1.5">{e.variations.map((v) => <Badge key={v} tone="secondary">{v}</Badge>)}</div>
            </section>
          )}
        </div>
      </div>
    </Modal>
  );
}
