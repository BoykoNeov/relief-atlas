import { cpSync } from "node:fs";
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";
import { REGION } from "./src/region.ts";

const OUT = fileURLToPath(new URL("../data/out", import.meta.url));

/** `vite build` copies only the shown region's outputs into dist/ (the Atlas's stay out). */
function copyRegion(): Plugin {
  let outDir = "";
  return {
    name: "copy-region",
    apply: "build",
    configResolved(config) {
      outDir = resolve(config.root, config.build.outDir);
    },
    writeBundle() {
      cpSync(resolve(OUT, REGION), resolve(outDir, REGION), { recursive: true });
    },
  };
}

export default defineConfig({
  plugins: [react(), copyRegion()],
  // Pipeline outputs are served as-is: data/out/<region>/... -> /<region>/...
  // In dev there are no copies, so the app never shows stale data. `vite build` copies the shown
  // region's into dist/, so rebuild after re-running the pipeline.
  publicDir: OUT,
  build: { copyPublicDir: false },
  server: { port: 5178, strictPort: true },
  // In dev, serve MapLibre unbundled so it finds its worker file next to its own module.
  // The production build passes the worker URL explicitly (src/MapView.tsx).
  optimizeDeps: { exclude: ["maplibre-gl"] },
  worker: { format: "es" },
});
