import { useState } from "react";
import { Clock, Dumbbell, Pencil, Plus, Trash2 } from "lucide-react";
import type { Workout } from "@/types";
import { useTraining } from "@/store/training";
import { exerciseById } from "@/data/exercises";
import { Button, Card, EmptyState } from "@/components/ui";
import { uid } from "@/lib/utils";
import { ExerciseImage } from "./ExerciseImage";
import { ExerciseDetail } from "./ExerciseDetail";
import { colorVar, WorkoutEditor } from "./WorkoutEditor";

export const estimateMinutes = (w: Workout) =>
  Math.round(w.items.reduce((a, i) => a + i.sets * (45 + i.restSec), 0) / 60);

export function WorkoutsView({ onGoTemplates }: { onGoTemplates: () => void }) {
  const { workouts, upsertWorkout, deleteWorkout } = useTraining();
  const [editing, setEditing] = useState<Workout | null>(null);
  const [detail, setDetail] = useState<string | null>(null);

  return (
    <>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-muted">Monte seus treinos escolhendo os exercícios, séries, repetições e descanso.</p>
        <Button onClick={() => setEditing({ id: uid(), name: "", color: "primary", items: [] })}><Plus className="size-4" /> Novo treino</Button>
      </div>
      {workouts.length === 0 ? (
        <EmptyState
          icon={<Dumbbell className="size-5" />}
          title="Nenhum treino criado"
          desc="Crie do zero ou aplique um modelo pronto (PPL, Upper/Lower, emagrecimento…) e personalize."
          action={<div className="flex gap-2"><Button variant="soft" onClick={onGoTemplates}>Ver modelos</Button><Button onClick={() => setEditing({ id: uid(), name: "", color: "primary", items: [] })}>Criar treino</Button></div>}
        />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {workouts.map((w) => (
            <Card key={w.id} className="overflow-hidden p-0 sm:p-0">
              <div className="h-1.5" style={{ background: colorVar(w.color) }} />
              <div className="p-4">
                <div className="mb-3 flex items-start justify-between gap-2">
                  <div>
                    <h3 className="font-semibold">{w.name}</h3>
                    <div className="mt-0.5 flex items-center gap-3 text-xs text-muted">
                      <span>{w.items.length} exercícios</span>
                      <span className="flex items-center gap-1"><Clock className="size-3" /> ~{estimateMinutes(w)} min</span>
                    </div>
                  </div>
                  <div className="flex">
                    <Button variant="ghost" size="icon" onClick={() => setEditing(w)} aria-label="Editar"><Pencil className="size-4" /></Button>
                    <Button variant="ghost" size="icon" onClick={() => confirm(`Excluir "${w.name}"?`) && deleteWorkout(w.id)} aria-label="Excluir"><Trash2 className="size-4 text-danger" /></Button>
                  </div>
                </div>
                <ul className="space-y-1">
                  {w.items.map((it) => {
                    const ex = exerciseById(it.exerciseId);
                    return (
                      <li key={it.exerciseId}>
                        <button onClick={() => setDetail(it.exerciseId)} className="flex w-full cursor-pointer items-center gap-3 rounded-xl p-1.5 text-left hover:bg-surface-2">
                          <ExerciseImage imageId={ex?.imageId} alt={ex?.name ?? ""} className="size-10 rounded-lg" />
                          <span className="min-w-0 flex-1 truncate text-sm">{ex?.name}</span>
                          <span className="shrink-0 text-xs font-semibold text-muted">{it.sets}×{it.reps}</span>
                        </button>
                      </li>
                    );
                  })}
                </ul>
              </div>
            </Card>
          ))}
        </div>
      )}
      {editing && <WorkoutEditor initial={editing} onClose={() => setEditing(null)} onSave={(w) => { upsertWorkout(w); setEditing(null); }} />}
      <ExerciseDetail exercise={detail ? exerciseById(detail) ?? null : null} onClose={() => setDetail(null)} />
    </>
  );
}
