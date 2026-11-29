import { useState } from "react";
import { Camera, Database, Plus, Trash2, Utensils } from "lucide-react";
import type { MealSlot } from "@/types";
import { EMPTY_FOODS, sumMacros, useNutrition } from "@/store/nutrition";
import { useProfile } from "@/store/profile";
import { Badge, Button, Card, CardTitle, EmptyState, Field, Input, Modal, NumberStepper, ProgressBar, ProgressRing, Select } from "@/components/ui";
import { SLOT_LABEL, slotForNow } from "@/lib/labels";
import { dayKey, fmtInt } from "@/lib/utils";
import { kcalFromMacros } from "@/lib/calc";

export function useMacrosToday() {
  const foods = useNutrition((s) => s.foods[dayKey()] ?? EMPTY_FOODS);
  const goals = useProfile((s) => s.profile.nutrition);
  return { foods, goals, totals: sumMacros(foods) };
}

export function MacroBars({ totals, goals }: { totals: ReturnType<typeof sumMacros>; goals: { proteinG: number; carbsG: number; fatG: number } }) {
  const rows = [
    { k: "Proteínas", v: totals.proteinG, g: goals.proteinG, c: "var(--c-protein)" },
    { k: "Carboidratos", v: totals.carbsG, g: goals.carbsG, c: "var(--c-carbs)" },
    { k: "Gorduras", v: totals.fatG, g: goals.fatG, c: "var(--c-fat)" },
  ];
  return (
    <div className="space-y-3">
      {rows.map((r) => (
        <div key={r.k}>
          <div className="mb-1 flex justify-between text-xs">
            <span className="font-semibold" style={{ color: r.c }}>{r.k}</span>
            <span className="text-muted"><b className="text-ink">{Math.round(r.v)}</b> / {r.g} g · faltam {Math.max(0, Math.round(r.g - r.v))} g</span>
          </div>
          <ProgressBar value={r.v} max={r.g} color={r.c} />
        </div>
      ))}
    </div>
  );
}

const SOURCE_BADGE = { manual: "Manual", ai: "IA", openfoodfacts: "Open Food Facts", usda: "USDA" } as const;

