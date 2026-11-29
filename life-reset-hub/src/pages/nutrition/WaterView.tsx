import { useState } from "react";
import { Clock, Droplets, GlassWater, Lightbulb, Plus, Trash2, Undo2 } from "lucide-react";
import { EMPTY_WATER, useNutrition } from "@/store/nutrition";
import { useProfile } from "@/store/profile";
import { waterPace } from "@/lib/calc";
import { Button, Card, CardTitle, NumberStepper, ProgressRing } from "@/components/ui";
import { cn, dayKey, fmtMl } from "@/lib/utils";

const QUICK = [
  { ml: 200, label: "Copo" },
  { ml: 300, label: "Caneca" },
  { ml: 500, label: "Garrafa" },
  { ml: 750, label: "Squeeze" },
];

export function useWaterToday() {
  const entries = useNutrition((s) => s.water[dayKey()] ?? EMPTY_WATER);
  const goal = useProfile((s) => s.profile.nutrition.waterMl);
  const total = entries.reduce((a, e) => a + e.ml, 0);
  return { entries, goal, total, remaining: Math.max(0, goal - total) };
}

export function WaterView() {
  const { addWater, undoWater, removeWater } = useNutrition();
  const { entries, goal, total, remaining } = useWaterToday();
  const { wakeHour, sleepHour } = useProfile((s) => s.profile.nutrition);
  const [custom, setCustom] = useState(250);

  const now = new Date();
  const expected = waterPace(goal, wakeHour, sleepHour, now);
  const behind = Math.max(0, expected - total);
  const endHour = (sleepHour <= wakeHour ? sleepHour + 24 : sleepHour) - 1;
  const hoursLeft = Math.max(0, endHour - (now.getHours() + now.getMinutes() / 60));
  const perHour = hoursLeft > 0.25 ? Math.ceil(remaining / hoursLeft / 50) * 50 : remaining;
  const pct = goal ? Math.round((total / goal) * 100) : 0;

  const tip =
    total >= goal
      ? { tone: "success", text: "Meta batida! 🎉 Continue bebendo conforme a sede, principalmente se treinar ou o dia estiver quente." }
      : behind > 300
        ? { tone: "warning", text: `Você está ${fmtMl(behind)} atrás do ritmo ideal para este horário. Beba 1 copo agora e mais um nos próximos 30 minutos.` }
        : hoursLeft <= 0
          ? { tone: "info", text: "Perto da hora de dormir: prefira pequenos goles para não atrapalhar o sono. Amanhã comece cedo!" }
          : { tone: "primary", text: `No ritmo certo! Beba cerca de ${fmtMl(perHour)} por hora até ${String(endHour % 24).padStart(2, "0")}h para fechar a meta.` };

  return (
    <div className="grid gap-5 lg:grid-cols-5">
      <Card className="lg:col-span-3">
        <CardTitle icon={<Droplets className="size-4" />} title="Hidratação de hoje" subtitle={`Meta: ${fmtMl(goal)} (definida na triagem)`} />
        <div className="flex flex-col items-center gap-6 sm:flex-row">
          <ProgressRing value={total} max={goal} size={188} stroke={14} color="var(--c-water)">
            <div>
              <Droplets className="mx-auto mb-1 size-5 text-water" />
              <div className="text-3xl font-bold tabular-nums">{fmtMl(total)}</div>
              <div className="text-xs text-muted">{pct}% da meta</div>
            </div>
          </ProgressRing>
          <div className="w-full flex-1 space-y-3">
            <div className="rounded-2xl bg-water/10 p-4">
              <div className="text-xs font-semibold text-water">Falta beber</div>
              <div className="text-3xl font-bold text-water">{fmtMl(remaining)}</div>
              <div className="mt-1 text-xs text-muted">{remaining > 0 ? `≈ ${Math.ceil(remaining / 250)} copos de 250 ml` : "Meta concluída"}</div>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div className="rounded-xl bg-surface-2 p-3">
                <div className="flex items-center gap-1 text-[11px] font-semibold text-faint"><Clock className="size-3" /> Ideal até agora</div>
                <div className="font-bold">{fmtMl(expected)}</div>
              </div>
              <div className="rounded-xl bg-surface-2 p-3">
                <div className="text-[11px] font-semibold text-faint">Ritmo sugerido</div>
                <div className="font-bold">{remaining ? `${fmtMl(perHour)}/h` : "—"}</div>
              </div>
            </div>
          </div>
        </div>

        <div className="mt-6 grid grid-cols-4 gap-2">
          {QUICK.map((q) => (
            <button key={q.ml} onClick={() => addWater(q.ml)} className="group flex cursor-pointer flex-col items-center gap-1 rounded-2xl border border-line bg-surface py-3 transition hover:border-water hover:bg-water/5 active:scale-95">
              <GlassWater className="size-5 text-water transition group-hover:scale-110" />
              <span className="text-sm font-bold">+{q.ml}</span>
              <span className="text-[10px] text-faint">{q.label}</span>
            </button>
          ))}
        </div>
        <div className="mt-3 flex gap-2">
          <div className="flex-1"><NumberStepper value={custom} step={50} min={50} max={3000} onChange={setCustom} suffix="ml" /></div>
          <Button variant="secondary" onClick={() => addWater(custom)} style={{ background: "var(--c-water)" }}><Plus className="size-4" /> Adicionar</Button>
          <Button variant="outline" onClick={() => undoWater()} disabled={!entries.length} aria-label="Desfazer"><Undo2 className="size-4" /></Button>
        </div>
      </Card>

      <div className="space-y-5 lg:col-span-2">
        <Card>
          <div className={cn("flex gap-3 rounded-xl p-3 text-sm", { success: "bg-success/10", warning: "bg-warning/12", info: "bg-info/10", primary: "bg-primary-soft" }[tip.tone])}>
            <Lightbulb className={cn("mt-0.5 size-5 shrink-0", { success: "text-success", warning: "text-warning", info: "text-info", primary: "text-primary" }[tip.tone])} />
            <p>{tip.text}</p>
          </div>
          <ul className="mt-4 space-y-2 text-sm text-muted">
            <li>💧 Comece o dia com 1–2 copos logo ao acordar.</li>
            <li>🏋️ Beba 400–600 ml nas 2 h antes do treino e ~200 ml a cada 20 min de exercício.</li>
            <li>🍽️ Um copo antes de cada refeição ajuda na saciedade.</li>
            <li>📍 Deixe uma garrafa sempre à vista na mesa de estudo.</li>
            <li>🟡 Urina clara a amarelo-palha é sinal de boa hidratação.</li>
          </ul>
        </Card>
        <Card>
          <CardTitle title="Registros de hoje" subtitle={`${entries.length} registro(s)`} />
          {entries.length === 0 ? (
            <p className="py-3 text-center text-sm text-faint">Nenhum registro ainda.</p>
          ) : (
            <ul className="max-h-60 space-y-1 overflow-y-auto">
              {[...entries].reverse().map((e) => (
                <li key={e.id} className="group flex items-center gap-3 rounded-lg px-2 py-1.5 hover:bg-surface-2">
                  <Droplets className="size-4 text-water" />
                  <span className="flex-1 text-sm font-medium">{fmtMl(e.ml)}</span>
                  <span className="text-xs text-faint">{new Date(e.at).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}</span>
                  <button onClick={() => removeWater(e.id)} className="cursor-pointer text-faint opacity-0 transition group-hover:opacity-100 hover:text-danger" aria-label="Remover"><Trash2 className="size-3.5" /></button>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </div>
  );
}
