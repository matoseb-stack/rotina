import { useMemo, useState } from "react";
import { Plus, Search } from "lucide-react";
import type { Exercise, ExerciseCategory, Muscle } from "@/types";
import { CATEGORY_LABEL, EXERCISES } from "@/data/exercises";
import { Badge, Button, Input, Segmented } from "@/components/ui";
import { cn } from "@/lib/utils";
import { ExerciseImage } from "./ExerciseImage";
import { ExerciseDetail } from "./ExerciseDetail";

const MUSCLES: Muscle[] = ["peito", "costas", "ombros", "bíceps", "tríceps", "quadríceps", "posteriores", "glúteos", "panturrilhas", "abdômen", "lombar", "trapézio"];

/** Catálogo com busca e filtros. Em modo "picker" permite selecionar exercícios para um treino. */
export function ExerciseCatalog({ onPick, picked = [] }: { onPick?: (e: Exercise) => void; picked?: string[] }) {
  const [q, setQ] = useState("");
  const [cat, setCat] = useState<ExerciseCategory | "all">("all");
  const [muscle, setMuscle] = useState<Muscle | null>(null);
  const [open, setOpen] = useState<Exercise | null>(null);

  const list = useMemo(() => {
    const nq = q.trim().toLowerCase().normalize("NFD").replace(/\p{Diacritic}/gu, "");
    return EXERCISES.filter((e) => {
      if (cat !== "all" && e.category !== cat) return false;
      if (muscle && !e.muscles.includes(muscle)) return false;
      if (!nq) return true;
      const hay = `${e.name} ${e.aka ?? ""} ${e.muscles.join(" ")} ${e.equipment}`.toLowerCase().normalize("NFD").replace(/\p{Diacritic}/gu, "");
      return hay.includes(nq);
    });
  }, [q, cat, muscle]);

  return (
    <div>
      <div className="relative mb-3">
        <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-faint" />
        <Input className="pl-9" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Buscar por nome, músculo ou equipamento…" />
      </div>
      <Segmented
        size="sm"
        className="mb-2"
        value={cat}
        onChange={setCat}
        options={[{ value: "all" as const, label: "Todos" }, ...(Object.keys(CATEGORY_LABEL) as ExerciseCategory[]).filter((c) => c !== "cardio").map((c) => ({ value: c, label: CATEGORY_LABEL[c] }))]}
      />
      <div className="scrollbar-none mb-4 flex gap-1.5 overflow-x-auto pb-1">
        {MUSCLES.map((m) => (
          <button key={m} onClick={() => setMuscle(muscle === m ? null : m)} className={cn("h-7 shrink-0 cursor-pointer rounded-full border px-3 text-xs font-medium capitalize transition", muscle === m ? "border-primary bg-primary text-on-primary" : "border-line text-muted hover:text-ink")}>
            {m}
          </button>
        ))}
      </div>
      <div className="mb-2 text-xs text-faint">{list.length} exercícios</div>
      <div className={cn("grid gap-3", onPick ? "grid-cols-1 sm:grid-cols-2" : "grid-cols-2 sm:grid-cols-3 lg:grid-cols-4")}>
        {list.map((e) => {
          const isPicked = picked.includes(e.id);
          return onPick ? (
            <div key={e.id} className={cn("flex items-center gap-3 rounded-2xl border p-2 transition", isPicked ? "border-primary bg-primary-soft" : "border-line bg-surface")}>
              <button onClick={() => setOpen(e)} className="cursor-pointer"><ExerciseImage imageId={e.imageId} alt={e.name} className="size-14 rounded-xl" /></button>
              <button onClick={() => setOpen(e)} className="min-w-0 flex-1 cursor-pointer text-left">
                <div className="truncate text-sm font-semibold">{e.name}</div>
                <div className="truncate text-[11px] capitalize text-muted">{e.muscles.slice(0, 3).join(" · ")}</div>
              </button>
              <Button size="icon" variant={isPicked ? "primary" : "soft"} onClick={() => onPick(e)} aria-label="Adicionar ao treino"><Plus className="size-4" /></Button>
            </div>
          ) : (
            <button key={e.id} onClick={() => setOpen(e)} className="group cursor-pointer overflow-hidden rounded-2xl border border-line bg-surface text-left shadow-card transition hover:-translate-y-0.5 hover:border-primary/40">
              <ExerciseImage imageId={e.imageId} alt={e.name} className="aspect-[4/3] w-full" />
              <div className="p-3">
                <div className="line-clamp-2 text-sm font-semibold leading-snug">{e.name}</div>
                <div className="mt-1.5 flex flex-wrap gap-1">
                  <Badge tone="neutral" className="capitalize">{e.muscles[0]}</Badge>
                  <Badge tone="primary">{CATEGORY_LABEL[e.category]}</Badge>
                </div>
              </div>
            </button>
          );
        })}
      </div>
      <ExerciseDetail
        exercise={open}
        onClose={() => setOpen(null)}
        footer={onPick && open ? (
          <Button className="w-full" onClick={() => { onPick(open); setOpen(null); }}><Plus className="size-4" /> Adicionar ao treino</Button>
        ) : undefined}
      />
    </div>
  );
}