export function MacrosView({ onGoPhoto, onGoSearch }: { onGoPhoto: () => void; onGoSearch: () => void }) {
  const { foods, goals, totals } = useMacrosToday();
  const { addFood, removeFood } = useNutrition();
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ name: "", slot: slotForNow() as MealSlot, grams: 100, proteinG: 0, carbsG: 0, fatG: 0, kcal: 0 });
  const remaining = goals.kcal - totals.kcal;
  const distribution = totals.kcal
    ? [
        { label: "P", pct: Math.round(((totals.proteinG * 4) / totals.kcal) * 100), c: "var(--c-protein)" },
        { label: "C", pct: Math.round(((totals.carbsG * 4) / totals.kcal) * 100), c: "var(--c-carbs)" },
        { label: "G", pct: Math.round(((totals.fatG * 9) / totals.kcal) * 100), c: "var(--c-fat)" },
      ]
    : [];

  return (
    <div className="grid gap-5 lg:grid-cols-5">
      <Card className="lg:col-span-2">
        <CardTitle icon={<Utensils className="size-4" />} title="Estrutura do dia" subtitle="Calorias e macros vs. meta da triagem" />
        <div className="flex items-center gap-5">
          <ProgressRing value={totals.kcal} max={goals.kcal} size={140} stroke={12} color={remaining < 0 ? "var(--c-danger)" : "var(--c-kcal)"}>
            <div>
              <div className="text-2xl font-bold tabular-nums">{fmtInt(totals.kcal)}</div>
              <div className="text-[11px] text-muted">de {fmtInt(goals.kcal)} kcal</div>
            </div>
          </ProgressRing>
          <div className="space-y-2">
            <div>
              <div className="text-[11px] font-semibold text-faint">{remaining >= 0 ? "Restam" : "Acima da meta"}</div>
              <div className={remaining >= 0 ? "text-xl font-bold" : "text-xl font-bold text-danger"}>{fmtInt(Math.abs(remaining))} kcal</div>
            </div>
            {distribution.length > 0 && (
              <div className="flex gap-1.5">
                {distribution.map((d) => <Badge key={d.label} tone="neutral"><span style={{ color: d.c }}>●</span> {d.label} {d.pct}%</Badge>)}
              </div>
            )}
          </div>
        </div>
        <div className="mt-5"><MacroBars totals={totals} goals={goals} /></div>
      </Card>

      <Card className="lg:col-span-3">
        <CardTitle title="Refeições de hoje" subtitle={`${foods.length} item(ns) registrados`} action={
          <div className="flex gap-1.5">
            <Button size="sm" variant="soft" onClick={onGoPhoto}><Camera className="size-4" /> Foto</Button>
            <Button size="sm" variant="outline" onClick={onGoSearch}><Database className="size-4" /></Button>
            <Button size="sm" onClick={() => setOpen(true)}><Plus className="size-4" /></Button>
          </div>
        } />
        {foods.length === 0 ? (
          <EmptyState icon={<Utensils className="size-5" />} title="Nada registrado hoje" desc="Tire uma foto da refeição para a IA estimar, busque um produto nas bases nutricionais ou adicione manualmente." action={<Button onClick={onGoPhoto}><Camera className="size-4" /> Analisar foto</Button>} />
        ) : (
          <div className="space-y-4">
            {(Object.keys(SLOT_LABEL) as MealSlot[]).map((slot) => {
              const list = foods.filter((f) => f.slot === slot);
              if (!list.length) return null;
              const t = sumMacros(list);
              return (
                <div key={slot}>
                  <div className="mb-1.5 flex items-center justify-between text-xs font-semibold text-muted">
                    <span>{SLOT_LABEL[slot]}</span>
                    <span>{fmtInt(t.kcal)} kcal</span>
                  </div>
                  <ul className="divide-y divide-line rounded-xl border border-line">
                    {list.map((f) => (
                      <li key={f.id} className="group flex items-center gap-3 px-3 py-2.5">
                        <div className="min-w-0 flex-1">
                          <div className="truncate text-sm font-medium">{f.name}{f.brand ? <span className="text-faint"> · {f.brand}</span> : null}</div>
                          <div className="text-[11px] text-muted">
                            {f.grams ? `${f.grams} g · ` : ""}<span style={{ color: "var(--c-protein)" }}>P {Math.round(f.proteinG)}</span> · <span style={{ color: "var(--c-carbs)" }}>C {Math.round(f.carbsG)}</span> · <span style={{ color: "var(--c-fat)" }}>G {Math.round(f.fatG)}</span>
                          </div>
                        </div>
                        <Badge tone={f.source === "ai" ? "primary" : "neutral"}>{SOURCE_BADGE[f.source]}</Badge>
                        <span className="w-16 text-right text-sm font-bold">{fmtInt(f.kcal)}</span>
                        <button onClick={() => removeFood(f.id)} className="cursor-pointer text-faint hover:text-danger" aria-label="Remover"><Trash2 className="size-4" /></button>
                      </li>
                    ))}
                  </ul>
                </div>
              );
            })}
          </div>
        )}
      </Card>

      <Modal open={open} onClose={() => setOpen(false)} title="Adicionar alimento" footer={
        <Button className="w-full" disabled={!form.name.trim()} onClick={() => {
          addFood({ ...form, kcal: form.kcal || kcalFromMacros(form.proteinG, form.carbsG, form.fatG), source: "manual" });
          setOpen(false);
          setForm({ ...form, name: "", proteinG: 0, carbsG: 0, fatG: 0, kcal: 0 });
        }}>Adicionar</Button>
      }>
        <div className="space-y-3">
          <Field label="Alimento"><Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Ex.: Omelete de 2 ovos" /></Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Refeição"><Select value={form.slot} onChange={(e) => setForm({ ...form, slot: e.target.value as MealSlot })}>{(Object.keys(SLOT_LABEL) as MealSlot[]).map((s) => <option key={s} value={s}>{SLOT_LABEL[s]}</option>)}</Select></Field>
            <Field label="Quantidade (g)"><NumberStepper value={form.grams} step={10} onChange={(grams) => setForm({ ...form, grams })} /></Field>
            <Field label="Proteínas (g)"><NumberStepper value={form.proteinG} onChange={(proteinG) => setForm({ ...form, proteinG })} /></Field>
            <Field label="Carboidratos (g)"><NumberStepper value={form.carbsG} onChange={(carbsG) => setForm({ ...form, carbsG })} /></Field>
            <Field label="Gorduras (g)"><NumberStepper value={form.fatG} onChange={(fatG) => setForm({ ...form, fatG })} /></Field>
            <Field label="Calorias" hint={`Vazio = calculado (${kcalFromMacros(form.proteinG, form.carbsG, form.fatG)} kcal)`}><NumberStepper value={form.kcal} step={10} onChange={(kcal) => setForm({ ...form, kcal })} /></Field>
          </div>
        </div>
      </Modal>
    </div>
  );
}
