/// <reference types="vitest/config" />
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig(({ command, mode }) => ({
  define:
    command === "serve" && mode === "preview"
      ? {
          "import.meta.env.VITE_AUTH_ISSUER": JSON.stringify("http://mock.idp"),
          "import.meta.env.VITE_AUTH_CLIENT_ID": JSON.stringify("nexgauge-preview"),
          "import.meta.env.VITE_API_BASE_URL": JSON.stringify("http://127.0.0.1:8000"),
        }
      : {},
  plugins: [react()],
  clearScreen: false,
  server: { host: "127.0.0.1", port: 1420, strictPort: true },
  test: {
    environment: "jsdom",
    globals: true,
    pool: "threads",
    maxWorkers: 1,
    isolate: false,
    setupFiles: ["./src/test-setup.ts"],
    css: { include: [/tokens.css/] }, // Phase62.test.tsx reads the design tokens as text
  },
}));
