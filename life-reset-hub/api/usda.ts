// Função serverless (Vercel): GET /api/usda?q=termo
import { handleUsdaSearch, preflight } from "../server/handlers";

export const GET = (request: Request) => handleUsdaSearch(request);
export const OPTIONS = () => preflight();
