import { useRef, useState } from "react";
import { AlertCircle, Camera, Check, Database, ImagePlus, Loader2, Package, RefreshCw, Sparkles, Trash2, X } from "lucide-react";
import type { MealSlot } from "@/types";
import { analyzeFoodPhoto, prepareImage } from "@/lib/ai/client";
import type { FoodAnalysis } from "@/lib/ai/foodSchema";
import type { ImageMediaType } from "@/lib/ai/analyzeCore";
import { lookupBarcode, scaleHit, searchAllSources, type NutritionHit } from "@/lib/nutrition/sources";
import { useNutrition } from "@/store/nutrition";
import { Badge, Button, Card, CardTitle, Field, Input, NumberStepper, Select } from "@/components/ui";
import { SLOT_LABEL, slotForNow } from "@/lib/labels";
import { cn, fmtInt } from "@/lib/utils";
import { AddHitModal, HitRow, SOURCE_NAME } from "./DatabaseSearch";

interface EditableItem {
  key: string;
  include: boolean;
  name: string;
  portion: string;
  grams: number;
  baseGrams: number;
  base: { kcal: number; proteinG: number; carbsG: number; fatG: number; fiberG: number };
  confidence: "baixa" | "média" | "alta";
  packaged: boolean;
  brand: string | null;
  query: string | null;
  barcode: string | null;
  source: "ai" | "openfoodfacts" | "usda";
  suggestions?: NutritionHit[];
  lookup?: "loading" | "done" | "error";
}

const scaled = (it: EditableItem) => {
  const f = it.baseGrams ? it.grams / it.baseGrams : 1;
  return {
    kcal: Math.round(it.base.kcal * f),
    proteinG: +(it.base.proteinG * f).toFixed(1),
    carbsG: +(it.base.carbsG * f).toFixed(1),
    fatG: +(it.base.fatG * f).toFixed(1),
    fiberG: +(it.base.fiberG * f).toFixed(1),
  };
};

const toEditable = (a: FoodAnalysis): EditableItem[] =>
  a.items.map((i, idx) => ({
    key: `${idx}-${i.name}`,
    include: true,
    name: i.name,
    portion: i.portion_description,
    grams: Math.max(1, Math.round(i.estimated_grams)),
    baseGrams: Math.max(1, Math.round(i.estimated_grams)),
    base: { kcal: i.kcal, proteinG: i.protein_g, carbsG: i.carbs_g, fatG: i.fat_g, fiberG: i.fiber_g },
    confidence: i.confidence,
    packaged: i.is_packaged,
    brand: i.brand,
    query: i.product_query || (i.is_packaged ? [i.brand, i.name].filter(Boolean).join(" ") : null),
    barcode: i.barcode,
    source: "ai",
  }));

