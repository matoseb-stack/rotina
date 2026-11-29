import { useState } from "react";
import { ArrowDown, ArrowUp, Library, Trash2 } from "lucide-react";
import type { Workout } from "@/types";
import { exerciseById } from "@/data/exercises";
import { Button, Field, Input, Modal, NumberStepper } from "@/components/ui";
import { cn } from "@/lib/utils";
import { ExerciseImage } from "./ExerciseImage";
import { ExerciseCatalog } from "./ExerciseCatalog";

export const WORKOUT_COLORS = ["primary", "secondary", "success", "warning", "danger", "info", "fat"] as const;
export const colorVar = (c: string) => `var(--c-${c === "fat" ? "fat" : c})`;

export function WorkoutEditor({ initial, onClose, onSave }: { initial: Workout; onClose: () => void; onSave: (w: Workout) => void }) {
  const [w, setW] = useState<Workout>(initial);
  const [picking, setPicking] = useState(initial.items.length === 0);

  const move = (i: number, d: -1 | 1) =>
    setW((x) => {
      const items = [...x.items];
      const j = i + d;
      if (j < 0 || j >= items.length) return x;
      [items[i], items[j]] = [items[j], items[i]];
      return { ...x, items };
    });

  return (
    <Modal
      open
      wide
      onClose={onClose}
      title={picking ? "Escolher exercícios" : initial.name ? "Editar treino" : "Novo treino"}
      footer={
        picking ? (
          <Button className="w-full" onClick={() => setPicking(false)}>Concluir seleção ({w.items.length})</Button>
        ) : (
          <div className="flex gap-2">
            <Button variant="outline" onClick={() => setPicking(true)}><Library className="size-4" /> Catálogo</Button>
            <Button className="flex-1" disabled={!w.name.trim() || w.items.length === 0} onClick={() => onSave(w)}>Salvar treino</Button>
          </div>
        )
      }
    >
      {picking ? (
        <ExerciseCatalog
          picked={w.items.map((i) => i.exerciseId)}
          onPick={(e) =>
            setW((x) =>
              x.items.some((i) => i.exerciseId === e.id)
                ? { ...x, items: x.items.filter((i) => i.exerciseId !== e.id) }
                : { ...x, items: [...x.items, { exerciseId: e.id, sets: 3, reps: e.category === "mobility" || e.category === "core" ? "30s" : "10-12", restSec: 75 }] },
            )
          }
        />
      ) : (
        <div className="space-y-4">
          <Field label="Nome do treino">
            <Input value={w.name} onChange={(e) => setW({ ...w, name: e.target.value })} placeholder="Ex.: Treino A — Peito e tríceps" />
          </Field>
          <div>
            <div className="mb-1.5 text-xs font-semibold text-muted">Cor</div>
            <div className="flex gap-2">
              {WORKOUT_COLORS.map((c) => (
                <button key={c} onClick={() => setW({ ...w, color: c })} className={cn("size-8 cursor-pointer rounded-full ring-offset-2 ring-offset-surface transition", w.color === c && "ring-2 ring-ink")} style={{ background: colorVar(c) }} aria-label={c} />
              ))}
            </div>
          </div>
          <div className="space-y-2">
            {w.items.map((it, i) => {
              const ex = exerciseById(it.exerciseId);
              return (
                <div key={it.exerciseId} className="rounded-2xl border border-line p-3">
                  <div className="flex items-center gap-3">
                    <ExerciseImage imageId={ex?.imageId} alt={ex?.name ?? ""} className="size-12 rounded-xl" />
                    <div className="min-w-0 flex-1">
                      <div className="truncate text-sm font-semibold">{i + 1}. {ex?.name ?? it.exerciseId}</div>
                      <div className="truncate text-[11px] capitalize text-muted">{ex?.muscles.slice(0, 3).join(" · ")}</div>
                    </div>
                    <div className="flex">
                      <Button variant="ghost" size="icon" onClick={() => move(i, -1)} aria-label="Subir"><ArrowUp className="size-4" /></Button>
                      <Button variant="ghost" size="icon" onClick={() => move(i, 1)} aria-label="Descer"><ArrowDown className="size-4" /></Button>
                      <Button variant="ghost" size="icon" onClick={() => setW({ ...w, items: w.items.filter((_, j) => j !== i) })} aria-label="Remover"><Trash2 className="size-4 text-danger" /></Button>
                    </div>
                  </div>
                  <div className="mt-3 grid grid-cols-3 gap-2">
                    <Field label="Séries"><NumberStepper value={it.sets} min={1} max={10} onChange={(sets) => setW({ ...w, items: w.items.map((x, j) => (j === i ? { ...x, sets } : x)) })} /></Field>
                    <Field label="Repetições"><Input value={it.reps} onChange={(e) => setW({ ...w, items: w.items.map((x, j) => (j === i ? { ...x, reps: e.target.value } : x)) })} /></Field>
                    <Field label="Descanso (s)"><NumberStepper value={it.restSec} step={15} min={0} max={600} onChange={(restSec) => setW({ ...w, items: w.items.map((x, j) => (j === i ? { ...x, restSec } : x)) })} /></Field>
                  </div>
                </div>
              );
            })}
            {w.items.length === 0 && <p className="py-6 text-center text-sm text-faint">Adicione exercícios pelo catálogo.</p>}
          </div>
        </div>
      )}
    </Modal>
  );
}
