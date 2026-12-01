import { cpSync } from "node:fs";
import { basename, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";
import { REGIONS } from "./src/region.ts";
import { appVersion } from "./version.ts";

const OUT = fileURLToPath(new URL("../data/out", import.meta.url));

/** `vite build` copies only the shown regions' outputs into dist/ (the Atlas's stay out), without
 *  peaks.json: the app loads the slim peaks_map.json (ADR 0010). It also copies the map's label font
 *  (data/out/fonts, from pipeline/build/fonts.py; ADR 0013): without it the map's names would fall
 *  back to a system font, with no error. */
function copyRegion(): Plugin {
  let outDir = "";
  return {
    name: "copy-region",
    apply: "build",
    configResolved(config) {
      outDir = resolve(config.root, config.build.outDir);
    },
    writeBundle() {
      for (const { id } of REGIONS)
        cpSync(resolve(OUT, id), resolve(outDir, id), { recursive: true, filter: (src) => basename(src) !== "peaks.json" });
      cpSync(resolve(OUT, "fonts"), resolve(outDir, "fonts"), { recursive: true });
    },
  };
}

export default defineConfig({
  plugins: [react(), copyRegion()],
  // Read once at start: the dev server shows a new version only after a restart.
  define: { __APP_VERSION__: JSON.stringify(appVersion()) },
  // Pipeline outputs are served as-is: data/out/<region>/... -> /<region>/...
  // In dev there are no copies, so the app never shows stale data. `vite build` copies the shown
  // regions' into dist/, so rebuild after re-running the pipeline.
  publicDir: OUT,
  build: { copyPublicDir: false },
  server: { port: 5178, strictPort: true },
  // In dev, serve MapLibre unbundled so it finds its worker file next to its own module.
  // The production build passes the worker URL explicitly (src/MapView.tsx).
  optimizeDeps: { exclude: ["maplibre-gl"] },
  worker: { format: "es" },
});