export function PhotoAIView() {
  const fileRef = useRef<HTMLInputElement>(null);
  const camRef = useRef<HTMLInputElement>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [image, setImage] = useState<{ base64: string; mediaType: ImageMediaType } | null>(null);
  const [note, setNote] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [analysis, setAnalysis] = useState<FoodAnalysis | null>(null);
  const [items, setItems] = useState<EditableItem[]>([]);
  const [slot, setSlot] = useState<MealSlot>(slotForNow());
  const [refine, setRefine] = useState<{ key: string; hit: NutritionHit } | null>(null);
  const [saved, setSaved] = useState(false);
  const addFood = useNutrition((s) => s.addFood);

  const patch = (key: string, p: Partial<EditableItem>) => setItems((list) => list.map((x) => (x.key === key ? { ...x, ...p } : x)));

  const onFile = async (f?: File | null) => {
    if (!f) return;
    setError(null);
    setAnalysis(null);
    setItems([]);
    setSaved(false);
    try {
      const img = await prepareImage(f);
      setPreview(img.dataUrl);
      setImage({ base64: img.base64, mediaType: img.mediaType });
    } catch (e) {
      setError((e as Error).message);
    }
  };

  /** Para itens embalados, consulta automaticamente as bases externas (código de barras → busca por nome). */
  const lookupPackaged = async (list: EditableItem[]) => {
    for (const it of list.filter((x) => x.packaged && (x.query || x.barcode))) {
      patch(it.key, { lookup: "loading" });
      try {
        let hits: NutritionHit[] = [];
        if (it.barcode) {
          const h = await lookupBarcode(it.barcode);
          if (h) hits = [h];
        }
        if (!hits.length && it.query) hits = (await searchAllSources(it.query)).hits;
        patch(it.key, { suggestions: hits.slice(0, 3), lookup: "done" });
      } catch {
        patch(it.key, { lookup: "error" });
      }
    }
  };

  const analyze = async () => {
    if (!image) return;
    setLoading(true);
    setError(null);
    setSaved(false);
    try {
      const a = await analyzeFoodPhoto(image, note);
      setAnalysis(a);
      const list = toEditable(a);
      setItems(list);
      void lookupPackaged(list);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  };

  const applyHit = (key: string, hit: NutritionHit, grams: number) => {
    const m = scaleHit(hit, grams);
    patch(key, {
      name: hit.name,
      brand: hit.brand ?? null,
      grams,
      baseGrams: grams,
      base: { kcal: m.kcal, proteinG: m.proteinG, carbsG: m.carbsG, fatG: m.fatG, fiberG: m.fiberG ?? 0 },
      source: hit.source,
      confidence: "alta",
    });
  };

  const included = items.filter((i) => i.include);
  const total = included.reduce(
    (a, i) => {
      const m = scaled(i);
      return { kcal: a.kcal + m.kcal, p: a.p + m.proteinG, c: a.c + m.carbsG, f: a.f + m.fatG };
    },
    { kcal: 0, p: 0, c: 0, f: 0 },
  );

  const saveAll = () => {
    for (const i of included) addFood({ name: i.name, brand: i.brand ?? undefined, grams: i.grams, slot, source: i.source, ...scaled(i) });
    setSaved(true);
  };

  const reset = () => {
    setPreview(null);
    setImage(null);
    setAnalysis(null);
    setItems([]);
    setNote("");
    setError(null);
    setSaved(false);
  };

  return (
    <div className="grid gap-5 lg:grid-cols-5">
      <Card className="lg:col-span-2">
        <CardTitle icon={<Sparkles className="size-4" />} title="Foto da refeição" subtitle="A IA estima calorias, porções e macros" />
        <input ref={fileRef} type="file" accept="image/*" className="hidden" onChange={(e) => { void onFile(e.target.files?.[0]); e.target.value = ""; }} />
        <input ref={camRef} type="file" accept="image/*" capture="environment" className="hidden" onChange={(e) => { void onFile(e.target.files?.[0]); e.target.value = ""; }} />
        {preview ? (
          <div className="relative overflow-hidden rounded-2xl border border-line">
            <img src={preview} alt="Refeição" className="max-h-80 w-full object-cover" />
            <button onClick={reset} className="absolute right-2 top-2 grid size-8 cursor-pointer place-items-center rounded-full bg-black/55 text-on-primary backdrop-blur" aria-label="Remover foto"><X className="size-4" /></button>
            {loading && (
              <div className="absolute inset-0 grid place-items-center bg-black/40 text-on-primary backdrop-blur-[2px]">
                <div className="flex flex-col items-center gap-2 text-sm font-semibold"><Loader2 className="size-7 animate-spin" /> Analisando a refeição…</div>
              </div>
            )}
          </div>
        ) : (
          <div
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => { e.preventDefault(); void onFile(e.dataTransfer.files?.[0]); }}
            className="flex flex-col items-center rounded-2xl border-2 border-dashed border-line bg-surface-2/50 px-4 py-10 text-center"
          >
            <div className="mb-3 grid size-14 place-items-center rounded-2xl bg-primary-soft text-primary"><Camera className="size-6" /></div>
            <div className="font-semibold">Envie a foto do prato ou do produto</div>
            <p className="mt-1 text-xs text-muted">Arraste aqui, tire uma foto ou escolha da galeria</p>
            <div className="mt-4 flex gap-2">
              <Button onClick={() => camRef.current?.click()}><Camera className="size-4" /> Câmera</Button>
              <Button variant="outline" onClick={() => fileRef.current?.click()}><ImagePlus className="size-4" /> Galeria</Button>
            </div>
          </div>
        )}
        <Field className="mt-4" label="Detalhes (opcional)" hint="Ajuda a IA: quantidade, preparo, marca, se comeu tudo…">
          <Input value={note} onChange={(e) => setNote(e.target.value)} placeholder="Ex.: frango grelhado, comi metade do arroz" />
        </Field>
        <Button size="lg" className="mt-4 w-full" disabled={!image || loading} onClick={analyze}>
          {loading ? <Loader2 className="size-4 animate-spin" /> : <Sparkles className="size-4" />} {analysis ? "Analisar novamente" : "Analisar com IA"}
        </Button>
        {error && (
          <div className="mt-3 flex gap-2 rounded-xl bg-danger/10 p-3 text-sm text-danger"><AlertCircle className="mt-0.5 size-4 shrink-0" /> {error}</div>
        )}
        <p className="mt-3 text-[11px] text-faint">As estimativas por foto têm margem de erro (porções, óleo e molhos ocultos). Ajuste as gramas se souber o valor real.</p>
      </Card>

      <Card className="lg:col-span-3">
        <CardTitle title={analysis?.meal_title ?? "Resultado da análise"} subtitle={analysis ? `${items.length} item(ns) identificados` : "Envie uma foto para começar"} />
        {!analysis ? (
          <div className="grid gap-3 sm:grid-cols-3">
            {[
              { i: Camera, t: "1. Foto", d: "Tire a foto de cima, com o prato inteiro visível." },
              { i: Sparkles, t: "2. IA estima", d: "Itens, porções em gramas, calorias e macros." },
              { i: Database, t: "3. Bases externas", d: "Produtos de marca são conferidos no Open Food Facts e USDA." },
            ].map((s) => (
              <div key={s.t} className="rounded-2xl bg-surface-2 p-4">
                <s.i className="mb-2 size-5 text-primary" />
                <div className="text-sm font-semibold">{s.t}</div>
                <p className="mt-1 text-xs text-muted">{s.d}</p>
              </div>
            ))}
          </div>
        ) : !analysis.is_food ? (
          <div className="rounded-2xl bg-warning/10 p-4 text-sm text-warning">Não identificamos comida nesta imagem. Tente outra foto.</div>
        ) : (
          <>
            <div className="space-y-3">
              {items.map((it) => {
                const m = scaled(it);
                return (
                  <div key={it.key} className={cn("rounded-2xl border p-3 transition", it.include ? "border-line" : "border-dashed border-line opacity-50")}>
                    <div className="flex items-start gap-3">
                      <button onClick={() => patch(it.key, { include: !it.include })} className={cn("mt-1 grid size-5 shrink-0 cursor-pointer place-items-center rounded-md border-2", it.include ? "border-primary bg-primary text-on-primary" : "border-line")} aria-label="Incluir">
                        {it.include && <Check className="size-3" strokeWidth={3} />}
                      </button>
                      <div className="min-w-0 flex-1">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <Input className="h-8 max-w-xs font-semibold" value={it.name} onChange={(e) => patch(it.key, { name: e.target.value })} />
                          {it.packaged && <Badge tone="warning"><Package className="size-3" /> Embalado</Badge>}
                          <Badge tone={it.confidence === "alta" ? "success" : it.confidence === "média" ? "warning" : "danger"}>confiança {it.confidence}</Badge>
                          {it.source !== "ai" && <Badge tone="success">{SOURCE_NAME[it.source]}</Badge>}
                        </div>
                        <div className="mt-1 text-xs text-muted">{it.portion}{it.brand ? ` · ${it.brand}` : ""}</div>
                      </div>
                      <button onClick={() => setItems(items.filter((x) => x.key !== it.key))} className="cursor-pointer text-faint hover:text-danger" aria-label="Remover"><Trash2 className="size-4" /></button>
                    </div>
                    <div className="mt-3 flex flex-wrap items-center gap-3 pl-8">
                      <div className="w-36"><NumberStepper value={it.grams} step={10} min={1} max={3000} onChange={(grams) => patch(it.key, { grams })} suffix="g" /></div>
                      <div className="flex flex-wrap gap-3 text-xs">
                        <span className="font-bold" style={{ color: "var(--c-kcal)" }}>{fmtInt(m.kcal)} kcal</span>
                        <span style={{ color: "var(--c-protein)" }}>P {m.proteinG} g</span>
                        <span style={{ color: "var(--c-carbs)" }}>C {m.carbsG} g</span>
                        <span style={{ color: "var(--c-fat)" }}>G {m.fatG} g</span>
                      </div>
                    </div>
                    {it.packaged && (
                      <div className="mt-3 rounded-xl bg-surface-2 p-2.5 pl-8">
                        <div className="mb-1.5 flex items-center gap-1.5 text-[11px] font-semibold text-muted">
                          <Database className="size-3.5" /> Fontes alternativas {it.query ? `— "${it.query}"` : ""}
                          {it.lookup === "loading" && <Loader2 className="size-3 animate-spin" />}
                          {(it.lookup === "done" || it.lookup === "error") && (
                            <button className="ml-auto cursor-pointer text-primary" onClick={() => void lookupPackaged([it])}><RefreshCw className="size-3" /></button>
                          )}
                        </div>
                        {it.lookup === "error" && <p className="text-xs text-warning">Não foi possível consultar as bases agora.</p>}
                        {it.lookup === "done" && !it.suggestions?.length && <p className="text-xs text-faint">Nada encontrado — mantenha a estimativa da IA ou busque na aba “Bases nutricionais”.</p>}
                        <div className="space-y-1.5">
                          {it.suggestions?.map((h) => (
                            <HitRow key={h.id} hit={h} onClick={() => setRefine({ key: it.key, hit: h })} action={<Button size="sm" variant="soft" onClick={() => setRefine({ key: it.key, hit: h })}>Usar</Button>} />
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>

            {analysis.notes.length > 0 && (
              <ul className="mt-4 space-y-1 rounded-xl bg-info/8 p-3 text-xs text-muted">
                {analysis.notes.map((n, i) => <li key={i}>• {n}</li>)}
              </ul>
            )}

            <div className="mt-4 flex flex-wrap items-center gap-3 rounded-2xl bg-primary-soft p-4">
              <div className="flex-1">
                <div className="text-xs font-semibold text-primary">Total selecionado</div>
                <div className="text-2xl font-bold">{fmtInt(total.kcal)} kcal</div>
                <div className="text-xs text-muted">P {Math.round(total.p)} g · C {Math.round(total.c)} g · G {Math.round(total.f)} g</div>
              </div>
              <Select className="w-40" value={slot} onChange={(e) => setSlot(e.target.value as MealSlot)}>
                {(Object.keys(SLOT_LABEL) as MealSlot[]).map((s) => <option key={s} value={s}>{SLOT_LABEL[s]}</option>)}
              </Select>
              <Button disabled={!included.length || saved} onClick={saveAll}>{saved ? <><Check className="size-4" /> Registrado</> : "Adicionar ao diário"}</Button>
            </div>
          </>
        )}
      </Card>

      {refine && (
        <AddHitModal
          key={refine.hit.id}
          hit={refine.hit}
          defaultGrams={refine.hit.servingG ?? items.find((i) => i.key === refine.key)?.grams}
          confirmLabel="Usar estes valores"
          onClose={() => setRefine(null)}
          onConfirm={(grams) => { applyHit(refine.key, refine.hit, grams); setRefine(null); }}
        />
      )}
    </div>
  );
}
