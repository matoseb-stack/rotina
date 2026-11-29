import { useState } from "react";
import { Check, Flame, Minus, Pencil, Plus, Trash2 } from "lucide-react";
import { ALL_DAYS, EMPTY_LOG, habitStreak, isHabitDone, useRoutine, WEEKDAYS_ONLY, type Habit } from "@/store/routine";
import { Button, Card, EmptyState, Field, Input, Modal, NumberStepper, PageHeader, ProgressRing } from "@/components/ui";
import { cn, dayKey, lastDays, uid, WEEKDAYS_SHORT } from "@/lib/utils";

const COLORS = ["primary", "secondary", "success", "warning", "danger", "fat", "water"];
const cvar = (c: string) => `var(--c-${c})`;
const EMOJIS = ["📖", "🧘", "🚶", "💧", "🏃", "🥗", "😴", "📵", "✍️", "🎸", "🗣️", "🙏", "💪", "🧠", "🦷", "☀️", "🚭", "💰"];
const PRESETS: Array<Omit<Habit, "id" | "createdAt">> = [
  { name: "Ler", emoji: "📖", color: "primary", target: 10, unit: "páginas", days: ALL_DAYS },
  { name: "Meditar", emoji: "🧘", color: "fat", target: 1, unit: "vez", days: ALL_DAYS },
  { name: "Escrever no diário", emoji: "✍️", color: "secondary", target: 1, unit: "vez", days: ALL_DAYS },
  { name: "Praticar inglês", emoji: "🗣️", color: "success", target: 15, unit: "min", days: WEEKDAYS_ONLY },
  { name: "Comer verduras", emoji: "🥗", color: "success", target: 2, unit: "porções", days: ALL_DAYS },
  { name: "Dormir antes das 23h", emoji: "😴", color: "secondary", target: 1, unit: "vez", days: ALL_DAYS },
  { name: "Não fumar / vapear", emoji: "🚭", color: "danger", target: 1, unit: "vez", days: ALL_DAYS },
  { name: "Guardar dinheiro", emoji: "💰", color: "warning", target: 1, unit: "vez", days: ALL_DAYS },
];

function HabitEditor({ initial, onClose }: { initial: Habit; onClose: () => void }) {
  const [h, setH] = useState(initial);
  const { upsertHabit, removeHabit, habits } = useRoutine();
  const exists = habits.some((x) => x.id === h.id);
  return (
    <Modal open onClose={onClose} title={exists ? "Editar hábito" : "Novo hábito"} footer={
      <div className="flex gap-2">
        {exists && <Button variant="danger" onClick={() => { if (confirm(`Excluir "${h.name}" e o histórico?`)) { removeHabit(h.id); onClose(); } }} aria-label="Excluir"><Trash2 className="size-4" /></Button>}
        <Button className="flex-1" disabled={!h.name.trim() || !h.days.length} onClick={() => { upsertHabit(h); onClose(); }}>Salvar</Button>
      </div>
    }>
      <div className="space-y-4">
        {!exists && (
          <div>
            <div className="mb-1.5 text-xs font-semibold text-muted">Sugestões</div>
            <div className="flex flex-wrap gap-1.5">
              {PRESETS.map((p) => <button key={p.name} onClick={() => setH({ ...h, ...p })} className="cursor-pointer rounded-full border border-line px-2.5 py-1 text-xs hover:border-primary">{p.emoji} {p.name}</button>)}
            </div>
          </div>
        )}
        <Field label="Hábito"><Input value={h.name} onChange={(e) => setH({ ...h, name: e.target.value })} placeholder="Ex.: Beber chá em vez de refrigerante" /></Field>
        <div className="flex flex-wrap gap-1.5">
          {EMOJIS.map((e) => <button key={e} onClick={() => setH({ ...h, emoji: e })} className={cn("grid size-9 cursor-pointer place-items-center rounded-[9px] text-lg", h.emoji === e ? "bg-primary-soft ring-2 ring-primary" : "bg-surface-2")}>{e}</button>)}
        </div>
        <div className="flex gap-2">
          {COLORS.map((c) => <button key={c} onClick={() => setH({ ...h, color: c })} className={cn("size-8 cursor-pointer rounded-full ring-offset-2 ring-offset-surface", h.color === c && "ring-2 ring-ink")} style={{ background: cvar(c) }} aria-label={c} />)}
        </div>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Meta por dia"><NumberStepper value={h.target} min={1} max={500} onChange={(target) => setH({ ...h, target })} /></Field>
          <Field label="Unidade"><Input value={h.unit} onChange={(e) => setH({ ...h, unit: e.target.value })} placeholder="vez, páginas, min…" /></Field>
        </div>
        <div>
          <div className="mb-1.5 text-xs font-semibold text-muted">Dias</div>
          <div className="grid grid-cols-7 gap-1.5">
            {WEEKDAYS_SHORT.map((d, i) => (
              <button key={d} onClick={() => setH({ ...h, days: h.days.includes(i) ? h.days.filter((x) => x !== i) : [...h.days, i].sort() })} className={cn("h-10 cursor-pointer rounded-[9px] text-xs font-semibold", h.days.includes(i) ? "bg-primary text-on-primary" : "bg-surface-2 text-muted")}>{d}</button>
            ))}
          </div>
        </div>
      </div>
    </Modal>
  );
}

