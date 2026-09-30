# CLAUDE.md — Relief Atlas

Educational app for exploring and learning **physical geography**: mountain systems and their sub-ranges, rivers and river systems, plateaus, basins, deserts. The niche: existing quiz apps (Seterra, JetPunk, Sporcle) focus on countries and cover physical features shallowly. We go deep and hierarchical, on a beautiful natural-color relief map.

Design reference: the canvas mockup at https://claude.ai/artifact/RAYho7gGts8gkoHkZfkNdT (screens: Explore Africa, Explore Atlas Mountains, and a phone quiz screen that is now obsolete — the app is desktop-only). Visual inspiration: Raven Maps' Africa wall map (land-cover colors + shaded relief). **Never trace or use Raven's map as data — it is copyrighted.** Use it only as a style reference.

## Product pillars

1. **Hierarchical drill-down.** Continent → mountain system → range → sub-range, with a breadcrumb. Same for river systems (main stem → tributaries).
2. **Natural-color relief map.** Land colored by what covers it (forest, savanna, grassland, shrubland, desert), shaded by elevation. This look is core to the product, not decoration.
3. **Learning, not trivia.** Quiz modes backed by spaced repetition. Difficulty tiers come from an importance score.
4. **Real, attributable data.** Every feature traces back to an open source with an ID. No invented facts.

## MVP scope (first milestone)

- One region end to end: **North-west Africa / Atlas Mountains** (already prototyped), then all of Africa at continent level. Then Asia, on its own map beside Africa (ADR 0010), then Europe (ADR 0011).
- Explore mode: map + side panel, click a feature, see its facts, sub-features and breadcrumb.
- Quiz mode: "Click the X" on unlabeled outlines, "Name the highlighted feature". Progress per set.
- **Desktop web browsers only.** No phone or tablet layouts, no touch-specific design. Native apps are not planned.
- **Private, single-user app.** Only the owner uses it; it is not published or distributed. This is what allows HydroSHEDS v1 for river gap-filling (see ADR 0006). Making the app public requires re-checking `docs/licensing.md` first.

Out of scope: phone and tablet support. Out of scope for MVP: accounts/sync, 3D terrain, teacher mode, offline, languages other than English (but keep multilingual names in the data model from day one).

## Tech stack

