// Função serverless (Vercel): POST /api/analyze-food
import { handleAnalyzeFood, preflight } from "../server/handlers";

export const config = { maxDuration: 60 };
export const POST = (request: Request) => handleAnalyzeFood(request);
export const OPTIONS = () => preflight();
