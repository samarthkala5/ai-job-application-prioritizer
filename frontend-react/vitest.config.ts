import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    environment: "jsdom",
    include: ["test/**/*.test.{ts,tsx}"],
    // Testing Library removes rendered trees between tests when globals are on.
    globals: true,
  },
});
