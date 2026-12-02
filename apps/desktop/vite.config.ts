/// <reference types="vitest/config" />
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  clearScreen: false,
  server: { port: 1420, strictPort: true },
  test: {
    environment: "jsdom",
    globals: true,
    pool: "threads",
    maxWorkers: 1,
    isolate: false,
    setupFiles: ["./src/test-setup.ts"],
    css: { include: [/tokens.css/] }, // Phase62.test.tsx reads the design tokens as text
  },
});
