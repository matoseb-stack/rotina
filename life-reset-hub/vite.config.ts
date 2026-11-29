import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { devApi } from "./server/devApi.ts";

const here = path.dirname(fileURLToPath(import.meta.url));

export default defineConfig(({ mode }) => {
  // Carrega também as variáveis sem prefixo VITE_ (ANTHROPIC_API_KEY etc.) para a API local.
  const env = loadEnv(mode, here, "");
  for (const [k, v] of Object.entries(env)) if (process.env[k] === undefined) process.env[k] = v;

  return {
    base: env.BASE_PATH || "/",
    plugins: [react(), tailwindcss(), devApi()],
    resolve: { alias: { "@": path.resolve(here, "src") } },
  };
});
