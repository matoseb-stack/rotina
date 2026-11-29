import { useRef, useState } from "react";
import { Barcode, Database, Loader2, Plus, Search } from "lucide-react";
import type { MealSlot } from "@/types";
import { lookupBarcode, scaleHit, searchAllSources, type NutritionHit } from "@/lib/nutrition/sources";
import { useNutrition } from "@/store/nutrition";
import { Badge, Button, Card, CardTitle, Field, Input, Modal, NumberStepper, Select } from "@/components/ui";
import { SLOT_LABEL, slotForNow } from "@/lib/labels";
import { fmtInt } from "@/lib/utils";

export const SOURCE_NAME = { openfoodfacts: "Open Food Facts", usda: "USDA" } as const;

export function HitRow({ hit, onClick, action }: { hit: NutritionHit; onClick?: () => void; action?: React.ReactNode }) {
  return (
    <div className="flex items-center gap-3 rounded-xl border border-line p-2.5">
      {hit.imageUrl ? <img src={hit.imageUrl} alt="" className="size-11 rounded-lg bg-white object-contain" loading="lazy" /> : <div className="grid size-11 place-items-center rounded-lg bg-surface-2 text-faint"><Database className="size-4" /></div>}
      <button onClick={onClick} className="min-w-0 flex-1 cursor-pointer text-left">
        <div className="truncate text-sm font-semibold">{hit.name}</div>
        <div className="truncate text-[11px] text-muted">{hit.brand ? `${hit.brand} · ` : ""}{fmtInt(hit.per100.kcal)} kcal/100 g · P {hit.per100.proteinG.toFixed(1)} · C {hit.per100.carbsG.toFixed(1)} · G {hit.per100.fatG.toFixed(1)}</div>
      </button>
      <Badge tone={hit.source === "openfoodfacts" ? "success" : "secondary"}>{hit.source === "openfoodfacts" ? "OFF" : "USDA"}</Badge>
      {action}
    </div>
  );
}

/** Modal para definir a quantidade de um item encontrado e registrá-lo. */
export function AddHitModal({ hit, onClose, onConfirm, confirmLabel = "Adicionar ao diário", defaultGrams }: { hit: NutritionHit | null; onClose: () => void; onConfirm: (grams: number, slot: MealSlot) => void; confirmLabel?: string; defaultGrams?: number }) {
  const [grams, setGrams] = useState(defaultGrams ?? hit?.servingG ?? 100);
  const [slot, setSlot] = useState<MealSlot>(slotForNow());
  if (!hit) return null;
  const m = scaleHit(hit, grams);
  return (
    <Modal open onClose={onClose} title={hit.name} footer={<Button className="w-full" onClick={() => onConfirm(grams, slot)}>{confirmLabel}</Button>}>
      <p className="mb-3 text-sm text-muted">{hit.brand ?? ""} {hit.servingLabel ? `· Porção do rótulo: ${hit.servingLabel}` : ""} · Fonte: {SOURCE_NAME[hit.source]}</p>
      <div className="grid grid-cols-2 gap-3">
        <Field label="Quantidade consumida"><NumberStepper value={grams} step={5} min={1} max={3000} onChange={setGrams} suffix="g" /></Field>
        <Field label="Refeição"><Select value={slot} onChange={(e) => setSlot(e.target.value as MealSlot)}>{(Object.keys(SLOT_LABEL) as MealSlot[]).map((s) => <option key={s} value={s}>{SLOT_LABEL[s]}</option>)}</Select></Field>
      </div>
      {hit.servingG && (
        <div className="mt-2 flex gap-1.5">
          {[0.5, 1, 2].map((k) => <Button key={k} size="sm" variant="outline" onClick={() => setGrams(Math.round(hit.servingG! * k))}>{k === 0.5 ? "½" : k}× porção</Button>)}
        </div>
      )}
      <div className="mt-4 grid grid-cols-4 gap-2 text-center">
        {[
          { l: "kcal", v: fmtInt(m.kcal), c: "var(--c-kcal)" },
          { l: "Prot.", v: `${m.proteinG} g`, c: "var(--c-protein)" },
          { l: "Carb.", v: `${m.carbsG} g`, c: "var(--c-carbs)" },
          { l: "Gord.", v: `${m.fatG} g`, c: "var(--c-fat)" },
        ].map((x) => <div key={x.l} className="rounded-xl bg-surface-2 p-2"><div className="text-[10px] text-faint">{x.l}</div><div className="text-sm font-bold" style={{ color: x.c }}>{x.v}</div></div>)}
      </div>
      {(m.fiberG || m.sugarG || m.sodiumMg) && (
        <p className="mt-2 text-xs text-muted">{m.fiberG ? `Fibras ${m.fiberG} g · ` : ""}{m.sugarG ? `Açúcares ${m.sugarG} g · ` : ""}{m.sodiumMg ? `Sódio ${m.sodiumMg} mg` : ""}</p>
      )}
    </Modal>
  );
}

