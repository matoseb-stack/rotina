// Função serverless (Vercel): GET /api/health
import { handleHealth } from "../server/handlers";

export const GET = () => handleHealth();
