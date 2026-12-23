import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { createServer, type Server } from "node:http";
import type { AddressInfo } from "node:net";
import { tmpdir } from "node:os";
import path from "node:path";
import request from "supertest";
import { afterAll, beforeAll, beforeEach, describe, expect, it } from "vitest";
import { createApp } from "../src/app.js";

interface Seen {
  method: string;
  url: string;
  body: Buffer;
  type: string | undefined;
}

let upstream: Server;
let apiUrl: string;
let staticDir: string;
let seen: Seen[] = [];

beforeAll(async () => {
  upstream = createServer((req, res) => {
    const chunks: Buffer[] = [];
    req.on("data", (c: Buffer) => chunks.push(c));
    req.on("end", () => {
      seen.push({
        method: req.method ?? "",
        url: req.url ?? "",
        body: Buffer.concat(chunks),
        type: req.headers["content-type"],
      });
      if (req.url === "/api/tracker.csv") {
        res.writeHead(200, {
          "content-type": "text/csv; charset=utf-8",
          "content-disposition": 'attachment; filename="application_tracker.csv"',
        });
        res.end("Job\r\nA\r\n");
        return;
      }
      if (req.url === "/api/profile") {
        res.writeHead(422, { "content-type": "application/json" });
        res.end('{"error":"too short"}');
        return;
      }
      res.writeHead(200, { "content-type": "application/json" });
      res.end('{"offline":true,"status":"ok"}');
    });
  });
  await new Promise<void>((done) => upstream.listen(0, "127.0.0.1", done));
  apiUrl = `http://127.0.0.1:${(upstream.address() as AddressInfo).port}`;
  staticDir = mkdtempSync(path.join(tmpdir(), "bff-static-"));
  writeFileSync(path.join(staticDir, "index.html"), "<h1>built app</h1>");
});

afterAll(() => {
  upstream.close();
  rmSync(staticDir, { recursive: true, force: true });
});

beforeEach(() => {
  seen = [];
});

const app = () => createApp({ apiUrl, staticDir });

describe("health", () => {
  it("reports both processes", async () => {
    const res = await request(app()).get("/api/health");
    expect(res.status).toBe(200);
    expect(res.body).toEqual({ status: "ok", offline: true, api: "ok" });
  });

  it("is degraded when the Python API is down", async () => {
    const res = await request(createApp({ apiUrl: "http://127.0.0.1:1" })).get("/api/health");
    expect(res.status).toBe(503);
    expect(res.body.api).toBe("down");
  });
});

describe("proxy", () => {
  it("forwards a valid rank request unchanged", async () => {
    const body = { resume_text: "python", lanes: ["software"], add_skills: [] };
    const res = await request(app()).post("/api/rank").send(body);
    expect(res.status).toBe(200);
    expect(seen).toHaveLength(1);
    expect(seen[0]?.url).toBe("/api/rank");
    expect(JSON.parse(String(seen[0]?.body))).toEqual(body);
  });

  it("passes upstream status and message through", async () => {
    const res = await request(app()).post("/api/profile").send({ resume_text: "x" });
    expect(res.status).toBe(422);
    expect(res.body).toEqual({ error: "too short" });
  });

  it("passes CSV headers through", async () => {
    const res = await request(app()).post("/api/tracker.csv").send({ rows: [{ Job: "A" }] });
    expect(res.headers["content-type"]).toContain("text/csv");
    expect(res.headers["content-disposition"]).toContain("application_tracker.csv");
    expect(res.text).toBe("Job\r\nA\r\n");
  });

  it("forwards resume bytes and only the file type", async () => {
    const res = await request(app())
      .post("/api/resume/parse?type=pdf&name=private.pdf")
      .set("content-type", "application/pdf")
      .send(Buffer.from("%PDF-1.7 test"));
    expect(res.status).toBe(200);
    expect(seen[0]?.url).toBe("/api/resume/parse?type=pdf");
    expect(seen[0]?.body.toString()).toBe("%PDF-1.7 test");
  });

  it("answers 502 without details when the API is unreachable", async () => {
    const res = await request(createApp({ apiUrl: "http://127.0.0.1:1" })).get("/api/meta");
    expect(res.status).toBe(502);
    expect(res.body).toEqual({ error: "The ranking service is not reachable." });
  });
});

describe("validation", () => {
  it.each([
    ["/api/rank", { resume_text: 5 }],
    ["/api/rank", { resume_text: "x", unknown: true }],
    ["/api/rank/cli", { resume_text: "x", top: 0 }],
    ["/api/tracker/metrics", { rows: "no" }],
  ])("rejects a bad body on %s without calling Python", async (route, body) => {
    const res = await request(app()).post(route).send(body);
    expect(res.status).toBe(422);
    expect(seen).toHaveLength(0);
  });

  it("rejects an unsupported file type", async () => {
    const res = await request(app()).post("/api/resume/parse?type=exe").send("x");
    expect(res.status).toBe(422);
    expect(seen).toHaveLength(0);
  });

  it("rejects an oversized upload", async () => {
    const res = await request(app())
      .post("/api/resume/parse?type=pdf")
      .set("content-type", "application/pdf")
      .send(Buffer.alloc(5 * 1024 * 1024 + 1));
    expect(res.status).toBe(413);
    expect(res.body).toEqual({ error: "That file is too large." });
    expect(seen).toHaveLength(0);
  });

  it("does not leak parser details for broken JSON", async () => {
    const res = await request(app())
      .post("/api/rank")
      .set("content-type", "application/json")
      .send('{"resume_text":');
    expect(res.status).toBe(400);
    expect(res.body).toEqual({ error: "The request could not be read." });
  });
});

describe("static files", () => {
  it("serves the built React app", async () => {
    const res = await request(app()).get("/");
    expect(res.text).toContain("built app");
  });

  it("answers JSON 404 for unknown API paths", async () => {
    const res = await request(app()).get("/api/nothing");
    expect(res.status).toBe(404);
    expect(res.body).toEqual({ error: "Not found." });
  });
});
