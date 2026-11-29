import { useEffect, useMemo, useState } from "react";
import { BookOpen, CalendarDays, Check, ExternalLink, Flame, GraduationCap, Pause, Play, Plus, RotateCcw, SkipForward, Target, Timer, Trash2 } from "lucide-react";
import { useProfile } from "@/store/profile";
import { focusRemaining, useFocus } from "@/store/focus";
import { studyStreak, useStudy } from "@/store/study";
import { Badge, Button, Card, CardTitle, EmptyState, Input, NumberStepper, PageHeader, ProgressBar, ProgressRing, Segmented } from "@/components/ui";
import { normalizeUrl, useLogicAcademy } from "@/components/LogicAcademyButton";
import { cn, dayKey, weekKeys, WEEKDAYS_SHORT } from "@/lib/utils";

const PRESETS = [25, 50, 90] as const;

/** Adaptador do cronômetro global (store/focus) para esta tela. */
function useFocusTimer() {
  const f = useFocus();
  const [, force] = useState(0);
  useEffect(() => {
    if (!f.endAt) return;
    const id = window.setInterval(() => force((n) => n + 1), 250);
    return () => window.clearInterval(id);
  }, [f.endAt]);
  const left = focusRemaining(f);
  return {
    total: f.total, left, running: Boolean(f.endAt), phase: f.phase, cycles: f.cycles, focusMin: f.focusMin, breakMin: f.breakMin,
    setDuration: (min: number) => f.setDurations(min, min >= 50 ? 10 : 5),
    start: f.start, pause: f.pause, reset: f.reset, skip: f.skip,
    elapsedMin: f.phase === "focus" ? Math.round((f.total - left) / 60) : 0,
  };
}

