import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  // Pipeline outputs are served as-is: data/out/<region>/... -> /<region>/...
  // In dev there are no copies, so the app never shows stale data. `vite build` copies them into
  // dist/, so rebuild after re-running the pipeline.
  publicDir: "../data/out",
  server: { port: 5178, strictPort: true },
  // In dev, serve MapLibre unbundled so it finds its worker file next to its own module.
  // The production build passes the worker URL explicitly (src/MapView.tsx).
  optimizeDeps: { exclude: ["maplibre-gl"] },
  worker: { format: "es" },
});