export function HabitsPage() {
  const { habits, habitLog, bumpHabit } = useRoutine();
  const [editing, setEditing] = useState<Habit | null>(null);
  const today = dayKey();
  const log = habitLog[today] ?? EMPTY_LOG;
  const todays = habits.filter((h) => !h.archived && h.days.includes(new Date().getDay()));
  const doneCount = todays.filter((h) => isHabitDone(h, log)).length;
  const days7 = lastDays(7);
  const days84 = lastDays(84);
  const newHabit = (): Habit => ({ id: uid(), name: "", emoji: "✅", color: "primary", target: 1, unit: "vez", days: ALL_DAYS, createdAt: new Date().toISOString() });

  // Mapa de calor: % de hábitos cumpridos em cada dia.
  const heat = days84.map((d) => {
    const wd = new Date(d + "T12:00").getDay();
    const scheduled = habits.filter((h) => h.days.includes(wd) && h.createdAt.slice(0, 10) <= d);
    const ok = scheduled.filter((h) => isHabitDone(h, habitLog[d])).length;
    return { d, pct: scheduled.length ? ok / scheduled.length : -1 };
  });

  return (
    <>
      <PageHeader title="Hábitos" subtitle="Pequenas vitórias diárias. Marque, acompanhe a sequência e veja sua constância." action={<Button onClick={() => setEditing(newHabit())}><Plus className="size-4" /> Novo hábito</Button>} />

      {habits.length === 0 ? (
        <EmptyState icon={<Flame className="size-5" />} title="Nenhum hábito ainda" desc="Comece com 2 ou 3 hábitos simples. Constância vale mais que intensidade." action={<Button onClick={() => setEditing(newHabit())}><Plus className="size-4" /> Criar primeiro hábito</Button>} />
      ) : (
        <>
          <div className="mb-5 grid gap-4 md:grid-cols-3">
            <Card className="flex items-center gap-4">
              <ProgressRing value={doneCount} max={Math.max(1, todays.length)} size={84} stroke={8} color="var(--c-success)">
                <span className="text-sm font-bold">{doneCount}/{todays.length}</span>
              </ProgressRing>
              <div>
                <div className="text-xs font-semibold text-muted">Hoje</div>
                <div className="text-lg font-bold">{todays.length && doneCount === todays.length ? "Dia perfeito! 🔥" : `${todays.length - doneCount} pendente(s)`}</div>
              </div>
            </Card>
            <Card className="md:col-span-2">
              <div className="mb-2 text-xs font-semibold text-muted">Últimas 12 semanas</div>
              <div className="grid grid-flow-col grid-rows-7 gap-[3px] overflow-x-auto">
                {heat.map(({ d, pct }) => (
                  <div key={d} title={`${d}: ${pct < 0 ? "sem hábitos" : Math.round(pct * 100) + "%"}`} className="size-3.5 rounded-[3px]" style={{ background: pct < 0 ? "var(--c-surface-2)" : pct === 0 ? "var(--c-border)" : `color-mix(in srgb, var(--c-success) ${Math.round(25 + pct * 75)}%, transparent)` }} />
                ))}
              </div>
            </Card>
          </div>

          <div className="grid gap-3 lg:grid-cols-2">
            {habits.filter((h) => !h.archived).map((h) => {
              const count = log[h.id] ?? 0;
              const ok = count >= h.target;
              const scheduledToday = h.days.includes(new Date().getDay());
              const streak = habitStreak(h, habitLog);
              return (
                <Card key={h.id} className={cn("p-4 sm:p-4", !scheduledToday && "opacity-70")}>
                  <div className="flex items-center gap-3">
                    <div className="grid size-11 shrink-0 place-items-center rounded-[12px] text-xl" style={{ background: `color-mix(in srgb, ${cvar(h.color)} 14%, transparent)` }}>{h.emoji}</div>
                    <button onClick={() => setEditing(h)} className="min-w-0 flex-1 cursor-pointer text-left">
                      <div className="truncate font-semibold">{h.name}</div>
                      <div className="flex items-center gap-2 text-[11px] text-muted">
                        <span>{count}/{h.target} {h.unit}</span>
                        <span className="flex items-center gap-0.5 font-semibold text-warning"><Flame className="size-3" /> {streak}</span>
                        {!scheduledToday && <span>· folga hoje</span>}
                      </div>
                    </button>
                    {h.target > 1 && <Button size="icon" variant="outline" onClick={() => bumpHabit(h.id, -1)} disabled={!count} aria-label="Diminuir"><Minus className="size-4" /></Button>}
                    <button
                      onClick={() => bumpHabit(h.id, ok && h.target === 1 ? -1 : 1)}
                      className={cn("grid size-11 shrink-0 cursor-pointer place-items-center rounded-[12px] border-2 transition active:scale-90", ok ? "border-transparent text-white" : "border-line text-muted hover:border-primary")}
                      style={ok ? { background: cvar(h.color) } : undefined}
                      aria-label={ok ? "Concluído" : "Marcar"}
                    >
                      {ok ? <Check className="size-5" strokeWidth={3} /> : h.target > 1 ? <Plus className="size-5" /> : <Check className="size-5" />}
                    </button>
                  </div>
                  <div className="mt-3 grid grid-cols-7 gap-1">
                    {days7.map((d) => {
                      const wd = new Date(d + "T12:00").getDay();
                      const sched = h.days.includes(wd);
                      const dn = isHabitDone(h, habitLog[d]);
                      return (
                        <div key={d} className="text-center">
                          <div className="text-[9px] font-semibold text-faint">{WEEKDAYS_SHORT[wd]}</div>
                          <div className={cn("mx-auto mt-0.5 h-1.5 rounded-full", d === today && "ring-1 ring-ink/30")} style={{ background: dn ? cvar(h.color) : sched ? "var(--c-border)" : "var(--c-surface-2)" }} />
                        </div>
                      );
                    })}
                  </div>
                  {h.target > 1 && <div className="mt-2 h-1 overflow-hidden rounded-full bg-surface-2"><div className="h-full transition-all" style={{ width: `${Math.min(100, (count / h.target) * 100)}%`, background: cvar(h.color) }} /></div>}
                  <button onClick={() => setEditing(h)} className="sr-only"><Pencil /> Editar</button>
                </Card>
              );
            })}
          </div>
        </>
      )}
      {editing && <HabitEditor key={editing.id} initial={editing} onClose={() => setEditing(null)} />}
    </>
  );
}
