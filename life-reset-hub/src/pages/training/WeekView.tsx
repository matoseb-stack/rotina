import { useState } from "react";
import { BedDouble, Check, Dumbbell, HeartPulse, Plus, Trash2 } from "lucide-react";
import { useTraining } from "@/store/training";
import { cardioById, CARDIO } from "@/data/cardio";
import { exerciseById } from "@/data/exercises";
import { Badge, Button, Card, NumberStepper, Select } from "@/components/ui";
import { cn, WEEKDAYS, WEEKDAYS_SHORT, weekKeys } from "@/lib/utils";
import { colorVar } from "./WorkoutEditor";
import { estimateMinutes } from "./WorkoutsView";
import { ExerciseImage } from "./ExerciseImage";

export function WeekView({ onGoTemplates }: { onGoTemplates: () => void }) {
  const { week, workouts, setDay, done, toggleDone } = useTraining();
  const todayIdx = new Date().getDay();
  const [sel, setSel] = useState(todayIdx);
  const [addW, setAddW] = useState("");
  const [addC, setAddC] = useState("");
  const keys = weekKeys();
  const d = week[sel];
  const isToday = sel === todayIdx;
  const doneLog = done[keys[sel]] ?? { workouts: [], cardio: [] };
  const wById = (id: string) => workouts.find((w) => w.id === id);
  const trainingDays = week.filter((x) => !x.rest && (x.workoutIds.length || x.cardio.length)).length;
  const restDays = week.filter((x) => x.rest).length;

  return (
    <>
      <div className="mb-4 flex flex-wrap items-center gap-2 text-sm">
        <Badge>{trainingDays} dias de treino</Badge>
        <Badge tone="neutral">{restDays} de descanso</Badge>
        {workouts.length === 0 && <Button size="sm" variant="soft" onClick={onGoTemplates}>Aplicar um modelo pronto</Button>}
      </div>

      {/* Visão da semana inteira */}
      <div className="scrollbar-none -mx-4 mb-5 flex gap-2 overflow-x-auto px-4 sm:mx-0 sm:grid sm:grid-cols-7 sm:px-0">
        {week.map((day, i) => {
          const dl = done[keys[i]];
          const total = day.workoutIds.length + day.cardio.length;
          const completed = (dl?.workouts.length ?? 0) + (dl?.cardio.length ?? 0);
          return (
            <button
              key={i}
              onClick={() => setSel(i)}
              className={cn(
                "flex w-[92px] shrink-0 cursor-pointer flex-col rounded-2xl border p-2.5 text-left transition sm:w-auto",
                sel === i ? "border-primary bg-primary-soft ring-4 ring-primary/10" : "border-line bg-surface hover:border-primary/40",
              )}
            >
              <div className="flex items-center justify-between">
                <span className={cn("text-xs font-bold", i === todayIdx ? "text-primary" : "text-muted")}>{WEEKDAYS_SHORT[i]}</span>
                {total > 0 && completed >= total && <Check className="size-3.5 text-success" strokeWidth={3} />}
              </div>
              <div className="mt-2 flex min-h-[46px] flex-col gap-1">
                {day.rest ? (
                  <span className="flex items-center gap-1 text-[11px] font-medium text-rest"><BedDouble className="size-3.5" /> Descanso</span>
                ) : total === 0 ? (
                  <span className="text-[11px] text-faint">Livre</span>
                ) : (
                  <>
                    {day.workoutIds.map((id) => {
                      const w = wById(id);
                      return w ? (
                        <span key={id} className="truncate rounded-md px-1.5 py-0.5 text-[10px] font-semibold text-on-primary" style={{ background: colorVar(w.color) }}>{w.name.split(/[—-]/)[0].trim()}</span>
                      ) : null;
                    })}
                    {day.cardio.map((c) => (
                      <span key={c.cardioId} className="truncate rounded-md bg-danger/12 px-1.5 py-0.5 text-[10px] font-semibold text-danger">{cardioById(c.cardioId)?.name.split(" ")[0]} {c.durationMin}′</span>
                    ))}
                  </>
                )}
              </div>
            </button>
          );
        })}
      </div>

      {/* Detalhe do dia */}
      <Card>
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-lg font-bold">{WEEKDAYS[sel]} {isToday && <Badge className="ml-1 align-middle">Hoje</Badge>}</h3>
            <p className="text-xs text-muted">{new Date(keys[sel] + "T12:00").toLocaleDateString("pt-BR", { day: "2-digit", month: "long" })}</p>
          </div>
          <Button variant={d.rest ? "primary" : "outline"} size="sm" onClick={() => setDay(sel, (p) => ({ ...p, rest: !p.rest }))}>
            <BedDouble className="size-4" /> {d.rest ? "Dia de descanso ✓" : "Marcar como descanso"}
          </Button>
        </div>

        {d.rest ? (
          <div className="rounded-2xl bg-surface-2 p-5 text-center">
            <BedDouble className="mx-auto mb-2 size-8 text-rest" />
            <div className="font-semibold">Descanso é parte do treino</div>
            <p className="mx-auto mt-1 max-w-md text-sm text-muted">A recuperação é quando o músculo cresce. Durma bem, hidrate-se e, se quiser, faça uma caminhada leve ou mobilidade.</p>
          </div>
        ) : (
          <div className="space-y-4">
            {d.workoutIds.map((id) => {
              const w = wById(id);
              if (!w) return null;
              const isDone = doneLog.workouts.includes(id);
              return (
                <div key={id} className="rounded-2xl border border-line p-3">
                  <div className="mb-2 flex flex-wrap items-center gap-3">
                    <div className="flex min-w-[180px] flex-1 items-center gap-3">
                      <div className="grid size-9 shrink-0 place-items-center rounded-xl text-on-primary" style={{ background: colorVar(w.color) }}><Dumbbell className="size-4" /></div>
                      <div className="min-w-0 flex-1">
                        <div className="truncate font-semibold">{w.name}</div>
                        <div className="text-[11px] text-muted">{w.items.length} exercícios · ~{estimateMinutes(w)} min</div>
                      </div>
                    </div>
                    <Button className="ml-auto" size="sm" variant={isDone ? "primary" : "soft"} onClick={() => toggleDone(keys[sel], "workouts", id)}><Check className="size-4" /> {isDone ? "Feito" : "Concluir"}</Button>
                    <Button size="icon" variant="ghost" onClick={() => setDay(sel, (p) => ({ ...p, workoutIds: p.workoutIds.filter((x) => x !== id) }))} aria-label="Remover do dia"><Trash2 className="size-4 text-danger" /></Button>
                  </div>
                  <div className="scrollbar-none flex gap-2 overflow-x-auto">
                    {w.items.map((it) => {
                      const ex = exerciseById(it.exerciseId);
                      return (
                        <div key={it.exerciseId} className="w-28 shrink-0">
                          <ExerciseImage imageId={ex?.imageId} alt={ex?.name ?? ""} className="aspect-square w-full rounded-xl" />
                          <div className="mt-1 line-clamp-2 text-[11px] font-medium leading-tight">{ex?.name}</div>
                          <div className="text-[10px] text-muted">{it.sets}×{it.reps}</div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              );
            })}
            {d.cardio.map((c) => {
              const opt = cardioById(c.cardioId);
              const isDone = doneLog.cardio.includes(c.cardioId);
              return (
                <div key={c.cardioId} className="flex flex-wrap items-center gap-3 rounded-2xl border border-line p-3">
                  <div className="flex min-w-[180px] flex-1 items-center gap-3">
                    <div className="grid size-9 shrink-0 place-items-center rounded-xl bg-danger/12 text-danger"><HeartPulse className="size-4" /></div>
                    <div className="min-w-0 flex-1">
                      <div className="truncate font-semibold">{opt?.name}</div>
                      <div className="text-[11px] text-muted"><span className="capitalize">{opt?.intensity}</span> · ~{(opt?.kcalPerMin ?? 0) * c.durationMin} kcal</div>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <div className="w-32"><NumberStepper value={c.durationMin} step={5} min={5} max={240} onChange={(m) => setDay(sel, (p) => ({ ...p, cardio: p.cardio.map((x) => (x.cardioId === c.cardioId ? { ...x, durationMin: m } : x)) }))} suffix="min" /></div>
                    <Button size="sm" variant={isDone ? "primary" : "soft"} onClick={() => toggleDone(keys[sel], "cardio", c.cardioId)}><Check className="size-4" /> {isDone ? "Feito" : "Concluir"}</Button>
                    <Button size="icon" variant="ghost" onClick={() => setDay(sel, (p) => ({ ...p, cardio: p.cardio.filter((x) => x.cardioId !== c.cardioId) }))} aria-label="Remover"><Trash2 className="size-4 text-danger" /></Button>
                  </div>
                </div>
              );
            })}
            {d.workoutIds.length === 0 && d.cardio.length === 0 && <p className="py-2 text-center text-sm text-faint">Nada planejado. Adicione um treino ou cardio abaixo.</p>}

            <div className="grid gap-3 border-t border-line pt-4 sm:grid-cols-2">
              <div className="flex gap-2">
                <Select value={addW} onChange={(e) => setAddW(e.target.value)} disabled={workouts.length === 0}>
                  <option value="">{workouts.length ? "Adicionar treino…" : "Crie um treino primeiro"}</option>
                  {workouts.filter((w) => !d.workoutIds.includes(w.id)).map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}
                </Select>
                <Button size="icon" className="size-10 shrink-0" disabled={!addW} onClick={() => { setDay(sel, (p) => ({ ...p, workoutIds: [...p.workoutIds, addW] })); setAddW(""); }} aria-label="Adicionar treino"><Plus className="size-4" /></Button>
              </div>
              <div className="flex gap-2">
                <Select value={addC} onChange={(e) => setAddC(e.target.value)}>
                  <option value="">Adicionar corrida / cardio…</option>
                  {CARDIO.filter((c) => !d.cardio.some((x) => x.cardioId === c.id)).map((c) => <option key={c.id} value={c.id}>{c.name} ({c.durationMin} min)</option>)}
                </Select>
                <Button size="icon" variant="secondary" className="size-10 shrink-0" disabled={!addC} onClick={() => { const c = cardioById(addC)!; setDay(sel, (p) => ({ ...p, cardio: [...p.cardio, { cardioId: c.id, durationMin: c.durationMin }] })); setAddC(""); }} aria-label="Adicionar cardio"><Plus className="size-4" /></Button>
              </div>
            </div>
          </div>
        )}
      </Card>
      {!isToday && (
        <div className="mt-3 text-center">
          <Button size="sm" variant="ghost" onClick={() => setSel(todayIdx)}>Voltar para hoje ({WEEKDAYS[todayIdx]})</Button>
        </div>
      )}
    </>
  );
}
