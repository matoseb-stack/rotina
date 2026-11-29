import { useState } from "react";
import { BedDouble, BookHeart, Lightbulb, Moon, Save, Star, Sunrise, Trash2 } from "lucide-react";
import { MOOD_TAGS, MOODS, sleepHours, useWellbeing, type MoodEntry } from "@/store/wellbeing";
import { useProfile } from "@/store/profile";
import { Badge, Button, Card, CardTitle, EmptyState, Field, Input, NumberStepper, PageHeader, Segmented, Stat } from "@/components/ui";
import { BarChart } from "@/components/charts";
import { cn, dayKey, lastDays, WEEKDAYS_SHORT } from "@/lib/utils";

const fmtH = (h: number) => `${Math.floor(h)}h${String(Math.round((h % 1) * 60)).padStart(2, "0")}`;
const toMin = (t: string) => { const [h, m] = t.split(":").map(Number); return h * 60 + m; };

function SleepView() {
  const { sleep, sleepGoal, logSleep, removeSleep, setSleepGoal } = useWellbeing();
  const n = useProfile((s) => s.profile.nutrition);
  const today = dayKey();
  const existing = sleep[today];
  const [bed, setBed] = useState(existing?.bed ?? `${String(n.sleepHour).padStart(2, "0")}:00`);
  const [wake, setWake] = useState(existing?.wake ?? `${String(n.wakeHour).padStart(2, "0")}:00`);
  const [quality, setQuality] = useState(existing?.quality ?? 4);
  const days = lastDays(14);
  const last7 = lastDays(7).map((d) => sleep[d]).filter(Boolean);
  const avg = last7.length ? last7.reduce((a, s) => a + s.hours, 0) / last7.length : 0;
  const avgQ = last7.length ? last7.reduce((a, s) => a + s.quality, 0) / last7.length : 0;
  // Regularidade: variação média do horário de dormir (minutos), tratando a virada da meia-noite.
  const beds = last7.map((s) => { const m = toMin(s.bed); return m < 12 * 60 ? m + 1440 : m; });
  const mean = beds.length ? beds.reduce((a, b) => a + b, 0) / beds.length : 0;
  const spread = beds.length > 1 ? Math.round(beds.reduce((a, b) => a + Math.abs(b - mean), 0) / beds.length) : 0;
  const debt = last7.reduce((a, s) => a + Math.max(0, sleepGoal - s.hours), 0);

  return (
    <div className="grid gap-5 lg:grid-cols-5">
      <Card className="lg:col-span-2">
        <CardTitle icon={<BedDouble className="size-4" />} title="Como foi a última noite?" subtitle={existing ? "Registrado — você pode corrigir" : "Leva 10 segundos"} />
        <div className="grid grid-cols-2 gap-3">
          <Field label={<span className="flex items-center gap-1"><Moon className="size-3.5" /> Dormiu</span>}><Input type="time" value={bed} onChange={(e) => setBed(e.target.value || bed)} /></Field>
          <Field label={<span className="flex items-center gap-1"><Sunrise className="size-3.5" /> Acordou</span>}><Input type="time" value={wake} onChange={(e) => setWake(e.target.value || wake)} /></Field>
        </div>
        <div className="mt-3 text-center text-3xl font-bold text-sleep">{fmtH(sleepHours(bed, wake))}</div>
        <div className="mt-3">
          <div className="mb-1.5 text-xs font-semibold text-muted">Qualidade</div>
          <div className="flex justify-center gap-1.5">
            {[1, 2, 3, 4, 5].map((q) => (
              <button key={q} onClick={() => setQuality(q)} className="cursor-pointer p-1" aria-label={`${q} estrelas`}>
                <Star className={cn("size-7 transition", q <= quality ? "fill-warning text-warning" : "text-line")} />
              </button>
            ))}
          </div>
        </div>
        <Button className="mt-4 w-full" onClick={() => logSleep({ bed, wake, quality })}><Save className="size-4" /> {existing ? "Atualizar" : "Registrar sono"}</Button>
        <Field className="mt-4" label="Meta de sono por noite"><NumberStepper value={sleepGoal} step={0.5} min={5} max={11} onChange={setSleepGoal} suffix="h" /></Field>
      </Card>

      <div className="space-y-5 lg:col-span-3">
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Stat label="Média 7 dias" value={avg ? fmtH(avg) : "—"} color="var(--c-sleep)" />
          <Stat label="Qualidade" value={avgQ ? `${avgQ.toFixed(1).replace(".", ",")} ★` : "—"} />
          <Stat label="Regularidade" value={beds.length > 1 ? `±${spread} min` : "—"} sub="horário de dormir" />
          <Stat label="Débito na semana" value={last7.length ? fmtH(debt) : "—"} color={debt > 3 ? "var(--c-danger)" : undefined} />
        </div>
        <Card>
          <CardTitle title="Últimas 2 semanas" subtitle="Horas dormidas por noite" />
          <BarChart color="var(--c-sleep)" goal={sleepGoal} format={(v) => v.toFixed(1).replace(".0", "").replace(".", ",")} data={days.map((d) => ({ label: WEEKDAYS_SHORT[new Date(d + "T12:00").getDay()].slice(0, 1), value: sleep[d]?.hours ?? 0, highlight: d === today, muted: (sleep[d]?.hours ?? 99) < sleepGoal - 1 }))} />
        </Card>
        <Card>
          <div className="mb-2 flex items-center gap-2 text-sm font-semibold"><Lightbulb className="size-4 text-warning" /> Para dormir melhor</div>
          <ul className="grid gap-1.5 text-sm text-muted sm:grid-cols-2">
            <li>⏰ Mesmo horário para dormir e acordar, inclusive no fim de semana.</li>
            <li>☕ Cafeína só até umas 8 horas antes de deitar.</li>
            <li>📵 Telas desligadas 30–60 min antes de dormir.</li>
            <li>🌞 Luz do sol pela manhã ajusta o relógio biológico.</li>
            <li>🌡️ Quarto escuro, silencioso e fresco.</li>
            <li>🏋️ Treinos intensos de preferência até 2–3 h antes de deitar.</li>
          </ul>
        </Card>
        {Object.keys(sleep).length > 0 && (
          <Card>
            <CardTitle title="Histórico" />
            <ul className="divide-y divide-line">
              {Object.entries(sleep).sort(([a], [b]) => b.localeCompare(a)).slice(0, 10).map(([d, s]) => (
                <li key={d} className="group flex items-center gap-3 py-2 text-sm">
                  <span className="w-24 text-muted">{new Date(d + "T12:00").toLocaleDateString("pt-BR", { weekday: "short", day: "2-digit", month: "2-digit" })}</span>
                  <span className="font-mono text-xs text-faint">{s.bed} → {s.wake}</span>
                  <span className="ml-auto font-semibold">{fmtH(s.hours)}</span>
                  <span className="text-warning">{"★".repeat(s.quality)}</span>
                  <button onClick={() => removeSleep(d)} className="cursor-pointer text-faint opacity-0 group-hover:opacity-100 hover:text-danger" aria-label="Remover"><Trash2 className="size-4" /></button>
                </li>
              ))}
            </ul>
          </Card>
        )}
      </div>
    </div>
  );
}

