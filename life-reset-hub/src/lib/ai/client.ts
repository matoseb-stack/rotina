import type { FoodAnalysis } from "./foodSchema";
import type { ImageMediaType } from "./analyzeCore";
import { useSettings } from "@/store/settings";

/** Redimensiona e comprime a foto no navegador (lado maior ≤ 1568 px, JPEG) antes de enviar. */
export async function prepareImage(file: File, maxSide = 1568): Promise<{ base64: string; mediaType: ImageMediaType; dataUrl: string }> {
  const bitmap = await createImageBitmap(file).catch(() => null);
  if (!bitmap) {
    const dataUrl = await new Promise<string>((res, rej) => {
      const fr = new FileReader();
      fr.onload = () => res(fr.result as string);
      fr.onerror = () => rej(new Error("Não foi possível ler a imagem."));
      fr.readAsDataURL(file);
    });
    const mediaType = (file.type || "image/jpeg") as ImageMediaType;
    return { base64: dataUrl.split(",")[1], mediaType, dataUrl };
  }
  const scale = Math.min(1, maxSide / Math.max(bitmap.width, bitmap.height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(bitmap.width * scale);
  canvas.height = Math.round(bitmap.height * scale);
  canvas.getContext("2d")!.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  const dataUrl = canvas.toDataURL("image/jpeg", 0.85);
  return { base64: dataUrl.split(",")[1], mediaType: "image/jpeg", dataUrl };
}

/**
 * Analisa a foto com IA.
 * 1) Se o usuário configurou a própria chave da Anthropic, chama a API direto do navegador.
 * 2) Caso contrário, usa a rota do servidor /api/analyze-food (chave segura no servidor).
 */
export async function analyzeFoodPhoto(image: { base64: string; mediaType: ImageMediaType }, note?: string): Promise<FoodAnalysis> {
  const { anthropicKey, apiBase } = useSettings.getState();

  if (anthropicKey) {
    const [{ default: Anthropic }, { analyzeFoodWithClaude }] = await Promise.all([
      import("@anthropic-ai/sdk"),
      import("./analyzeCore"),
    ]);
    const client = new Anthropic({ apiKey: anthropicKey, dangerouslyAllowBrowser: true });
    return analyzeFoodWithClaude(client, { imageBase64: image.base64, mediaType: image.mediaType, note });
  }

  let r: Response;
  try {
    r = await fetch(`${apiBase}/api/analyze-food`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ imageBase64: image.base64, mediaType: image.mediaType, note }),
    });
  } catch {
    throw new Error("Servidor de IA não encontrado. Configure a API (veja Configurações → Inteligência Artificial).");
  }
  const isJson = r.headers.get("content-type")?.includes("json");
  if (!isJson) throw new Error("Servidor de IA não encontrado neste endereço. Configure a URL da API ou sua chave em Configurações.");
  const data = (await r.json()) as { analysis?: FoodAnalysis; error?: string; code?: string };
  if (!r.ok || !data.analysis) {
    if (data.code === "missing_key") throw new Error("O servidor está sem ANTHROPIC_API_KEY. Configure a chave no servidor ou em Configurações.");
    throw new Error(data.error || `Falha na análise (${r.status}).`);
  }
  return data.analysis;
}
