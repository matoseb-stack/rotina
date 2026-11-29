import { useEffect, useMemo, useState } from "react";
import { Bell, BellOff, Check, ChevronLeft, ChevronRight, Clock, Pencil, Plus, Sparkles, Trash2, Wand2 } from "lucide-react";
import { ALL_DAYS, CATEGORY_INFO, EMPTY_IDS, starterRoutine, useRoutine, WEEKDAYS_ONLY, type RoutineTask, type TaskCategory } from "@/store/routine";
import { useProfile } from "@/store/profile";
import { Badge, Button, Card, EmptyState, Field, Input, Modal, NumberStepper, PageHeader, ProgressRing, Select } from "@/components/ui";
import { cn, dayKey, uid, WEEKDAYS, WEEKDAYS_SHORT } from "@/lib/utils";

const PERIODS = [
  { id: "manha", label: "Manhã", emoji: "🌅", from: 0, to: 12 },
  { id: "tarde", label: "Tarde", emoji: "☀️", from: 12, to: 18 },
  { id: "noite", label: "Noite", emoji: "🌙", from: 18, to: 24 },
];

const EMOJIS = ["✅", "💧", "🛏️", "🍳", "📚", "🏋️", "🧘", "🚿", "💊", "🧹", "💼", "📝", "📖", "🚶", "🎧", "🍽️", "📵", "🙏", "🛒", "💻"];

const SUGGESTIONS: Array<Pick<RoutineTask, "title" | "emoji" | "time" | "durationMin" | "category">> = [
  { title: "Tomar sol por 10 minutos", emoji: "🌞", time: "08:00", durationMin: 10, category: "saude" },
  { title: "Alongamento matinal", emoji: "🧘", time: "07:15", durationMin: 10, category: "saude" },
  { title: "Revisar flashcards", emoji: "🗂️", time: "12:30", durationMin: 15, category: "estudo" },
  { title: "Resolver 10 questões no Logic", emoji: "🎯", time: "20:00", durationMin: 30, category: "estudo" },
  { title: "Preparar marmitas", emoji: "🍱", time: "19:00", durationMin: 40, category: "casa" },
  { title: "Tomar suplemento / remédio", emoji: "💊", time: "08:00", durationMin: 1, category: "saude" },
  { title: "Caminhada após o almoço", emoji: "🚶", time: "13:00", durationMin: 15, category: "saude" },
  { title: "Organizar a mesa de estudo", emoji: "🧹", time: "21:00", durationMin: 10, category: "casa" },
];

const minutesOf = (t: string) => { const [h, m] = t.split(":").map(Number); return h * 60 + m; };
const addMin = (t: string, d: number) => { const x = (minutesOf(t) + d + 1440) % 1440; return `${String(Math.floor(x / 60)).padStart(2, "0")}:${String(x % 60).padStart(2, "0")}`; };

