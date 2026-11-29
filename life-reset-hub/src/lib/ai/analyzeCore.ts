import Anthropic from "@anthropic-ai/sdk";
import { betaZodOutputFormat } from "@anthropic-ai/sdk/helpers/beta/zod";
import { FOOD_SYSTEM_PROMPT, FoodAnalysisSchema, type FoodAnalysis } from "./foodSchema";

export const DEFAULT_MODEL = "claude-opus-5-5";

export type ImageMediaType = "image/jpeg" | "image/png" | "image/webp" | "image/gif";

export interface AnalyzeInput {
  imageBase64: string;
  mediaType: ImageMediaType;
  /** Descrição opcional do usuário ("metade do prato", "sem açúcar"…). */
  note?: string;
}

export class FoodAnalysisError extends Error {
  constructor(message: string, readonly status = 500) {
    super(message);
  }
}

/**
 * Envia a foto ao Claude e devolve a estimativa estruturada.
 * Usado pela rota /api/analyze-food (servidor) e pelo modo "traga sua chave" (navegador).
 */
export async function analyzeFoodWithClaude(client: Anthropic, input: AnalyzeInput, model = DEFAULT_MODEL): Promise<FoodAnalysis> {
  const userText = input.note?.trim()
    ? `Analise esta refeição. Observação do usuário: ${input.note.trim()}`
    : "Analise esta refeição.";

  try {
    const response = await client.beta.messages.parse({
      model,
      max_tokens: 16000,
      // Se o modelo principal recusar a solicitação, a API tenta automaticamente um modelo alternativo.
      betas: ["server-side-fallback-2026-07-01"],
      fallbacks: "default",
      output_config: { effort: "medium", format: betaZodOutputFormat(FoodAnalysisSchema) },
      system: FOOD_SYSTEM_PROMPT,
      messages: [
        {
          role: "user",
          content: [
            { type: "image", source: { type: "base64", media_type: input.mediaType, data: input.imageBase64 } },
            { type: "text", text: userText },
          ],
        },
      ],
    });

    if (response.stop_reason === "refusal") {
      throw new FoodAnalysisError("A IA não conseguiu analisar esta imagem. Tente outra foto.", 422);
    }
    if (response.stop_reason === "max_tokens" || !response.parsed_output) {
      throw new FoodAnalysisError("A resposta da IA veio incompleta. Tente novamente.", 502);
    }
    return response.parsed_output;
  } catch (err) {
    if (err instanceof FoodAnalysisError) throw err;
    if (err instanceof Anthropic.AuthenticationError) throw new FoodAnalysisError("Chave da API da Anthropic inválida.", 401);
    if (err instanceof Anthropic.RateLimitError) throw new FoodAnalysisError("Limite de uso da IA atingido. Aguarde um pouco.", 429);
    if (err instanceof Anthropic.BadRequestError) throw new FoodAnalysisError(`Requisição inválida: ${err.message}`, 400);
    if (err instanceof Anthropic.APIConnectionError) throw new FoodAnalysisError("Sem conexão com a API da Anthropic.", 503);
    if (err instanceof Anthropic.APIError) throw new FoodAnalysisError(`Erro da API (${err.status ?? "?"}): ${err.message}`, 502);
    throw new FoodAnalysisError(err instanceof Error ? err.message : "Erro desconhecido.");
  }
}
