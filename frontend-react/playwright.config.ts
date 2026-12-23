import { existsSync } from "node:fs";
import path from "node:path";
import { defineConfig } from "@playwright/test";

const root = path.resolve(import.meta.dirname, "..");
const venv = path.join(root, ".venv/bin/python");
export const python = process.env.PYTHON ?? (existsSync(venv) ? venv : "python");

const env = { PRIORITIZER_FEED: "snapshot", HF_HUB_OFFLINE: "1" };

// Runs the built app: `npm run build` first.
export default defineConfig({
  testDir: "./e2e",
  timeout: 240_000,
  expect: { timeout: 90_000 },
  workers: 1,
  use: { baseURL: "http://127.0.0.1:4100" },
  webServer: [
    {
      command: `"${python}" -m api.main`,
      cwd: root,
      env,
      url: "http://127.0.0.1:4101/api/health",
      timeout: 120_000,
    },
    {
      command: "node services/bff/dist/server.js",
      cwd: root,
      url: "http://127.0.0.1:4100/api/health",
      timeout: 60_000,
    },
  ],
});
