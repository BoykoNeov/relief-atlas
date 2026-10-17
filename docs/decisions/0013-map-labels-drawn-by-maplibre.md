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

- Range names along their main axis, or curved along a centreline (CLAUDE.md). This needs label lines from the pipeline. Done in stage 2.
- Names of peaks other than the selected range's highest point (shown on hover), and of rivers other than the selected one. Done in stage 2.

## Stage 2: range names along their range; every river and peak named (2026-10-07)

### Range names along their range

**The pipeline gives each elongated range a middle line** (`display.line` in `mountains.json`, from `label_line` in `pipeline/features/display.py`):
- The line is the longest path through the outline's medial axis: the edges of a Voronoi diagram of points along the outline's edge that lie inside it.
- Before that, the outline is closed by about half its width, which fills inlets and fjords, and simplified. Otherwise side branches into every bay pull the path off the range's spine. Only the largest piece of the outline is used.
- The path is trimmed at each end by 8% plus half the width, where it runs into corners. Wiggles smaller than half the width are dropped, and the rest is smoothed by a moving average reaching about two half-widths, applied twice. A sharp bend is rounded by less than the range's width, so the line stays inside the range. An earlier corner-rounding step cut the Andes' bends by hundreds of kilometres and was replaced.
- Lines keep at most 20 points (Asia's longest). They add 6 to 11% to each map's `mountains.json` (Asia 1.73 to 1.90 MB).

**No line is given:**
- for a compact range: line length squared over area under 2, about an outline twice as long as wide;
- for unnamed filler polygons;
- for GMBA's groupings of separate pieces (archipelagos, "(sub)-continents", named support polygons), and for any outline whose largest piece holds less than half its area: a line would follow one piece only;
- where the line's middle falls outside the outline, or less than 80% of the line lies inside it. Valleys and plateaus a range encloses count as inside, so the Andes' name may cross the Altiplano.

**Results:** of the ranges with a name on the map, 16 of 51 have a line in the Atlas region, 170 of 662 in Africa, 600 of 1,769 in Asia, 311 of 1,814 in Europe and 168 of 518 in South America. Checked by eye on the Atlas region's levels, Central Asia's, Europe's and South America's: the Himalaya, Andes, Urals, Carpathians, Scandinavian Mountains, Apennines, Caucasus, Tian Shan, Karakoram and the High and Tell Atlas parts follow their range. The Pamirs, Hindu Kush, Anti-Atlas and Saharan Atlas keep a flat name (too compact, or in scattered pieces). Rebuilding the five maps changed nothing in `mountains.json` but the new field.

**How the app uses the line.** A range's name follows its line only when the name fits along it at the map tiles' zoom. MapLibre lays names out on whole-zoom tiles: at zoom 5.5, on tiles of zoom 5, where the line is about 1.4 times shorter than on screen. The name's width is measured in the font MapLibre draws it in, loaded a second time for the page's own canvas. Otherwise the name stays flat at its label point, as before. Most sub-range names fit their range from about one or two zoom levels past the view that frames them.

**Only the middle stretch is sent.** The app sends MapLibre the line's middle stretch, 1.15 times the name's width, in a source whose tiles hold their neighbours' edges up to one tile wide (`buffer` 512). A test on 2026-10-07 found why: given whole lines, MapLibre named the Himalaya four times at zoom 5.5 and the Andes twice, because each tile placed a name at the middle of its own piece of the line. With the stretch, every tile sees the same short line and finds the same middle, and only the tile that middle falls in names it. Each name was then shown once, on the globe and on the flat map.

**A crowded curved name falls back to a flat one.** A name along a line cannot move a line down or up, so MapLibre hides it where another name already is. Once the map is still, each curved name sent for a range in view and not drawn is drawn flat instead, where it may move as flat names do, until the tile zoom changes or another map is shown (the Urals and the Caucasus have the same IDs on two maps). The selected name is checked too: it may overlap other names, but MapLibre still refuses a line that bends too sharply under it. In Central Tian Shan, one zoom in from its framed view, Kakshaal Too was crowded out as a curved name and is now named flat.

**Order.** Curved names are placed before flat ones (their own layer), so a small curved range can take a spot a larger flat range wanted. That larger range's name then moves a line down or up, or hides. MapLibre's layers cannot share one order. The selected range's name follows its line in the same way.

### Every river and peak named

- **Rivers:** each river's name runs along a simplified copy of its line, as the selected river's does, in class w3 (11 px). Names start one zoom level after the river is drawn (`RIVER_NAME_LAG`), the most important (lowest scale rank) first, and repeat every 350 px. A river's name is clickable, like the other names, and hides its tooltip.
- **Peaks:** each named peak shows its name beside its triangle, with its height on a second, smaller line (class r3, 11 px italic). Names start one zoom level after the triangle (`PEAK_NAME_LAG`), earliest zoom first, then highest. They come last of all names and hide wherever another name is. A peak's name is not clickable, since the panel shows no single peak. A triangle without a name still shows its name on hover. The selected river and the selected range's highest point keep their own, larger names.
- **Font:** the font now has to cover every peak and river name. Missing are 124 Chinese and 33 Arabic characters, and one full-width bracket in a source's name for a Malaysian peak ("Gunung Chondong （Ulu Kinta)"). The browser's fonts draw them. `tests/test_fonts.py` allows those three kinds and fails on any other missing character.

**Checked** in the dev server (headless Chrome, 1600 × 950) on 27 views:
- the four opening views;
- Central Asia, with the Himalaya selected;
- Europe's and South America's top groups;
- zoomed views of the Atlas, the Alps, the Andes, the Caucasus and central Europe;
- the five busiest sub-range levels (Central Tian Shan, the Eastern Rift, Western Anatolia, the Sierras Pampeanas, the Southern Scandes) and the Carpathians, framed and one zoom in;
- Terskey Ala-too and Trans-Ili Alatau selected (ranges with no sub-ranges): each selected name follows its range.

A script counted, in each view, the curved names sent for a range in view and not drawn: one (Kakshaal Too, above) before the fallback; none in any of the 27 views on the final code, which ran with no errors and settled in every view. The opening views show the same range names as before; river and peak names are added where there is room. Asia's opening view took 11.8 to 19 s to settle in headless Chrome (software drawing, runs vary) against 10.2 s in the one run before the change; loading time and how smoothly the map pans were not measured properly.

The selected plain, plateau or desert's name now carries a `sort` value; without it MapLibre warned on every pick (2026-10-17).
