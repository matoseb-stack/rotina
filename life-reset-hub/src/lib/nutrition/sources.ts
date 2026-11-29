/**
 * Fontes nutricionais alternativas para produtos embalados/de marca:
 *  - Open Food Facts (aberta, sem chave, ótima para produtos com código de barras / marcas brasileiras)
 *  - USDA FoodData Central (alimentos genéricos e marcas, chave gratuita)
 * Todos os valores são normalizados por 100 g (ou 100 ml).
 */
import { useSettings } from "@/store/settings";

export interface NutritionHit {
  id: string;
  source: "openfoodfacts" | "usda";
  name: string;
  brand?: string;
  imageUrl?: string;
  servingG?: number;
  servingLabel?: string;
  per100: { kcal: number; proteinG: number; carbsG: number; fatG: number; fiberG?: number; sugarG?: number; sodiumMg?: number };
}

const num = (v: unknown) => (typeof v === "number" && isFinite(v) ? v : typeof v === "string" && v.trim() !== "" && isFinite(+v) ? +v : 0);

// ----------------------------------------------------------------- Open Food Facts
const OFF = "https://world.openfoodfacts.org";
const OFF_FIELDS = "code,product_name,product_name_pt,brands,image_front_small_url,nutriments,serving_size,serving_quantity";

interface OffProduct {
  code?: string;
  product_name?: string;
  product_name_pt?: string;
  brands?: string;
  image_front_small_url?: string;
  serving_size?: string;
  serving_quantity?: number | string;
  nutriments?: Record<string, number | string>;
}

function mapOff(p: OffProduct): NutritionHit | null {
  const n = p.nutriments ?? {};
  const kcal = num(n["energy-kcal_100g"]) || num(n["energy_100g"]) / 4.184;
  const name = p.product_name_pt || p.product_name;
  if (!name || !kcal) return null;
  return {
    id: `off-${p.code}`,
    source: "openfoodfacts",
    name,
    brand: p.brands?.split(",")[0]?.trim(),
    imageUrl: p.image_front_small_url,
    servingG: num(p.serving_quantity) || undefined,
    servingLabel: p.serving_size,
    per100: {
      kcal: Math.round(kcal),
      proteinG: num(n["proteins_100g"]),
      carbsG: num(n["carbohydrates_100g"]),
      fatG: num(n["fat_100g"]),
      fiberG: num(n["fiber_100g"]) || undefined,
      sugarG: num(n["sugars_100g"]) || undefined,
      sodiumMg: num(n["sodium_100g"]) ? Math.round(num(n["sodium_100g"]) * 1000) : undefined,
    },
  };
}

export async function searchOpenFoodFacts(query: string, signal?: AbortSignal): Promise<NutritionHit[]> {
  const url = `${OFF}/cgi/search.pl?search_terms=${encodeURIComponent(query)}&search_simple=1&action=process&json=1&page_size=15&fields=${OFF_FIELDS}`;
  const r = await fetch(url, { signal });
  if (!r.ok) throw new Error("Open Food Facts indisponível.");
  const data = (await r.json()) as { products?: OffProduct[] };
  return (data.products ?? []).map(mapOff).filter((x): x is NutritionHit => x !== null);
}

export async function lookupBarcode(code: string, signal?: AbortSignal): Promise<NutritionHit | null> {
  const clean = code.replace(/\D/g, "");
  if (clean.length < 8) return null;
  const r = await fetch(`${OFF}/api/v2/product/${clean}.json?fields=${OFF_FIELDS}`, { signal });
  if (!r.ok) return null;
  const data = (await r.json()) as { status?: number; product?: OffProduct };
  return data.status === 1 && data.product ? mapOff({ ...data.product, code: clean }) : null;
}

// ----------------------------------------------------------------- USDA FoodData Central
interface UsdaFood {
  fdcId: number;
  description: string;
  brandName?: string;
  brandOwner?: string;
  servingSize?: number;
  servingSizeUnit?: string;
  householdServingFullText?: string;
  foodNutrients?: Array<{ nutrientNumber?: string; nutrientName?: string; unitName?: string; value?: number }>;
}

function mapUsda(f: UsdaFood): NutritionHit {
  const get = (nr: string) => num(f.foodNutrients?.find((n) => n.nutrientNumber === nr)?.value);
  const kcal = get("208") || get("957") || get("958");
  return {
    id: `usda-${f.fdcId}`,
    source: "usda",
    name: f.description.charAt(0) + f.description.slice(1).toLowerCase(),
    brand: f.brandName || f.brandOwner,
    servingG: f.servingSizeUnit?.toLowerCase() === "g" ? f.servingSize : undefined,
    servingLabel: f.householdServingFullText,
    per100: {
      kcal: Math.round(kcal),
      proteinG: get("203"),
      carbsG: get("205"),
      fatG: get("204"),
      fiberG: get("291") || undefined,
      sugarG: get("269") || undefined,
      sodiumMg: get("307") || undefined,
    },
  };
}

export async function searchUsda(query: string, signal?: AbortSignal): Promise<NutritionHit[]> {
  const { usdaKey, apiBase } = useSettings.getState();
  let data: { foods?: UsdaFood[] } | null = null;
  if (!usdaKey) {
    // Tenta o proxy do servidor (chave fica no servidor); se não existir, cai no DEMO_KEY direto.
    try {
      const r = await fetch(`${apiBase}/api/usda?q=${encodeURIComponent(query)}`, { signal });
      if (r.ok && r.headers.get("content-type")?.includes("json")) data = await r.json();
    } catch {
      /* sem servidor */
    }
  }
  if (!data) {
    const key = usdaKey || "DEMO_KEY";
    const r = await fetch(`https://api.nal.usda.gov/fdc/v1/foods/search?api_key=${encodeURIComponent(key)}&pageSize=12&query=${encodeURIComponent(query)}`, { signal });
    if (!r.ok) throw new Error("USDA indisponível (limite do DEMO_KEY?).");
    data = await r.json();
  }
  return (data?.foods ?? []).map(mapUsda).filter((h) => h.per100.kcal > 0);
}

/** Busca nas duas bases em paralelo e junta os resultados (Open Food Facts primeiro). */
export async function searchAllSources(query: string, signal?: AbortSignal): Promise<{ hits: NutritionHit[]; errors: string[] }> {
  const [off, usda] = await Promise.allSettled([searchOpenFoodFacts(query, signal), searchUsda(query, signal)]);
  const hits: NutritionHit[] = [];
  const errors: string[] = [];
  if (off.status === "fulfilled") hits.push(...off.value);
  else errors.push("Open Food Facts");
  if (usda.status === "fulfilled") hits.push(...usda.value);
  else errors.push("USDA");
  return { hits, errors };
}

export const scaleHit = (h: NutritionHit, grams: number) => {
  const f = grams / 100;
  return {
    kcal: Math.round(h.per100.kcal * f),
    proteinG: +(h.per100.proteinG * f).toFixed(1),
    carbsG: +(h.per100.carbsG * f).toFixed(1),
    fatG: +(h.per100.fatG * f).toFixed(1),
    fiberG: h.per100.fiberG ? +(h.per100.fiberG * f).toFixed(1) : undefined,
    sugarG: h.per100.sugarG ? +(h.per100.sugarG * f).toFixed(1) : undefined,
    sodiumMg: h.per100.sodiumMg ? Math.round(h.per100.sodiumMg * f) : undefined,
  };
};
