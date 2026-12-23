/**
 * Backend for the React UI. It checks requests and forwards them to the Python
 * API. It does not read, score, filter or sort jobs.
 */
import { existsSync } from "node:fs";
import path from "node:path";
import express, { type ErrorRequestHandler, type Request, type Response } from "express";
import type { Health } from "@prioritizer/shared-types";
import * as schema from "./schema.js";

export interface Options {
  apiUrl: string;
  staticDir?: string;
  timeoutMs?: number;
}

export const MAX_UPLOAD = "5mb";
export const MAX_JSON = "1mb";

export function createApp({ apiUrl, staticDir, timeoutMs = 180_000 }: Options) {
  const app = express();
  app.disable("x-powered-by");
  app.use((_req, res, next) => {
    res.setHeader("X-Content-Type-Options", "nosniff");
    res.setHeader("Referrer-Policy", "no-referrer");
    next();
  });

  async function forward(res: Response, target: string, init: RequestInit = {}) {
    let upstream: globalThis.Response;
    let body: Buffer;
    try {
      upstream = await fetch(new URL(target, apiUrl), {
        ...init,
        signal: AbortSignal.timeout(timeoutMs),
      });
      body = Buffer.from(await upstream.arrayBuffer());
    } catch {
      res.status(502).json({ error: "The ranking service is not reachable." });
      return;
    }
    for (const name of ["content-type", "content-disposition"]) {
      const value = upstream.headers.get(name);
      if (value) res.setHeader(name, value);
    }
    res.status(upstream.status).send(body);
  }

  app.get("/api/health", async (_req, res) => {
    let health: Health = { status: "degraded", offline: false, api: "down" };
    try {
      const upstream = await fetch(new URL("/api/health", apiUrl), {
        signal: AbortSignal.timeout(3_000),
      });
      if (upstream.ok) {
        const data = (await upstream.json()) as { offline?: boolean };
        health = { status: "ok", offline: Boolean(data.offline), api: "ok" };
      }
    } catch {
      // reported as down below
    }
    res.status(health.api === "ok" ? 200 : 503).json(health);
  });

  app.get("/api/meta", (_req, res) => forward(res, "/api/meta"));

  const json = express.json({ limit: MAX_JSON });
  for (const [route, rules] of Object.entries(schema.jsonRoutes)) {
    app.post(route, json, (req: Request, res: Response) => {
      const parsed = rules.safeParse(req.body);
      if (!parsed.success) {
        const fields = [...new Set(parsed.error.issues.map((i) => i.path.join(".") || "body"))];
        res.status(422).json({ error: `Invalid request: ${fields.join(", ")}` });
        return;
      }
      return forward(res, route, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(parsed.data),
      });
    });
  }

  const bytes = (limit: string) => express.raw({ type: () => true, limit });

  function forwardBytes(res: Response, target: string, body: unknown) {
    if (!Buffer.isBuffer(body) || body.length === 0) {
      res.status(422).json({ error: "The file is empty." });
      return;
    }
    return forward(res, target, {
      method: "POST",
      headers: { "content-type": "application/octet-stream" },
      body: new Uint8Array(body),
    });
  }

  app.post("/api/resume/parse", bytes(MAX_UPLOAD), (req, res) => {
    const kind = schema.resumeType.safeParse(req.query.type);
    if (!kind.success) {
      res.status(422).json({ error: "That file type isn't supported. Upload a PDF or DOCX." });
      return;
    }
    return forwardBytes(res, `/api/resume/parse?type=${kind.data}`, req.body);
  });

  app.post("/api/tracker/import", bytes(MAX_JSON), (req, res) =>
    forwardBytes(res, "/api/tracker/import", req.body),
  );

  app.use("/api", (_req, res) => {
    res.status(404).json({ error: "Not found." });
  });

  if (staticDir && existsSync(path.join(staticDir, "index.html"))) {
    app.use(express.static(staticDir));
  }

  const onError: ErrorRequestHandler = (err, _req, res, _next) => {
    const status = typeof err?.status === "number" ? err.status : 500;
    const message =
      status === 413
        ? "That file is too large."
        : status < 500
          ? "The request could not be read."
          : "Something went wrong while handling the request.";
    res.status(status).json({ error: message });
  };
  app.use(onError);

  return app;
}
