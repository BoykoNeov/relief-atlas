# 0013 — Map labels drawn by MapLibre, from EB Garamond font files

- Status: accepted
- Date: 2026-10-07

## Context

The names on the map (ranges, plains, plateaus and deserts, the selected river, the selected range's highest point) were HTML elements laid over the map. The app kept them apart itself (`declutter`, ADR 0010 stage 5), only when the map stopped moving. MapLibre's own text needs the font in a form it can draw. CLAUDE.md planned to convert EB Garamond into glyph files (SDF `.pbf`, one file per 256 characters per font) in the pipeline. That step was never built.

MapLibre 6.11, the version the app uses, can draw text from font files the style names (`font-faces`). It reads the font in the browser and draws each letter itself. No glyph files and no glyph server are needed. A test page (2026-10-07) showed text with no `glyphs` URL and no errors. It also showed three weights drawn distinctly, and letter spacing, capitals and halo as the CSS had them. Chinese and Arabic, which EB Garamond lacks, fell back to the browser's fonts. MapLibre gives a font file no weight of its own, so a variable font (Google Fonts' EB Garamond) draws at its default weight only.

## Decision

1. **Font files, not glyph files.** The style declares three static files from the upstream EB Garamond release (octaviopardo/EBGaramond12, pinned to commit 106a4a6): Medium (500), SemiBold (600) and Medium Italic (500 italic). They are recorded in `pipeline/sources/manifest.yaml`. `pipeline/build/fonts.py` copies them, checked against the manifest, into `data/out/fonts` with the licence text (`OFL.txt`). The app serves them from there, and `vite build` copies them into `dist`. Rejected: building `.pbf` glyph files (more pipeline code for the same result); one variable font (draws one weight only).
2. **Every name is a MapLibre symbol layer.** Each keeps its CLAUDE.md label class:
   - background regions (r1: the Sahara);
   - plains, plateaus and deserts (r2, r3, w3);
   - range names (r2);
   - the selected range, plain, plateau or desert (selected);
   - the selected range's highest point (r3, a little larger);
   - the selected river (w3, a little larger).

   The HTML labels and `declutter` are gone.
3. **The same priorities, kept by MapLibre's collision handling.** MapLibre places the topmost layer first and, within a layer, the lowest `symbol-sort-key` first.
   - Order: the selected river, then the highest point, then the selected feature's own name, then range names (largest range first), then terrain names (earliest zoom, then sitelinks).
   - A crowded name tries one line down, then one line up, else hides (`text-variable-anchor-offset`, one em from the text's edge, no padding). A smaller shift (0.6 or 0.8 em) or a 2 px padding hid Cyprus on Asia's opening view, where it sits 47 px left of Western Asia's name.
   - Background regions and peak triangles block nothing.
   - The selected feature's names are always shown.
4. **The selected river's name runs along its line.** Natural Earth's lines bend too often over the length of a name: on the Amu Darya, MapLibre placed no name at any bend limit up to 90°. At 180° the letters jumped apart. So the name has its own source holding the selected river's line, simplified by MapLibre at each zoom (`tolerance` 10 px). The name follows the river's general course, repeated every 250 px. The drawn line is unchanged.
5. **Clicks.** One click handler tries, in this order:
   - names, in a box 8 px around the pointer, so small names stay easy to hit (a feature without an outline is clicked by its name);
   - then rivers, then ranges, then terrain outlines, as before.

## Results

Checked in the dev server (headless Chrome, 1600 × 950) against screenshots taken before the change:
- **Opening views:** Africa's, Asia's and Europe's show the same names in the same places. On Asia's, Cyprus sits a line below Western Asia; on Africa's, Socotra shows and the Danakil Desert is hidden (ADR 0010 stage 5). Europe's Franz Josef Land now wraps onto two lines.
- **South America's opening view differs a little:**
  - the Sechura Desert, crowded out before, now shows;
  - the Llanos sits beside the Darién highlands rather than below them;
  - Guiana Highlands and Falkland Islands wrap onto two lines.
- **Selections:**
  - Central Asia drilled into, its highest point (Mount Everest 8,849 m) named.
  - Batura Muztagh, a range with no sub-ranges, selected by its name on the map: its name is drawn in the selected style only, and its highest point (Batura Sar 7,795 m) is named.
  - The Amu Darya selected, named twice along its course.
  - Rharb, a plain with no outline, selected, in the selected style.
- **Clicks:** real mouse clicks select a point-only plain by its name (Turgay Plateau), one 6 px below its name (Golodnaya Steppe), and a range moved a line down (Cyprus); a click 30 px from any name selects nothing.
- **Console:** no font or glyph warnings.
- **Font coverage:** of the 213 characters in names the map can draw on the four maps, 15 are not in the font. They are in three Chinese and one Arabic name of a range's highest point, and are drawn with the browser's fonts. `tests/test_fonts.py` checks the weights and fails on any other missing character.

Changes from the HTML labels:
- **Crowding is resolved while the map moves,** not only when it stops. Names fade in and out as they meet; there is no jump when the map settles.
- **The highest point's name has a halo,** not a pale box behind it.
- **The selected river's name** follows its course instead of sitting at one point.
- **Speed:** loading time was not measured.
- **Tooltips:** the HTML names kept the mouse off the map, so no river or outline tooltip showed over them. A name now hides those tooltips itself; just off the name they show as before.
- **Keyboard:** the names were buttons, reachable with the Tab key. Map names are not; the same features stay in the side list.

## Not done

- Range names along their main axis, or curved along a centreline (CLAUDE.md). This needs label lines from the pipeline.
- Names of peaks other than the selected range's highest point (shown on hover), and of rivers other than the selected one.
