import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  build: { outDir: process.env.GAMBIT_BUILD_DIR || "dist" },
  server: { proxy: { "/api": "http://backend:8000" } },
});
