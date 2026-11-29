import { useState } from "react";
import { CalendarPlus, Flame, Timer } from "lucide-react";
import type { CardioOption } from "@/types";
import { CARDIO, CARDIO_INTENSITY_COLOR } from "@/data/cardio";
import { useTraining } from "@/store/training";
import { Badge, Button, Field, Modal, NumberStepper } from "@/components/ui";
import { cn, WEEKDAYS, WEEKDAYS_SHORT } from "@/lib/utils";
import { ExerciseImage } from "./ExerciseImage";

export function CardioView() {
  const [sel, setSel] = useState<CardioOption | null>(null);
  const [days, setDays] = useState<number[]>([]);
  const [minutes, setMinutes] = useState(30);
  const { week, setDay } = useTraining();

  const openFor = (c: CardioOption) => { setSel(c); setMinutes(c.durationMin); setDays([]); };
  const save = () => {
    if (!sel) return;
    for (const d of days) setDay(d, (p) => ({ ...p, rest: false, cardio: [...p.cardio.filter((x) => x.cardioId !== sel.id), { cardioId: sel.id, durationMin: minutes }] }));
    setSel(null);
  };

  return (
    <>
      <p className="mb-4 text-sm text-muted">Escolha corridas e cardios e encaixe nos dias da sua semana — sozinhos ou junto com a musculação.</p>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {CARDIO.map((c) => (
          <div key={c.id} className="flex flex-col overflow-hidden rounded-2xl border border-line bg-surface shadow-card">
            <ExerciseImage imageId={c.imageId} alt={c.name} className="aspect-[16/9] w-full" />
            <div className="flex flex-1 flex-col p-4">
              <div className="flex items-start justify-between gap-2">
                <h3 className="font-semibold">{c.name}</h3>
                <Badge tone={CARDIO_INTENSITY_COLOR[c.intensity]} className="capitalize">{c.intensity}</Badge>
              </div>
              <p className="mt-1 flex-1 text-sm text-muted">{c.description}</p>
              <div className="mt-3 flex items-center gap-3 text-xs text-muted">
                <span className="flex items-center gap-1"><Timer className="size-3.5" /> {c.durationMin} min</span>
                <span className="flex items-center gap-1"><Flame className="size-3.5" /> ~{c.kcalPerMin * c.durationMin} kcal</span>
              </div>
              <Button variant="soft" className="mt-3" onClick={() => openFor(c)}><CalendarPlus className="size-4" /> Encaixar na semana</Button>
            </div>
          </div>
        ))}
      </div>
      {sel && (
        <Modal open onClose={() => setSel(null)} title={sel.name} footer={<Button className="w-full" disabled={days.length === 0} onClick={save}>Adicionar em {days.length} dia(s)</Button>}>
          <ul className="mb-4 space-y-1.5">
            {sel.howTo.map((h, i) => <li key={i} className="flex gap-2 text-sm text-muted"><span className="font-bold text-primary">{i + 1}.</span>{h}</li>)}
          </ul>
          <Field label="Duração"><NumberStepper value={minutes} step={5} min={5} max={240} onChange={setMinutes} suffix="min" /></Field>
          <div className="mt-4 mb-2 text-xs font-semibold text-muted">Em quais dias?</div>
          <div className="grid grid-cols-7 gap-1.5">
            {WEEKDAYS_SHORT.map((d, i) => (
              <button key={d} title={WEEKDAYS[i]} onClick={() => setDays(days.includes(i) ? days.filter((x) => x !== i) : [...days, i])} className={cn("flex h-14 cursor-pointer flex-col items-center justify-center rounded-xl text-xs font-semibold transition", days.includes(i) ? "bg-primary text-on-primary" : "bg-surface-2 text-muted")}>
                {d}
                <span className="text-[9px] font-normal opacity-80">{week[i].rest ? "descanso" : week[i].workoutIds.length ? "treino" : "livre"}</span>
              </button>
            ))}
          </div>
          <p className="mt-2 text-[11px] text-faint">Dias marcados como descanso viram dias de treino (cardio).</p>
        </Modal>
      )}
    </>
  );
}
