import path from "node:path";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "src"),
    },
  },
  server: {
    port: 5173,
    host: "127.0.0.1",
  },
  test: {
    // Let jsdom provide its in-memory Storage instead of Node 26's global.
    execArgv: Number(process.versions.node.split(".")[0]) >= 26 ? ["--no-experimental-webstorage"] : [],
  },
});
