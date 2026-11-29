/**
 * Handlers HTTP no padrão Web (Request → Response), usados:
 *  - em produção pelas funções serverless da Vercel (pasta /api);
 *  - em desenvolvimento pelo plugin do Vite (server/devApi.ts).
 */
import Anthropic from "@anthropic-ai/sdk";
import { analyzeFoodWithClaude, DEFAULT_MODEL, FoodAnalysisError, type ImageMediaType } from "../src/lib/ai/analyzeCore";

const MEDIA_TYPES: ImageMediaType[] = ["image/jpeg", "image/png", "image/webp", "image/gif"];
const MAX_BASE64 = 7_000_000; // ~5 MB de imagem

const CORS: Record<string, string> = {
  "Access-Control-Allow-Origin": process.env.CORS_ORIGIN || "*",
  "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type",
};

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json", ...CORS } });

export const preflight = () => new Response(null, { status: 204, headers: CORS });

export async function handleAnalyzeFood(request: Request): Promise<Response> {
  if (request.method === "OPTIONS") return preflight();
  if (request.method !== "POST") return json({ error: "Use POST." }, 405);
  if (!process.env.ANTHROPIC_API_KEY) {
    return json({ error: "ANTHROPIC_API_KEY não configurada no servidor.", code: "missing_key" }, 501);
  }

  let body: { imageBase64?: string; mediaType?: string; note?: string };
  try {
    body = await request.json();
  } catch {
    return json({ error: "JSON inválido." }, 400);
  }
  const { imageBase64, mediaType, note } = body;
  if (!imageBase64 || typeof imageBase64 !== "string") return json({ error: "Envie imageBase64." }, 400);
  if (imageBase64.length > MAX_BASE64) return json({ error: "Imagem muito grande (máx. ~5 MB)." }, 413);
  if (!mediaType || !MEDIA_TYPES.includes(mediaType as ImageMediaType)) return json({ error: "Formato de imagem não suportado." }, 400);

  try {
    const client = new Anthropic(); // lê ANTHROPIC_API_KEY do ambiente
    const analysis = await analyzeFoodWithClaude(
      client,
      { imageBase64, mediaType: mediaType as ImageMediaType, note: typeof note === "string" ? note.slice(0, 500) : undefined },
      process.env.CLAUDE_MODEL || DEFAULT_MODEL,
    );
    return json({ analysis });
  } catch (err) {
    const status = err instanceof FoodAnalysisError ? err.status : 500;
    return json({ error: err instanceof Error ? err.message : "Erro inesperado." }, status);
  }
}

/** Proxy da USDA FoodData Central (mantém a chave no servidor). GET ?q=termo */
export async function handleUsdaSearch(request: Request): Promise<Response> {
  if (request.method === "OPTIONS") return preflight();
  const q = new URL(request.url).searchParams.get("q")?.trim();
  if (!q) return json({ error: "Informe ?q=" }, 400);
  const key = process.env.USDA_API_KEY || "DEMO_KEY";
  const url = `https://api.nal.usda.gov/fdc/v1/foods/search?api_key=${encodeURIComponent(key)}&pageSize=12&query=${encodeURIComponent(q)}`;
  try {
    const r = await fetch(url);
    const data = await r.json();
    return json(data, r.status);
  } catch {
    return json({ error: "Falha ao consultar a USDA." }, 502);
  }
}

export async function handleHealth(): Promise<Response> {
  return json({ ok: true, ai: Boolean(process.env.ANTHROPIC_API_KEY), usda: Boolean(process.env.USDA_API_KEY) });
}