function TaskEditor({ initial, onClose }: { initial: RoutineTask; onClose: () => void }) {
  const [t, setT] = useState(initial);
  const { upsertTask, removeTask, tasks } = useRoutine();
  const exists = tasks.some((x) => x.id === t.id);
  const toggleDay = (d: number) => setT({ ...t, days: t.days.includes(d) ? t.days.filter((x) => x !== d) : [...t.days, d].sort() });
  return (
    <Modal
      open
      onClose={onClose}
      title={exists ? "Editar tarefa" : "Nova tarefa da rotina"}
      footer={
        <div className="flex gap-2">
          {exists && <Button variant="danger" onClick={() => { removeTask(t.id); onClose(); }} aria-label="Excluir"><Trash2 className="size-4" /></Button>}
          <Button className="flex-1" disabled={!t.title.trim() || t.days.length === 0} onClick={() => { upsertTask(t); onClose(); }}>Salvar</Button>
        </div>
      }
    >
      <div className="space-y-4">
        <Field label="O que fazer">
          <Input autoFocus value={t.title} onChange={(e) => setT({ ...t, title: e.target.value })} placeholder="Ex.: Ler 10 páginas" />
        </Field>
        <div>
          <div className="mb-1.5 text-xs font-semibold text-muted">Ícone</div>
          <div className="flex flex-wrap gap-1.5">
            {EMOJIS.map((e) => (
              <button key={e} onClick={() => setT({ ...t, emoji: e })} className={cn("grid size-9 cursor-pointer place-items-center rounded-[9px] text-lg transition", t.emoji === e ? "bg-primary-soft ring-2 ring-primary" : "bg-surface-2 hover:bg-line")}>{e}</button>
            ))}
          </div>
        </div>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Horário"><Input type="time" value={t.time} onChange={(e) => setT({ ...t, time: e.target.value || t.time })} /></Field>
          <Field label="Duração"><NumberStepper value={t.durationMin} step={5} min={0} max={480} onChange={(durationMin) => setT({ ...t, durationMin })} suffix="min" /></Field>
          <Field label="Categoria">
            <Select value={t.category} onChange={(e) => setT({ ...t, category: e.target.value as TaskCategory })}>
              {(Object.keys(CATEGORY_INFO) as TaskCategory[]).map((c) => <option key={c} value={c}>{CATEGORY_INFO[c].label}</option>)}
            </Select>
          </Field>
          <Field label="Lembrete">
            <button onClick={() => setT({ ...t, remind: !t.remind })} className={cn("flex h-10 w-full cursor-pointer items-center justify-center gap-2 rounded-xl border text-sm font-medium transition", t.remind ? "border-primary bg-primary-soft text-ink" : "border-line text-muted")}>
              {t.remind ? <Bell className="size-4 text-primary" /> : <BellOff className="size-4" />} {t.remind ? "Avisar no horário" : "Sem aviso"}
            </button>
          </Field>
        </div>
        <div>
          <div className="mb-1.5 flex items-center justify-between text-xs font-semibold text-muted">
            Repetir em
            <span className="flex gap-2">
              <button className="cursor-pointer text-primary" onClick={() => setT({ ...t, days: ALL_DAYS })}>Todo dia</button>
              <button className="cursor-pointer text-primary" onClick={() => setT({ ...t, days: WEEKDAYS_ONLY })}>Dias úteis</button>
            </span>
          </div>
          <div className="grid grid-cols-7 gap-1.5">
            {WEEKDAYS_SHORT.map((d, i) => (
              <button key={d} onClick={() => toggleDay(i)} className={cn("h-10 cursor-pointer rounded-[9px] text-xs font-semibold transition", t.days.includes(i) ? "bg-primary text-on-primary" : "bg-surface-2 text-muted")}>{d}</button>
            ))}
          </div>
        </div>
      </div>
    </Modal>
  );
}