export function StudyPage() {
  const study = useProfile((s) => s.profile.study);
  const { sessions, tasks, logSession, removeSession, addTask, toggleTask, removeTask } = useStudy();
  const la = useLogicAcademy();
  const topic = useFocus((s) => s.topic);
  const setTopic = useFocus((s) => s.setTopic);
  useEffect(() => { if (!useFocus.getState().topic && study.focus) setTopic(study.focus); }, [study.focus, setTopic]);
  const [manualMin, setManualMin] = useState(30);
  const [newTask, setNewTask] = useState("");
  const [mode, setMode] = useState<"timer" | "manual">("timer");

  const timer = useFocusTimer();

  const today = dayKey();
  const week = weekKeys();
  const minutesByDay = useMemo(() => {
    const m: Record<string, number> = {};
    for (const s of sessions) m[s.day] = (m[s.day] ?? 0) + s.minutes;
    return m;
  }, [sessions]);
  const weekMin = week.reduce((a, d) => a + (minutesByDay[d] ?? 0), 0);
  const todayMin = minutesByDay[today] ?? 0;
  const streak = studyStreak(sessions);
  const weekGoalMin = study.hoursPerWeek * 60;
  const maxDay = Math.max(study.dailyMinutes, ...week.map((d) => minutesByDay[d] ?? 0));
  const isStudyDay = study.studyDays.includes(new Date().getDay());

  const mm = String(Math.floor(timer.left / 60)).padStart(2, "0");
  const ss = String(timer.left % 60).padStart(2, "0");

  return (
    <>
      <PageHeader title="Estudos" subtitle={study.focus ? `Foco: ${study.focus}` : "Organize sua rotina de estudos e acesse o Logic Academy."} />

      {/* ---------- Conexão direta Logic Academy ---------- */}
      <div className="relative mb-5 overflow-hidden rounded-3xl bg-gradient-to-br from-primary via-primary-strong to-secondary p-5 text-on-primary shadow-lg shadow-primary/25 sm:p-7">
        <div className="pointer-events-none absolute -right-10 -top-16 size-56 rounded-full bg-white/10 blur-2xl" />
        <div className="pointer-events-none absolute -bottom-20 right-24 size-48 rounded-full bg-white/10 blur-2xl" />
        <div className="relative flex flex-col gap-5 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-4">
            <div className="grid size-14 shrink-0 place-items-center rounded-2xl bg-white/15 backdrop-blur"><GraduationCap className="size-7" /></div>
            <div>
              <div className="text-xs font-semibold uppercase tracking-widest text-on-primary/70">Plataforma de estudos</div>
              <h2 className="text-2xl font-bold">Logic Academy</h2>
              <p className="mt-1 max-w-md text-sm text-on-primary/80">
                {la.url ? "Continue suas aulas de onde parou. Abra a plataforma e inicie o cronômetro de foco para registrar o tempo." : "Configure o link da sua área de aluno para acessar com um toque."}
              </p>
              {la.url && <p className="mt-1 truncate text-xs text-on-primary/60">{normalizeUrl(la.url).replace(/^https?:\/\//, "")}</p>}
            </div>
          </div>
          <div className="flex flex-col gap-2 sm:items-end">
            <button onClick={la.open} className="inline-flex h-12 cursor-pointer items-center justify-center gap-2 rounded-xl bg-white px-6 text-sm font-bold text-primary-strong shadow-md transition hover:scale-[1.02] active:scale-95">
              <ExternalLink className="size-4" /> {la.url ? "Acessar Logic Academy" : "Conectar Logic Academy"}
            </button>
            {la.url && (
              <button
                onClick={() => { la.open(); setMode("timer"); if (!timer.running) timer.start(); }}
                className="inline-flex h-10 cursor-pointer items-center justify-center gap-2 rounded-xl bg-white/15 px-4 text-xs font-semibold backdrop-blur transition hover:bg-white/25"
              >
                <Timer className="size-4" /> Abrir e iniciar foco de {timer.focusMin} min
              </button>
            )}
          </div>
        </div>
      </div>

      {/* ---------- Metas ---------- */}
      <div className="mb-5 grid gap-4 sm:grid-cols-3">
        <Card>
          <div className="flex items-center gap-4">
            <ProgressRing value={todayMin} max={study.dailyMinutes} size={76} stroke={8}>
              <span className="text-sm font-bold">{todayMin}<span className="text-[10px] text-faint">m</span></span>
            </ProgressRing>
            <div>
              <div className="text-xs font-semibold text-muted">Hoje</div>
              <div className="text-lg font-bold">{todayMin} / {study.dailyMinutes} min</div>
              <Badge tone={isStudyDay ? "primary" : "neutral"}>{isStudyDay ? "Dia de estudo" : "Dia livre"}</Badge>
            </div>
          </div>
        </Card>
        <Card>
          <div className="flex items-center gap-2 text-xs font-semibold text-muted"><Target className="size-4 text-primary" /> Meta semanal</div>
          <div className="mt-2 text-lg font-bold">{(weekMin / 60).toFixed(1).replace(".", ",")} h <span className="text-sm font-medium text-faint">de {String(study.hoursPerWeek).replace(".", ",")} h</span></div>
          <ProgressBar className="mt-3" value={weekMin} max={weekGoalMin} />
        </Card>
        <Card>
          <div className="flex items-center gap-2 text-xs font-semibold text-muted"><Flame className="size-4 text-warning" /> Consistência</div>
          <div className="mt-2 text-lg font-bold">{streak} {streak === 1 ? "dia" : "dias"} seguidos</div>
          <ProgressBar className="mt-3" value={streak} max={study.streakGoal} color="var(--c-warning)" />
          <div className="mt-1 text-[11px] text-faint">Meta: {study.streakGoal} dias</div>
        </Card>
      </div>

      <div className="grid gap-5 lg:grid-cols-5">
        {/* ---------- Cronômetro / registro ---------- */}
        <Card className="lg:col-span-3">
          <CardTitle icon={<Timer className="size-4" />} title="Sessão de estudo" subtitle="Cronômetro de foco ou registro manual" action={
            <Segmented size="sm" value={mode} onChange={setMode} options={[{ value: "timer", label: "Foco" }, { value: "manual", label: "Manual" }]} />
          } />
          <Input className="mb-4" value={topic} onChange={(e) => setTopic(e.target.value)} placeholder="Tema da sessão (ex.: Módulo 3 — estruturas condicionais)" />
          {mode === "timer" ? (
            <div className="flex flex-col items-center">
              <ProgressRing value={timer.total - timer.left} max={timer.total} size={200} stroke={12} color={timer.phase === "focus" ? "var(--c-primary)" : "var(--c-success)"}>
                <div>
                  <div className="font-mono text-4xl font-bold tabular-nums">{mm}:{ss}</div>
                  <div className="text-xs text-muted">{timer.phase === "break" ? `Pausa de ${timer.breakMin} min ☕` : timer.running ? "Foco total" : "Pronto"} · {timer.cycles} ciclo(s)</div>
                </div>
              </ProgressRing>
              <div className="mt-4 flex gap-2">
                {PRESETS.map((p) => (
                  <Button key={p} size="sm" variant={timer.focusMin === p ? "soft" : "ghost"} onClick={() => timer.setDuration(p)}>{p} min</Button>
                ))}
              </div>
              <div className="mt-4 flex gap-2">
                {timer.running ? (
                  <Button size="lg" variant="outline" onClick={timer.pause}><Pause className="size-4" /> Pausar</Button>
                ) : (
                  <Button size="lg" onClick={timer.start}><Play className="size-4" /> {timer.left < timer.total ? "Continuar" : "Iniciar"}</Button>
                )}
                <Button size="lg" variant="ghost" onClick={timer.reset} aria-label="Reiniciar"><RotateCcw className="size-4" /></Button>
                <Button size="lg" variant="ghost" onClick={timer.skip} aria-label="Pular fase"><SkipForward className="size-4" /></Button>
                {!timer.running && timer.elapsedMin > 0 && timer.left > 0 && (
                  <Button size="lg" variant="soft" onClick={() => { logSession(timer.elapsedMin, topic || "Sessão de foco"); timer.reset(); }}>
                    <Check className="size-4" /> Registrar {timer.elapsedMin} min
                  </Button>
                )}
              </div>
              <p className="mt-3 text-center text-[11px] text-faint">Pomodoro: ao fim de cada foco a sessão é registrada e começa a pausa. O cronômetro continua rodando mesmo trocando de página.</p>
            </div>
          ) : (
            <div className="flex flex-wrap items-end gap-3">
              <div className="w-40"><NumberStepper value={manualMin} step={5} min={5} max={600} onChange={setManualMin} suffix="min" /></div>
              <Button onClick={() => logSession(manualMin, topic || "Estudo")}><Plus className="size-4" /> Registrar sessão</Button>
            </div>
          )}
        </Card>

        {/* ---------- Semana ---------- */}
        <Card className="lg:col-span-2">
          <CardTitle icon={<CalendarDays className="size-4" />} title="Sua semana" subtitle="Minutos estudados por dia" />
          <div className="flex h-44 items-end justify-between gap-2">
            {week.map((d, i) => {
              const v = minutesByDay[d] ?? 0;
              const planned = study.studyDays.includes(i);
              return (
                <div key={d} className="flex flex-1 flex-col items-center gap-1.5">
                  <span className="text-[10px] font-semibold text-faint">{v || ""}</span>
                  <div className="relative flex h-32 w-full items-end overflow-hidden rounded-lg bg-surface-2">
                    <div className={cn("w-full rounded-lg transition-all duration-500", v >= study.dailyMinutes ? "bg-success" : "bg-primary")} style={{ height: `${maxDay ? (v / maxDay) * 100 : 0}%` }} />
                  </div>
                  <span className={cn("text-[11px] font-semibold", d === today ? "text-primary" : planned ? "text-ink" : "text-faint")}>{WEEKDAYS_SHORT[i]}</span>
                </div>
              );
            })}
          </div>
        </Card>

        {/* ---------- Metas/tarefas ---------- */}
        <Card className="lg:col-span-2">
          <CardTitle icon={<Target className="size-4" />} title="Metas de estudo" subtitle="Módulos, aulas e tópicos a concluir" />
          <form className="mb-3 flex gap-2" onSubmit={(e) => { e.preventDefault(); if (newTask.trim()) { addTask(newTask.trim()); setNewTask(""); } }}>
            <Input value={newTask} onChange={(e) => setNewTask(e.target.value)} placeholder="Ex.: Concluir aula 5 do Logic Academy" />
            <Button size="icon" className="size-10 shrink-0" aria-label="Adicionar"><Plus className="size-4" /></Button>
          </form>
          {tasks.length === 0 ? (
            <p className="py-4 text-center text-sm text-faint">Nenhuma meta ainda.</p>
          ) : (
            <ul className="space-y-1.5">
              {tasks.map((t) => (
                <li key={t.id} className="group flex items-center gap-3 rounded-xl px-2 py-2 hover:bg-surface-2">
                  <button onClick={() => toggleTask(t.id)} className={cn("grid size-5 shrink-0 cursor-pointer place-items-center rounded-md border-2 transition", t.done ? "border-success bg-success text-on-primary" : "border-line")}>
                    {t.done && <Check className="size-3" strokeWidth={3} />}
                  </button>
                  <span className={cn("flex-1 text-sm", t.done && "text-faint line-through")}>{t.title}</span>
                  <button onClick={() => removeTask(t.id)} className="cursor-pointer text-faint opacity-0 transition group-hover:opacity-100 hover:text-danger" aria-label="Remover"><Trash2 className="size-4" /></button>
                </li>
              ))}
            </ul>
          )}
        </Card>

        {/* ---------- Histórico ---------- */}
        <Card className="lg:col-span-3">
          <CardTitle icon={<BookOpen className="size-4" />} title="Histórico de sessões" />
          {sessions.length === 0 ? (
            <EmptyState icon={<BookOpen className="size-5" />} title="Nenhuma sessão registrada" desc="Use o cronômetro de foco ou registre manualmente o tempo estudado." />
          ) : (
            <ul className="divide-y divide-line">
              {sessions.slice(0, 12).map((s) => (
                <li key={s.id} className="group flex items-center gap-3 py-2.5">
                  <div className="grid size-9 place-items-center rounded-xl bg-primary-soft text-xs font-bold text-primary">{s.minutes}m</div>
                  <div className="min-w-0 flex-1">
                    <div className="truncate text-sm font-medium">{s.topic}</div>
                    <div className="text-[11px] text-faint">{new Date(s.at).toLocaleString("pt-BR", { weekday: "short", day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" })}</div>
                  </div>
                  <button onClick={() => removeSession(s.id)} className="cursor-pointer text-faint opacity-0 transition group-hover:opacity-100 hover:text-danger" aria-label="Remover"><Trash2 className="size-4" /></button>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
      {la.modal}
    </>
  );
}