- **Data pipeline:** Python 3.12 with `rasterio`, `geopandas`, `shapely`, `pyproj`, `Pillow`; GDAL CLI; `tippecanoe` for vector tiles; `pmtiles` CLI.
  Environment: `uv sync` (Python 3.12 pinned in `pyproject.toml`; the `rasterio`/`pyogrio` wheels bundle GDAL, so the GDAL CLI is optional). Fetch sources with `uv run python pipeline/sources/fetch.py`.
  Regions are defined once in `pipeline/regions.yaml`: `africa` (one map, built in stages; ADR 0009), `asia` (one map, built in stages; ADR 0010: Siberia included, New Guinea left for Oceania, its extent crosses the 180th meridian, which a bbox with west > east expresses and `pipeline/config.py` handles), `europe` (one map, built in stages; ADR 0011: European Russia, East Thrace (also on the Asia map), Iceland, the Azores and the Arctic islands; the Urals and Caucasus whole, as on the Asia map; Cyprus left to Asia) and `atlas` (north-west Africa, no longer shown by the app; the region the tests run on, and some tests read its outputs in `data/out/atlas`, so keep them). Every command below takes any of them. For `africa`, `asia` and `europe`, run `uv run python -m pipeline.features.focus <region>` first (the continent's land from Natural Earth countries, Russia's Asian provinces for Asia, its other provinces and Turkey's Thracian ones for Europe, with far-off overseas pieces cut off, plus the islands, used to choose rivers and terrain, and the pale land around it on the map). Build a region's mountain data with `uv run python -m pipeline.features.gmba africa` (writes `data/out/<region>/mountains.json` + `.geojson`). Internal IDs live in `pipeline/features/feature_ids.csv`, which is committed and append-only. Peaks and each range's highest point: `uv run python -m pipeline.features.peaks africa` after the GMBA step (writes `data/out/<region>/peaks.json`, the full records, and `peaks_map.json`, the slim file the app loads, ADR 0010; hand-checked fixes in `pipeline/features/peak_overrides.yaml`: duplicates merged (`same_peak`) or dropped (`not_a_peak`), wrong links between sources cut (`not_same_peak`; the record cut off gets a new ID, filed under `geonames_apart` or `wikidata_apart`), a peak drawn at another of its records (`draw_at`); a peak without an English label shows a label in the Latin script before one in another script; ADR 0007, ADR 0011 stage 3). Rivers: `uv run python -m pipeline.features.rivers africa [--preview DIR]` (writes `data/out/<region>/rivers.json` + `.geojson`; Natural Earth lines, with reviewed fixes of their Wikidata links and canals dropped in `pipeline/features/river_overrides.yaml`, plus the reviewed HydroRIVERS gap-fill list `pipeline/features/river_gapfill.yaml`, where only entries marked `checked` are drawn, each applies to the region whose land its mouth lies on (ADR 0011), and `--preview` draws check images; facts from the Wikidata snapshots `wikidata_rivers_africa`, `wikidata_rivers_asia`, `wikidata_rivers_europe` and `wikidata_rivers` (Atlas), so delete that continent's `data/raw/wikidata/<region>/rivers.json` (and `data/raw/wikidata/rivers.json` for a river in the Atlas's extent) and re-fetch after adding a river; a region's `hydrorivers` names one HydroRIVERS file or a list, Asia four; ADR 0006, ADR 0010). Plains, plateaus, deserts: `uv run python -m pipeline.features.terrain africa` (writes `data/out/<region>/terrain.json` + `.geojson`; Natural Earth outlines (its regions layer, and its playas layer for salt lakes and pans; in the Atlas region only Saharan features and four salt lakes), everything else a named point from the Wikidata snapshots `wikidata_terrain_africa`, `wikidata_terrain_asia`, `wikidata_terrain_europe` and `wikidata_terrain` (Atlas); reviewed fixes in `pipeline/features/terrain_overrides.yaml`; ADR 0008; run after the GMBA step: plateaus that GMBA also outlines as ranges are linked to them, ADR 0009). Basemap tiles: `uv run python -m pipeline.raster.basemap africa [--preview DIR]` (writes `data/out/<region>/basemap.pmtiles`; recipe in `pipeline/raster/basemap.yaml`). Tests: `uv run pytest`. App: `npm install --prefix app` once, then `npm run dev --prefix app` (http://localhost:5178/, serves `data/out` directly; `npm run build` copies it into `app/dist`, so rebuild after re-running the pipeline). The app shows Africa, Asia and Europe, with a switch at the top of the left panel (`app/src/region.ts`), and the build copies only their outputs.
- **Tiles:** PMTiles files (one raster basemap, one vector features file), served statically. No tile server. Tiles are in Web Mercator (the only tiling MapLibre reads).
- **Frontend:** React + Vite + TypeScript, MapLibre GL JS. Single-page static app, no server. See `docs/decisions/0005-frontend-react-vite.md`.
- **Projection:** MapLibre globe (vertical perspective) at continent zooms, switching to Web Mercator when zoomed in. MapLibre supports no other projection. See `docs/decisions/0002-map-engine-and-projection.md`.
- **Fonts on the map:** EB Garamond must be converted to MapLibre glyph files (SDF `.pbf`) in the pipeline; it cannot be loaded as a web font by the map. Until that step exists, range, terrain and selected-feature labels are HTML markers (`app/src/MapView.tsx`, web font). Their overlaps are resolved in the app when the map stops moving (`declutter`: the less important label moves one line down or up, or is hidden; ADR 0010, stage 5). Fill colours and label points for ranges come from the pipeline (`pipeline/features/display.py`), not the app.
- **Feature data at runtime:** a compact JSON/SQLite index of features (id, names, type, parent, stats) separate from geometry tiles.

## Repository layout (target)

```
pipeline/           Python data pipeline
  sources/          download + checksum scripts (no data committed)
  raster/           basemap rendering (natural color + relief)
  features/         conflation, hierarchy, stats, label lines
  build/            tiling (tippecanoe, pmtiles)
data/               gitignored; raw/ interim/ out/
app/                frontend
docs/               decisions (ADRs), data notes, licensing
```

Large data never goes in git. Scripts must be re-runnable and idempotent; record source URLs, versions and checksums in `pipeline/sources/manifest.yaml`.

## Data sources

| Need | Source | Notes | License |
|---|---|---|---|
| Natural-color relief (overview zooms) | Natural Earth II rasters (`NE2_50M_LC_SR`, `NE2_HR_LC_SR`) | Use the **no-water** variants and paint water ourselves. Mirrored on GitHub at `nvkelso/natural-earth-raster`; files are uncompressed GeoTIFFs, so read windows via GDAL `/vsicurl/` instead of downloading whole files. | Public domain |
| Physical feature polygons + names (non-mountain features) | Natural Earth `ne_10m_geography_regions_polys`, `_points`, `_elevation_points`, `ne_10m_playas` | Has 30+ language name fields and `WIKIDATAID`. Coarse but consistent. **Not used for mountain outlines** (see GMBA row). The **only source of outlines for plains, plateaus, deserts and salt lakes**; in north-west Africa the regions layer has them for Saharan features only, and the playas layer for five chotts, four of them used (ADR 0008). Other features stay named points until a credible outline source is found, one reviewed feature at a time. | Public domain |
| Which land is a continent | Natural Earth admin-0 countries (`CONTINENT`), admin-1 provinces | Russia is listed under Europe; Asia adds its Urals, Siberian and Far Eastern federal districts from the provinces layer (ADR 0010), Europe the other districts and Turkey's Thracian provinces (ADR 0011). | Public domain |
| Rivers, lakes, coast, borders | Natural Earth 10m/50m | **Main river source.** Named, with Wikidata IDs, so no name matching needed. Coarse at deep zoom. Has Moulouya, Sebou, Oum Er Rbia, Sous; lacks the Drâa, Ziz and Chelif. Tributary/mouth relations come from Wikidata. | Public domain |
| Mountain outlines + hierarchy (all levels) | GMBA Mountain Inventory v2.0 | 8,327 polygons (parents have their own, equal to the union of their children; ADR 0003), up to 10 hierarchy levels, multilingual names, `GMBA_V2_ID`, Wikidata ID where one exists. Range borders follow rivers (method choice, not always textbook). **Sole source of mountain geometry at every level.** | CC BY 4.0 |
| River gap-fill | HydroRIVERS / HydroSHEDS v1 | Not the basis. Only for rivers Natural Earth lacks, via the gap-fill rule in ADR 0006: one entry per river in `pipeline/features/river_gapfill.yaml`, traced upstream from a hand-picked mouth segment, checked by eye once. 377 in Africa: thirty-two in north-west Africa (Drâa, Dadès, Medjerda, Chelif, Tensift, Ourika, Ziz, Loukkos, Seybouse, Massa, Rhumel, Ouergha, since stage 4 Djedi, Noun, Saguia el-Hamra, Sebaou, Zouzfana, and since stage 5 Guir, Saoura, N'Fis, Isser, Bou Sellam, Río de Oro, Sahel, El-Abid, Macta, Mekerra, Mellah, Mellègue, Tafna, Ksob, Baht), and 345 across the rest of Africa, chosen as those with 10 or more Wikipedia articles (Mara, Bahr el Ghazal, Lulua, Baro, Nyong, Geba, Ewaso Ng'iro, Lol, Bahr Salamat, Turkwel, Okpara, Lugenda, Kilombero, Likouala-Mossaka and others; ADR 0009). An entry can set the name shown (`display_name`), only to one of the item's own labels: Wikidata labels the Mwenezi "Runde River" (ADR 0009, stage 5). 296 in Asia by the same rule (each on the map whose land its mouth is on, or on others an entry names under `also_on`, ADR 0011: 294 on the Asia map, 9 on Europe's, 7 of them on both), from four HydroRIVERS files (Asia, Siberia, Europe and the Middle East, and Australasia for Sumatra, Java, Borneo and the Philippines): Kabul, Orontes, Karun, Rioni, Chu, Talas, Om, Tuul, Irkut, Brantas and others (ADR 0010). One in Europe, the Terek (ADR 0011, stage 2), so 10 on Europe's map. Allowed only because the app is private. | Custom WWF licence |
| Names, tributary/mouth relations, importance | Wikidata | `P403` (mouth), `P974` (tributary), sitelink count. Also the plains, plateaus, deserts, ergs, hamadas and chotts that have no outline, as named points (ADR 0008). | CC0 |
| Named peaks | GeoNames | Points only; rich alternate names. Main peak source (~400 peaks with stated heights in Morocco alone; thousands more named). See ADR 0007. Its plateau/plain codes are mostly village-scale, so they are **not** used for terrain features (ADR 0008). | CC BY 4.0 |
| Detailed land cover (own basemap, later) | ESA WorldCover 10 m | For zooms where NE II goes soft. ESA CCI 300 m is **not** used (custom licence, commercial use needs approval). | CC BY 4.0 |
| Elevation (hillshade, later) | Copernicus DEM GLO-30/90 | Multi-directional hillshade. Free incl. commercial; attribution + liability notice required. | Copernicus DEM licence |

Every source's terms and required attribution text live in `docs/licensing.md`. A source not listed there is not used. OSM (ODbL) is share-alike for derived databases — avoid it unless we accept that.

**Feature IDs:** every feature has our own stable internal ID. The Wikidata QID is an optional attribute and the preferred join key *when present*, never the primary key. Each record also carries its source IDs (`ne_id`, `gmba_id`, `hyriv_id`, `geonames_id`, `wikidata`). See `docs/decisions/0004-feature-ids.md`.

## Known data issues (handle explicitly, never silently)

- Natural Earth lists **Toubkal at 4,165 m**; most sources give 4,167 m.
- GMBA's **Jebel Sirwa outline does not contain Jbel Siroua's summit** (3,304 m; about 15 km east of the outline). The Jebel Sirwa range therefore has no highest point, and Siroua counts under the unnamed Anti-Atlas filler polygon.
- GeoNames and Wikidata list many massifs next to their own summits (Ouanoukrim/Timesguida, Saghro/Amalou n'Mansour, Akouker/Ras Timedouine). Such pairs are merged or dropped in `pipeline/features/peak_overrides.yaml`, one reviewed entry each.
- Natural Earth's Atlas Mountains polygon **includes the Rif**; many sources treat the Rif as separate. We use GMBA outlines; mention the Natural Earth grouping only in a footnote.
- Mixing outline sources breaks drill-down: the mockup's six sub-ranges sum to ~330,000 km² while its Natural Earth parent reads 680,300 km². Parent and children must come from the same source (GMBA).
- "Highest point" facts need a named summit from Wikidata/GeoNames matched into the polygon, with provenance. This differs from the DEM maximum. Decided: "highest point" = highest named peak inside the outline with a stated height (ADR 0007).
- Natural Earth lists **Russia under Europe** and all of Turkey under Asia. Asia's land is Asia's countries plus Russia's Urals, Siberian and Far Eastern federal districts, so province borders, not the Ural crest, draw the line (Sverdlovsk reaches a little west of it; Istanbul's European side is in). The Urals and Caucasus ranges are shown whole (ADR 0010). Europe's land is the complement in Russia, plus East Thrace, which is on both maps (ADR 0011).
- GMBA has **no Asia entry** (eight groups under Eurasia, plus island groups filed under Europe and the oceans) and files **New Guinea under South-East Asia**. New Guinea is left out of the Asia map and cut out of the outlines above it (`gmba_exclude`), whose mapped areas say so (ADR 0010).
- Natural Earth's European countries reach overseas: France to Guiana, the Antilles, Réunion and Mayotte, the Netherlands to the Caribbean, Norway to Bouvet Island, Spain and Portugal to the Canaries, Madeira and the Selvagens. Europe's focus land is cut to a box (`clip`) that drops them (ADR 0011).
- Natural Earth's Spain includes **Ceuta and Melilla**. They are on both maps (owner's choice): Europe's `clip` keeps them, and Africa's land adds them as Spain's provinces ES-CE and ES-ML (ADR 0011).
- Natural Earth files **Crimea and Sevastopol under Russia** (its "Volga" region); GMBA lists the Crimean Mountains under Ukraine, Wikidata gives both. Owner's policy (`docs/naming.md`): Crimea is Crimea. The panel's "Countries" line says "Crimea" where a source names Russia or Ukraine only for the part of a feature in Crimea (`pipeline/features/naming.py`), and Crimean features may appear in quizzes. Turkey's provinces have no `region`, so East Thrace is chosen by ISO code (ADR 0011).
- GeoNames and Wikidata peak records are read by country, which can reach another continent (Spain's dump has the Canaries; Wikidata gives France some Algerian peaks). A reviewed peak pair found only in part stops the build unless what was found lies far from the region's ranges (ADR 0011).
- Wikidata coordinates can be "unknown value" (a blank node) or on another globe; all three Wikidata queries skip them (a Greek mountain stopped the first Asia download).
- Natural Earth tags the Negev as `REGION = Africa`. Nothing reads that field: Africa's land comes from its admin-0 countries, which leave the Negev out (ADR 0009).
- Wikidata gives Réunion's and Mayotte's peaks the country France, and classes Kilimanjaro, Emi Koussi and Teide as volcanoes, not mountains. The Africa peak query therefore includes France and the volcano classes, and GeoNames' volcano code `VLC` counts as a peak (ADR 0009).
- Natural Earth misclasses terrain polygons: the Iberian Peninsula as a Plateau, Jabal Nafusah as a Plain (spelt "Nafüsah"), Tassili n'Ajjer as a Desert. Wikidata classes Hoggar as a plateau and has a duplicate Tinrhert item. All fixed in `pipeline/features/terrain_overrides.yaml` (ADR 0008).
- Chotts (Chott el Djerid, Melrhir) are not in Natural Earth's lakes layer, so the basemap does not paint them. Its playas layer outlines five; Djerid, Fejej, Gharsa and ech Chergui are drawn from it. Its "Chott Melrhir" outline covers only the Merouane corner of the basin (831 km² against 5,515 km² stated), so it is dropped and Melrhir stays a named point. Its Chinese name for Fejej is Djerid's and is dropped. Both in `pipeline/features/terrain_overrides.yaml`.
- Natural Earth outlines Etosha Pan and Makgadikgadi Pans twice: a rough outline classed Desert in its regions layer and the salt flat in its playas layer. The playas outlines are drawn (Makgadikgadi's two pans as one feature). Any other item outlined in both layers stops the terrain build until `pipeline/features/terrain_overrides.yaml` picks one (ADR 0009); in Asia, Dasht-e Kavir (the same shape in both, kept as a desert; ADR 0010).
- Natural Earth has unnamed river lines (ten touch Africa). They are left out: nothing to label or ask about (ADR 0009).
- Natural Earth's rivers layer has the Suez and Ismailiya canals, and some lines linked to the wrong Wikidata item: pieces of the Kunene and the Bandama linked to one-article duplicates (drawn as second rivers), "Lukeni" and "Cess" (the Lukenie and the Cestos), a Lua linked to a stream 700 km away, a "Ruki" line linked to the Tshuapa, and a line named "Géba" that is the Corubal (the Geba itself is traced from HydroRIVERS). Its Genale (the Ganale Dorya), Inkisi and Auob have no Wikidata ID, and its Alima and Bagoé are linked to Wikidata redirects (drawn with no facts). All fixed in `pipeline/features/river_overrides.yaml` (ADR 0009). Some of its lines carry another river: its Uele on down the Ubangi to Bangui (611 km), its Okavango on through the Thamalakane and down the Boteti, its Semliki up the Rutshuru (and a lake-centreline row across Lakes Edward and Albert), its Omo up the Gibe, its Kagera up the Ruvubu, its Betsiboka up the Ikopa. Each piece is cut off and given to its river (`split` in `river_overrides.yaml`; the Betsiboka itself is traced). The traced Crocodile, Wouri and Nyabarongo ran up the Jukskei, Nkam and Mwogo; they now start where those join, and those are traced too. The traced Bahr el Ghazal still runs up the Jur, as Wikidata's source point has it (owner's choice) (ADR 0009, stage 6). Its Tugela and Sokoto lines are right; stage 4 misread them, and the Buffalo and Rima are traced since stage 6. Its Zambezi line includes the Chinde and its Niger line the Nun, both split off (owner's choice for the Nun: the Niger no longer reaches the sea through it); its other Niger delta lines are unidentified and stay the Niger's. The Forcados, Escravos and Bonny are drawn by no source we use (GRWL was tried: its delta lines do not connect; not added). Wikidata labels the Ruvubu "Rurubu River"; a `split` entry shows it as Ruvubu (ADR 0009, stage 6). Its Auob line runs on down the lower Nossob, so that 56 km is drawn twice, under both names. Its Kotto is linked to an empty duplicate item and its Aïna has no Wikidata ID (both relinked, stage 5). In Asia its Shishged line is linked to a redirect (not fixed yet). In Europe it draws five canals as rivers (Caledonian, Ferenc, Moscow, Volga–Don, White Sea–Baltic; dropped), and some lines have no Wikidata link and a name that lost a letter: "Lule lv" and "Stora Lule lv" (the Lule River, drawn as one), "Tornelven" (the Torne), "Sane" (the Saône). Its "Drau" is not the Drava but the upper Þjórsá in Iceland. All relinked in `river_overrides.yaml` (ADR 0011, stage 2).
- In Asia, Natural Earth draws some rivers with no Wikidata link under odd spellings ("Sapt" the Kosi, "Masi" the Musi, "Sittong", "Bajang" the Rajang, "Fuchun" the Qiantang, "Balak" the Meghna, "Nizhnyaya Taymyra") and links three lines to the wrong river: its "Mana" is the Kan, its "Yom" the Nan, its "Yarlung" the Yarlung Tsangpo (linked to a small tributary). All relinked in `pipeline/features/river_overrides.yaml`; the Mana and the Yom are traced from HydroRIVERS (ADR 0010). Its Kelkit line runs on down the lower Yeşilırmak and its Aras line up the lower Akhurian, so those stretches are drawn twice, under both names.
- Wikidata's river points are sometimes wrong: the Chilik has the Charyn's mouth point, the Brantas a mouth point on its upper course, and the Karun's source point drains to the Dez; in Africa the Okpara's only point lies 140 km below its mouth, and the Faro's and Auob's stated mouths are wrong (the Sanaga and the Orange; they join the Benue and the Nossob). Each case is decided in `pipeline/features/river_gapfill.yaml` or `river_overrides.yaml` (`flows_into`; ADR 0009, ADR 0010).
- Natural Earth links its Sahel outline to a small plain in Eritrea and its Libyan Plateau to a Wikidata redirect. Fixed in `pipeline/features/terrain_overrides.yaml`; the terrain build stops on an outlined item with no class and no label, the sign of a redirect.
- About 30 African plateaus are also GMBA ranges (Fouta Djallon, Jos, Adamawa, Karoo…), GMBA outlining only their rugged part (Fouta Djallon 23,600 km² against Natural Earth's 110,000 km²). Both are kept and linked, owner's choice (ADR 0009); only the plateau is labelled on the map while its label shows.
- GeoNames lists many Asian peaks twice: a batch of Nepali spellings without heights beside the Himalaya's named peaks (Kañchanjaṅghā beside Kanchenjunga), and Afghan and Iranian pairs spelt Koh-e and Kuh-e. The automatic matching only joins records without a GeoNames ID, so these need reviewed entries in `pipeline/features/peak_overrides.yaml`; done for each range's five highest peaks (ADR 0010, stage 3). GeoNames also has Mount Hermon's Arabic name, with its height, 29 km from the summit (dropped there). A peak's display name can be set there too (`name`), but only to a name its own records give; none is set now.
- An item's best-ranked country in Wikidata can be one no query lists: Mount Hermon's is "Israeli-occupied territories" (Syria at normal rank). The peak and terrain queries therefore match any country statement not deprecated (ADR 0010, stage 6); only the Asia peak snapshot was taken again, the others missed nothing by the old rule.
- In Asia, Natural Earth outlines three Siberian highlands as plateaus (Kolyma, Aldan, and the Stanovoy Highlands under the name "Stanovoy Range"): Wikidata classes them as ranges and GMBA draws them, so the outlines are dropped. Its Kazakh Uplands outline is linked to Wikidata and to GMBA's range, and its two "Ülken Qaraoy Köli" outlines are the arms of one lake (Ulken-Karoy). Wikidata classes the Sardarapat Memorial as a plain (dropped). All in `pipeline/features/terrain_overrides.yaml` (ADR 0010, stage 4).
- Asian terrain duplicates and misclasses (ADR 0010, stage 5), all in `pipeline/features/terrain_overrides.yaml`: items listed twice under an old or local name (Phanaroea, Sayhad, Eldaris Dablobi, Taşeli Platosu), Natural Earth's Punjab classed Desert (shown as a plain), its Manchurian Plain linked to a bot item (it is the Northeast China Plain), two misnamed playa outlines ("Lut Desert" inside Dasht-e Lut, "Terkhiin Tsagaan Lake" 400 km from that lake). Wikidata puts the Kumtag Desert at the small Kumtag dunes by Shanshan, 400 km off; a `coord` entry places its label at GeoNames' point for it.
- Europe's first build showed "Central Pillar of Frêney", a climbing route on Mont Blanc that Wikidata classes as a mountain with Mont Blanc's height (4,810 m), as the Alps' highest peak; it is dropped, as are a path, a gully, saddles, a boundary stone and a cave filed as summits, and ranges filed as peaks at their summit's point or height. Europe's ranges' highest peaks were reviewed for duplicates as Asia's (ADR 0011, stage 2): 309 merges in `pipeline/features/peak_overrides.yaml` (Botev Peak, Öræfajökull with Hvannadalshnúkur, Mount Pico with Piquinho, Mount Yamantau…). Some GeoNames records that Wikidata links to a peak lie far from it (Mount Yamantau's 66 km, Torre Cerredo's 5.9 km); where another record gives the summit, the far one is dropped. Of the 58 ranges' highest peaks drawn more than 3 km from their Wikidata point, 36 were placed on their summit or dropped in stage 3 (ADR 0011): Wikidata links some items to a GeoNames record of another mountain with the same name, up to 553 km away (Mytikas to two hills near Athens, Sveti Jure to one above Split), and GeoNames rounds some points to whole minutes. Heights at each point were read from Copernicus GLO-30 for the review. Of the 22 left, 18 are drawn on their summit (Wikidata's point is the wrong one); Džini Beg, Kolsvikfjellet, Presolana and Tymfi are drawn off their summit and no source has a record on it.
- Kilimanjaro was four peak records (the massif, Uhuru Peak, Kibo, an unnamed summit item), Mount Kenya two (with Batian), Mount Cameroon two (with Fako). Merged in `pipeline/features/peak_overrides.yaml`; where merged Wikidata items give different heights, the value most records agree on is shown (Mount Speke: 4,890 m, not a bot item's 4,990 m).
- Wikidata's tributary lists have errors (the Bia lists the Ankobra; the Red Volta lists the White Volta, into which it flows). A river's own stated mouth decides its parent; tributary lists are used only for rivers without one (ADR 0009).
- Wikidata classes Lake Ngozi, a crater lake, as a mountain (2,622 m); it is drawn as a peak beside GeoNames' Ngozi, 3.1 km away, and not merged with it, or the peak would take the lake's name.
- Wikidata's sitelink count includes Wikimedia Commons and Cebuano Wikipedia (bot articles from GeoNames), so "at least 2 sitelinks" admits terrain points with no real article. On the Africa map a point also needs an article in a Wikipedia other than Cebuano (`min_wikipedias` in `pipeline/regions.yaml`; five points dropped); the Atlas region and Asia keep the old rule (ADR 0009, stage 4).
- Plateaus, plains and basins have **no agreed boundaries**. Show them as approximate (soft edges, tolerant hit-testing), and say so in the UI. Where no open outline exists, show only the name; never estimate one (a trial of outlines grown from elevation failed for most plains, ADR 0008).
- Areas computed from generalized polygons are approximate. Label them "mapped area".
- Contested names (e.g. seas, disputed regions) need a written naming policy in `docs/naming.md` before they appear in quizzes. Crimea has one; nothing else yet.

When sources disagree, store all values with provenance and pick a display value by a documented rule. Surface notable disagreements in the UI footnote (as the Atlas mockup does).

## Basemap rendering recipe (validated in the mockup, adapted for MapLibre)

The mockup rendered one Lambert Azimuthal Equal-Area picture per view. The app instead uses one continuous tile set (see ADR 0002), so steps 1 and 4 changed; the colour steps carry over.

1. Read the NE II no-water raster; warp to **Web Mercator** (EPSG:3857) and cut into raster tiles, cubic resampling. (Mockup views used Lambert: Africa `lat_0=2 lon_0=17`, Atlas `lat_0=32 lon_0=-1` — keep for static previews only.)
2. Color grade the focus land: saturation ×1.22, contrast ×1.10; shift greens toward olive (where G > R, blend 75% toward `rgb*[1.0,0.97,0.80] + [14,4,0]`; the 75% is reached gradually over G − R = 0…6, not switched on at once — see `pipeline/raster/basemap.yaml`); warm pale deserts by blending up to 18% toward `#E9CDA6` for luminance above 170.
3. **Ocean** flat `#E8F0F2`. **Lakes** `#9EC6DA`. Coastline: soft hairline from a blurred land-mask edge, `#6E8F9C` at 35%.
4. **Neighbouring land** (outside the focus region) is no longer baked into the raster. At runtime, draw a pale semi-opaque fill over "land minus focus region" to wash it out. This approximates the mockup's grey relief (`clip(228 + (L − 205) × 0.45, 170, 245)`) but is not identical.
5. Rasterize masks at 3× supersampling for anti-aliased edges. Render at 2× for retina.
6. Rivers, borders and labels are **vector layers on top**, never baked into the raster.

The mockup script parameters live in the mockup history; port them into `pipeline/raster/` as a config per region.

## Cartographic label style

Serif: **EB Garamond**. UI sans: **Instrument Sans**.

| Class | Use | Style |
|---|---|---|
| r1 | Very large regions (SAHARA) | 26px caps, letter-spacing 0.95em, `#6E5439`, 85% opacity |
| r2 | Ranges, deserts, plateaus | 12px caps, 0.30em, weight 600, `#4A3826`, light halo |
| r3 | Minor features | 12px italic, `#4A3826`, halo |
| w1 | Oceans, seas | 15px italic caps, 0.70em, `#3A7AA3` |
| w2 | Gulfs, channels | 13px italic, `#3A7AA3` |
| w3 | Rivers, lakes | 11px italic, `#2F6D96`, halo |
| country | Country names | 11px caps, 0.50em, `#3C3A36` |
| neighbour | Outside focus region | 11px caps, 0.45em, `#8C8C89` |
| selected | Highlighted feature | 13px caps, 0.30em, `#173F5A`, white halo |

Halo: `rgba(252,248,238,0.6)`, 2.6px. Elongated features get labels **along their main axis** (minimum rotated rectangle long axis); large ranges later need proper curved label lines computed from polygon centerlines.

Feature outlines: stroke `#1E5476` 1.1px, selected 2.2px with fill `rgba(30,84,118,0.20)`. Rivers `#3F84B0`, width `max(0.45, 1.5 − 0.11 × scalerank)`. Borders dashed `rgba(70,52,36,0.5)`.

## UI tokens

```
ground  #F3F5F2   ink     #1D2B2F   muted  #52636A
line    #D3DBD7   accent  #1E5476   ocean  #E8F0F2
legend: forest #8FBD74  savanna #C1D188  grassland #E8DEAB  shrubland #DBC5A4  desert #EDD6B5
```

Layout: map left, 440px side panel right (desktop only). Breadcrumb at the top of the panel. Small features get a tolerant click area so they stay easy to hit. Correct/incorrect feedback must not rely on red/green alone — use icon + text, blue/orange if color is needed.

## Importance score (difficulty tiers)

Default: Wikidata sitelink count (number of language Wikipedias), optionally blended with Wikipedia pageviews and feature area/prominence. Tier 1 = features a school atlas would label; tier 3 = specialist. Features with no Wikidata ID (common for deep GMBA sub-ranges, plateaus, basins) fall back to hierarchy depth and mapped area. Keep the formula in one function with tests.

## Working conventions for Claude Code

- Before writing pipeline code, check `pipeline/sources/manifest.yaml` for what is already downloaded; don't re-download large files.
- Prefer windowed/range reads over full downloads for big rasters.
- Every new data source → add to the table above, the manifest, and `docs/licensing.md` in the same change.
- Never hard-code facts (heights, lengths) in UI code. They come from the feature index with provenance.
- Pipeline steps get a small smoke test on one region (Atlas) that runs in under a minute.
- Visual changes to the basemap: render a before/after PNG of the Atlas and Africa views and include them in the PR description.
- Ask before: changing the frontend framework or map engine, adding a paid or non-open data source, adding OSM-derived data, adding any source not cleared in `docs/licensing.md`.