function MoodView() {
  const { mood, logMood } = useWellbeing();
  const today = dayKey();
  const [entry, setEntry] = useState<MoodEntry>(mood[today] ?? { mood: 0, energy: 3, tags: [], gratitude: "", note: "" });
  const [saved, setSaved] = useState(false);
  const days = lastDays(30);
  const set = (p: Partial<MoodEntry>) => { setSaved(false); setEntry({ ...entry, ...p }); };
  const history = Object.entries(mood).sort(([a], [b]) => b.localeCompare(a)).filter(([, m]) => m.note || m.gratitude).slice(0, 12);

  return (
    <div className="grid gap-5 lg:grid-cols-5">
      <Card className="lg:col-span-3">
        <CardTitle icon={<BookHeart className="size-4" />} title="Check-in de hoje" subtitle="Como você está se sentindo?" />
        <div className="grid grid-cols-5 gap-2">
          {MOODS.map((m) => (
            <button key={m.v} onClick={() => set({ mood: m.v })} className={cn("flex cursor-pointer flex-col items-center gap-1 rounded-2xl border py-3 transition", entry.mood === m.v ? "border-primary bg-primary-soft ring-4 ring-primary/10" : "border-line hover:border-primary/40")}>
              <span className="text-3xl">{m.emoji}</span>
              <span className="text-[11px] font-semibold text-muted">{m.label}</span>
            </button>
          ))}
        </div>
        <div className="mt-4">
          <div className="mb-1.5 text-xs font-semibold text-muted">Energia</div>
          <div className="grid grid-cols-5 gap-1.5">
            {[1, 2, 3, 4, 5].map((e) => <button key={e} onClick={() => set({ energy: e })} className={cn("h-9 cursor-pointer rounded-[9px] text-sm font-semibold", e <= entry.energy ? "bg-warning/80 text-on-primary" : "bg-surface-2 text-faint")}>{"⚡".repeat(1)}{e}</button>)}
          </div>
        </div>
        <div className="mt-4 flex flex-wrap gap-1.5">
          {MOOD_TAGS.map((t) => (
            <button key={t} onClick={() => set({ tags: entry.tags.includes(t) ? entry.tags.filter((x) => x !== t) : [...entry.tags, t] })} className={cn("cursor-pointer rounded-full border px-3 py-1 text-xs font-medium transition", entry.tags.includes(t) ? "border-primary bg-primary text-on-primary" : "border-line text-muted")}>{t}</button>
          ))}
        </div>
        <Field className="mt-4" label="Sou grato(a) por…"><Input value={entry.gratitude} onChange={(e) => set({ gratitude: e.target.value })} placeholder="Uma coisa boa de hoje" /></Field>
        <Field className="mt-3" label="Diário">
          <textarea value={entry.note} onChange={(e) => set({ note: e.target.value })} rows={4} placeholder="Como foi o dia? O que aprendeu? O que fazer diferente amanhã?" className="w-full rounded-xl border border-line bg-surface p-3 text-sm outline-none transition focus:border-primary focus:ring-4 focus:ring-primary/15" />
        </Field>
        <Button className="mt-3 w-full" disabled={!entry.mood} onClick={() => { logMood(entry); setSaved(true); }}><Save className="size-4" /> {saved ? "Salvo ✓" : "Salvar check-in"}</Button>
      </Card>

      <div className="space-y-5 lg:col-span-2">
        <Card>
          <CardTitle title="Últimos 30 dias" />
          <div className="grid grid-cols-10 gap-1.5">
            {days.map((d) => {
              const m = mood[d];
              return <div key={d} title={d} className={cn("grid aspect-square place-items-center rounded-[7px] text-base", !m && "bg-surface-2", d === today && "ring-1 ring-primary")}>{m ? MOODS[m.mood - 1]?.emoji : ""}</div>;
            })}
          </div>
        </Card>
        <Card>
          <CardTitle title="Diário" subtitle="Entradas recentes" />
          {history.length === 0 ? (
            <EmptyState icon={<BookHeart className="size-5" />} title="Nada escrito ainda" desc="Escrever 3 linhas por dia ajuda a perceber padrões e reduzir a ansiedade." />
          ) : (
            <ul className="space-y-3">
              {history.map(([d, m]) => (
                <li key={d} className="rounded-xl bg-surface-2 p-3">
                  <div className="mb-1 flex items-center gap-2 text-xs text-muted">
                    <span className="text-base">{MOODS[m.mood - 1]?.emoji}</span>
                    {new Date(d + "T12:00").toLocaleDateString("pt-BR", { weekday: "long", day: "2-digit", month: "short" })}
                  </div>
                  {m.gratitude && <p className="text-sm">🙏 {m.gratitude}</p>}
                  {m.note && <p className="mt-1 whitespace-pre-wrap text-sm text-muted">{m.note}</p>}
                  {m.tags.length > 0 && <div className="mt-2 flex flex-wrap gap-1">{m.tags.map((t) => <Badge key={t} tone="neutral">{t}</Badge>)}</div>}
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </div>
  );
}

export function WellbeingPage() {
  const [tab, setTab] = useState<"sleep" | "mood">("sleep");
  return (
    <>
      <PageHeader title="Sono e humor" subtitle="Recuperação e cabeça boa sustentam estudo e treino." />
      <Segmented className="mb-5" value={tab} onChange={setTab} options={[{ value: "sleep", label: <><Moon className="size-4" /> Sono</> }, { value: "mood", label: <><BookHeart className="size-4" /> Humor e diário</> }]} />
      <div key={tab} className="page-in">{tab === "sleep" ? <SleepView /> : <MoodView />}</div>
    </>
  );
}
