import path from "node:path";
import { fileURLToPath } from "node:url";
import { createApp } from "./app.js";

const here = path.dirname(fileURLToPath(import.meta.url));
const host = process.env.HOST ?? "127.0.0.1";
const port = Number(process.env.PORT ?? 4100);

createApp({
  apiUrl: process.env.API_URL ?? "http://127.0.0.1:4101",
  staticDir: process.env.STATIC_DIR ?? path.resolve(here, "../../../frontend-react/dist"),
}).listen(port, host, (error?: Error) => {
  if (error) throw error;
  console.log(`Web UI and BFF on http://${host}:${port}`);
});
