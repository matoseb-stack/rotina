import type { Plugin } from "vite";
import type { IncomingMessage, ServerResponse } from "node:http";

/** Expõe as rotas /api/* durante o `npm run dev`, usando os mesmos handlers da Vercel. */
export function devApi(): Plugin {
  const mount = (middlewares: { use: (fn: (req: IncomingMessage, res: ServerResponse, next: () => void) => void) => void }, load: () => Promise<typeof import("./handlers")>) => {
    middlewares.use(async (req, res, next) => {
      const path = (req.url ?? "").split("?")[0].replace(/^.*?\/api\//, "/api/");
      const routes: Record<string, keyof typeof import("./handlers")> = {
        "/api/analyze-food": "handleAnalyzeFood",
        "/api/usda": "handleUsdaSearch",
        "/api/health": "handleHealth",
      };
      const name = routes[path];
      if (!name || !(req.url ?? "").includes("/api/")) return next();
      try {
        const mod = await load();
        const chunks: Buffer[] = [];
        for await (const c of req) chunks.push(c as Buffer);
        const body = chunks.length ? Buffer.concat(chunks) : undefined;
        const request = new Request(`http://localhost${req.url}`, {
          method: req.method,
          headers: req.headers as Record<string, string>,
          body: req.method === "GET" || req.method === "HEAD" ? undefined : body,
        });
        const handler = mod[name] as (r: Request) => Promise<Response>;
        const response = await handler(request);
        res.statusCode = response.status;
        response.headers.forEach((v, k) => res.setHeader(k, v));
        res.end(Buffer.from(await response.arrayBuffer()));
      } catch (e) {
        res.statusCode = 500;
        res.end(JSON.stringify({ error: e instanceof Error ? e.message : "Erro no servidor local." }));
      }
    });
  };

  return {
    name: "life-reset-hub-dev-api",
    configureServer(server) {
      mount(server.middlewares, () => server.ssrLoadModule("/server/handlers.ts") as Promise<typeof import("./handlers")>);
    },
  };
}