export function DatabaseSearch({ initialQuery = "" }: { initialQuery?: string }) {
  const [q, setQ] = useState(initialQuery);
  const [code, setCode] = useState("");
  const [loading, setLoading] = useState(false);
  const [hits, setHits] = useState<NutritionHit[] | null>(null);
  const [errors, setErrors] = useState<string[]>([]);
  const [sel, setSel] = useState<NutritionHit | null>(null);
  const abort = useRef<AbortController | null>(null);
  const addFood = useNutrition((s) => s.addFood);

  const run = async (fn: (s: AbortSignal) => Promise<{ hits: NutritionHit[]; errors: string[] }>) => {
    abort.current?.abort();
    const ac = new AbortController();
    abort.current = ac;
    setLoading(true);
    try {
      const r = await fn(ac.signal);
      setHits(r.hits);
      setErrors(r.errors);
    } catch (e) {
      if ((e as Error).name !== "AbortError") setErrors([(e as Error).message]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <Card>
      <CardTitle icon={<Database className="size-4" />} title="Bases nutricionais" subtitle="Produtos embalados e de marca: barra de proteína, salgadinhos, bebidas…" />
      <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); if (q.trim()) run((s) => searchAllSources(q.trim(), s)); }}>
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-faint" />
          <Input className="pl-9" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Ex.: barra de proteína Bold cookies" />
        </div>
        <Button disabled={!q.trim() || loading}>{loading ? <Loader2 className="size-4 animate-spin" /> : "Buscar"}</Button>
      </form>
      <form className="mt-2 flex gap-2" onSubmit={(e) => { e.preventDefault(); run(async (s) => { const h = await lookupBarcode(code, s); return { hits: h ? [h] : [], errors: [] }; }); }}>
        <div className="relative flex-1">
          <Barcode className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-faint" />
          <Input className="pl-9" value={code} onChange={(e) => setCode(e.target.value)} placeholder="Código de barras (EAN)" inputMode="numeric" />
        </div>
        <Button variant="outline" disabled={code.replace(/\D/g, "").length < 8 || loading}>Consultar</Button>
      </form>
      <div className="mt-4 space-y-2">
        {errors.length > 0 && <p className="text-xs text-warning">Não foi possível consultar: {errors.join(", ")}.</p>}
        {hits?.length === 0 && !loading && <p className="py-4 text-center text-sm text-faint">Nenhum resultado. Tente outro termo (marca + produto) ou o código de barras.</p>}
        {hits?.map((h) => <HitRow key={h.id} hit={h} onClick={() => setSel(h)} action={<Button size="icon" variant="soft" onClick={() => setSel(h)} aria-label="Adicionar"><Plus className="size-4" /></Button>} />)}
      </div>
      <p className="mt-4 text-[11px] text-faint">Fontes: Open Food Facts (base aberta e colaborativa) e USDA FoodData Central. Valores por 100 g/ml; confira o rótulo quando possível.</p>
      {sel && (
        <AddHitModal
          key={sel.id}
          hit={sel}
          onClose={() => setSel(null)}
          onConfirm={(grams, slot) => {
            addFood({ name: sel.name, brand: sel.brand, grams, slot, source: sel.source, ...scaleHit(sel, grams) });
            setSel(null);
          }}
        />
      )}
    </Card>
  );
}