export function RoutinePage() {
  const { tasks, taskDone, toggleTask, seed, upsertTask } = useRoutine();
  const profile = useProfile((s) => s.profile);
  const [offset, setOffset] = useState(0);
  const [editing, setEditing] = useState<RoutineTask | null>(null);
  const [now, setNow] = useState(new Date());
  useEffect(() => { const id = window.setInterval(() => setNow(new Date()), 30_000); return () => window.clearInterval(id); }, []);

  const date = useMemo(() => { const d = new Date(); d.setDate(d.getDate() + offset); return d; }, [offset]);
  const key = dayKey(date);
  const isToday = offset === 0;
  const done = taskDone[key] ?? EMPTY_IDS;
  const list = tasks.filter((t) => t.days.includes(date.getDay())).sort((a, b) => a.time.localeCompare(b.time));
  const completed = list.filter((t) => done.includes(t.id)).length;
  const nowMin = now.getHours() * 60 + now.getMinutes();
  const nextTask = isToday ? list.find((t) => !done.includes(t.id) && minutesOf(t.time) + t.durationMin >= nowMin) : undefined;
  const busyMin = list.reduce((a, t) => a + t.durationMin, 0);

  const newTask = (): RoutineTask => ({ id: uid(), title: "", emoji: "✅", time: addMin(`${String(now.getHours()).padStart(2, "0")}:00`, 60), durationMin: 30, days: [date.getDay()], category: "outro", remind: true });

  return (
    <>
      <PageHeader title="Rotina do dia" subtitle="Blocos de horário que se repetem nos dias que você escolher, com lembrete na hora." action={<Button onClick={() => setEditing(newTask())}><Plus className="size-4" /> Nova tarefa</Button>} />

      <div className="mb-5 grid gap-4 md:grid-cols-3">
        <Card className="flex items-center gap-4 md:col-span-1">
          <ProgressRing value={completed} max={Math.max(1, list.length)} size={84} stroke={8}>
            <span className="text-sm font-bold">{list.length ? Math.round((completed / list.length) * 100) : 0}%</span>
          </ProgressRing>
          <div>
            <div className="text-xs font-semibold text-muted">{isToday ? "Hoje" : WEEKDAYS[date.getDay()]}</div>
            <div className="text-lg font-bold">{completed} de {list.length} feitas</div>
            <div className="text-xs text-faint">{Math.floor(busyMin / 60)}h{String(busyMin % 60).padStart(2, "0")} planejadas</div>
          </div>
        </Card>
        <Card className="md:col-span-2">
          {nextTask ? (
            <div className="flex items-center gap-4">
              <div className="grid size-12 place-items-center rounded-[12px] bg-primary-soft text-2xl">{nextTask.emoji}</div>
              <div className="min-w-0 flex-1">
                <div className="text-xs font-semibold uppercase tracking-wider text-faint">{minutesOf(nextTask.time) <= nowMin ? "Agora" : "A seguir"}</div>
                <div className="truncate text-lg font-bold">{nextTask.title}</div>
                <div className="text-xs text-muted">{nextTask.time} – {addMin(nextTask.time, nextTask.durationMin)}</div>
              </div>
              <Button onClick={() => toggleTask(nextTask.id, key)}><Check className="size-4" /> Feito</Button>
            </div>
          ) : (
            <div className="flex h-full items-center gap-3 text-sm text-muted"><Sparkles className="size-5 text-primary" /> {list.length && completed === list.length ? "Tudo feito por hoje. Mandou bem!" : isToday ? "Nada pendente agora." : "Planeje este dia com antecedência."}</div>
          )}
        </Card>
      </div>

      <div className="mb-4 flex items-center justify-between">
        <Button variant="outline" size="icon" onClick={() => setOffset(offset - 1)} aria-label="Dia anterior"><ChevronLeft className="size-4" /></Button>
        <button onClick={() => setOffset(0)} className="cursor-pointer text-center">
          <div className="text-sm font-bold">{isToday ? "Hoje" : WEEKDAYS[date.getDay()]}</div>
          <div className="text-xs text-muted">{date.toLocaleDateString("pt-BR", { day: "2-digit", month: "long" })}</div>
        </button>
        <Button variant="outline" size="icon" onClick={() => setOffset(offset + 1)} aria-label="Próximo dia"><ChevronRight className="size-4" /></Button>
      </div>

      {tasks.length === 0 ? (
        <EmptyState
          icon={<Wand2 className="size-5" />}
          title="Sua rotina está vazia"
          desc="Comece com uma rotina sugerida, montada com seus horários de acordar, dormir e estudar — depois ajuste do seu jeito."
          action={
            <div className="flex flex-wrap justify-center gap-2">
              <Button onClick={() => { const r = starterRoutine({ wakeHour: profile.nutrition.wakeHour, sleepHour: profile.nutrition.sleepHour, studyDays: profile.study.studyDays, studyMinutes: profile.study.dailyMinutes }); seed(r.tasks, useRoutine.getState().habits.length ? useRoutine.getState().habits : r.habits); }}><Wand2 className="size-4" /> Usar rotina sugerida</Button>
              <Button variant="outline" onClick={() => setEditing(newTask())}>Criar do zero</Button>
            </div>
          }
        />
      ) : (
        <div className="space-y-5">
          {PERIODS.map((p) => {
            const items = list.filter((t) => { const h = Math.floor(minutesOf(t.time) / 60); return h >= p.from && h < p.to; });
            if (!items.length) return null;
            return (
              <section key={p.id}>
                <h3 className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-faint">{p.emoji} {p.label}</h3>
                <div className="relative space-y-2 pl-5 before:absolute before:bottom-2 before:left-[7px] before:top-2 before:w-px before:bg-line">
                  {items.map((t) => {
                    const ok = done.includes(t.id);
                    const current = isToday && !ok && minutesOf(t.time) <= nowMin && nowMin < minutesOf(t.time) + Math.max(t.durationMin, 15);
                    const late = isToday && !ok && !current && minutesOf(t.time) + Math.max(t.durationMin, 15) < nowMin;
                    return (
                      <div key={t.id} className="relative">
                        <span className={cn("absolute -left-5 top-1/2 size-[15px] -translate-y-1/2 rounded-full border-2 bg-surface", ok ? "border-success bg-success" : current ? "border-primary" : "border-line")} />
                        <div className={cn("flex items-center gap-3 rounded-2xl border bg-surface p-3 shadow-card transition", current ? "border-primary ring-4 ring-primary/10" : "border-line", ok && "opacity-60")}>
                          <button onClick={() => toggleTask(t.id, key)} className={cn("grid size-6 shrink-0 cursor-pointer place-items-center rounded-[7px] border-2 transition", ok ? "border-success bg-success text-white" : "border-line hover:border-primary")} aria-label={ok ? "Desmarcar" : "Marcar como feita"}>
                            {ok && <Check className="size-3.5" strokeWidth={3} />}
                          </button>
                          <span className="text-xl">{t.emoji}</span>
                          <button onClick={() => setEditing(t)} className="min-w-0 flex-1 cursor-pointer text-left">
                            <div className={cn("truncate text-sm font-semibold", ok && "line-through")}>{t.title}</div>
                            <div className="flex flex-wrap items-center gap-x-2 text-[11px] text-muted">
                              <span className="flex items-center gap-1 font-mono"><Clock className="size-3" />{t.time}{t.durationMin ? `–${addMin(t.time, t.durationMin)}` : ""}</span>
                              {t.remind && <Bell className="size-3" />}
                              {current && <span className="font-semibold text-primary">agora</span>}
                              {late && <span className="font-semibold text-warning">atrasada</span>}
                            </div>
                          </button>
                          <Badge tone={CATEGORY_INFO[t.category].color === "rest" || CATEGORY_INFO[t.category].color === "fat" ? "neutral" : CATEGORY_INFO[t.category].color}>{CATEGORY_INFO[t.category].label}</Badge>
                          <button onClick={() => setEditing(t)} className="hidden cursor-pointer text-faint hover:text-ink sm:block" aria-label="Editar"><Pencil className="size-4" /></button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </section>
            );
          })}
          {list.length === 0 && <p className="py-6 text-center text-sm text-faint">Nenhuma tarefa programada para este dia.</p>}
        </div>
      )}

      {tasks.length > 0 && (
        <Card className="mt-6">
          <div className="mb-3 text-sm font-semibold">Ideias para incluir</div>
          <div className="flex flex-wrap gap-2">
            {SUGGESTIONS.filter((s) => !tasks.some((t) => t.title === s.title)).map((s) => (
              <button key={s.title} onClick={() => upsertTask({ ...s, id: uid(), days: ALL_DAYS, remind: true })} className="flex cursor-pointer items-center gap-1.5 rounded-full border border-line px-3 py-1.5 text-xs font-medium text-muted transition hover:border-primary hover:text-ink">
                <Plus className="size-3" /> {s.emoji} {s.title}
              </button>
            ))}
          </div>
        </Card>
      )}

      {editing && <TaskEditor key={editing.id} initial={editing} onClose={() => setEditing(null)} />}
    </>
  );
}
