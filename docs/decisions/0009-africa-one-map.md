# 0009 — All of Africa on one map, built in stages

- Status: accepted
- Date: 2026-09-27

## Context

The first milestone is north-west Africa end to end, then all of Africa at continent level (CLAUDE.md). The Atlas region has hand-checked detail: reviewed duplicate peaks, twelve rivers traced from HydroRIVERS, fixes to terrain classes. Doing that for a whole continent at once is not realistic.

The owner's decisions (2026-09-27):

1. **One Africa map**, not an Africa overview next to the Atlas map. It starts less detailed than the Atlas and gets richer in stages. The Atlas region stays buildable and viewable (`?region=atlas`) until the Africa map covers what it has; then it goes.
2. **Include the islands** GMBA files under the oceans.
3. **Peaks from GeoNames for every country**, as in the Atlas, plus Wikidata and Natural Earth.

## Decision

**Region `africa`** in `pipeline/regions.yaml`, built by the same steps as the Atlas. The app shows it by default; `?region=atlas` shows the Atlas.

**Top ranges.** GMBA puts Africa (`12154`) at level 1, with Madagascar, Bioko and São Tomé inside it. It files the Canary Islands (`14267`), Madeira (`11592`) and Cape Verde (`14268`) under Atlantic Ocean > Mid Atlantic Islands > Macaronesian Islands, and the Comoro Islands (`14286`), Mascarene Islands (`13020`), Seychelles (`14291`) and Socotra Archipelago (`18876`) under Indian Ocean. The Azores (Macaronesian, but European), Saint Helena, Ascension and Tristan da Cunha are left out. `gmba_root` takes a list. With several top ranges, the index gets a top entry for the region ("Africa and nearby islands", ID `africa`): no outline, no source, no internal feature ID, a note saying what it groups. It is a navigation node, not a feature, so it never enters `feature_ids.csv` or a quiz.

**Outlines simplified level by level.** The full GMBA outlines for Africa are 48 MB of GeoJSON (1.8 million points): parents repeat their children's borders at every level. The ranges of one hierarchy level never overlap, so each level is simplified as one coverage (`shapely.coverage_simplify`, GEOS 3.13), which keeps one shared border between neighbours: no gaps, no overlaps. Upper levels are only drawn zoomed out, so they take coarser tolerances, about a pixel where first drawn: 0.1° for levels 1–2, 0.03° for 3, 0.02° for 4, 0.01° below. Output: 8.3 MB. Shared borders match only to a fraction of a millimetre in the source, so outlines are snapped to a 1e-6° grid first (23 level-4 ranges failed the coverage check without it). Areas, label points and the hierarchy check use the full outlines. The full outlines are also written to `data/interim/africa/mountains_full.geojson`, and peaks are counted in ranges with those, so simplification never moves a peak into a neighbouring range. The Atlas region is not simplified; its outputs did not change.

**Focus land** (`pipeline/features/focus.py`). Africa's bbox also takes in Arabia, Iberia and the Levant. The region's land is instead Natural Earth's admin-0 countries with `CONTINENT = Africa` (55, including Somaliland and Western Sahara), plus land within 0.1° of the island ranges' outlines (Natural Earth puts the Canaries under Spain, Réunion under France, Mauritius and the Seychelles under "Seven seas"). Checked: Tenerife, Madeira, Réunion, Mauritius, Socotra, São Tomé and Sinai are in; the Negev is out. That settles the known issue that Natural Earth tags the Negev `REGION = Africa`: nothing in this pipeline reads that field. Rivers are drawn when a Natural Earth line touches the focus land; terrain outlines when at least 25% of their area lies on it; terrain points when they lie on it (within 0.1°). The app draws the land outside it pale: solid beyond the basemap's extent, and a semi-opaque wash over the basemap inside it (CLAUDE.md, basemap recipe step 4).

**Peaks.** GeoNames dumps for 60 countries and territories: the 55 African ones GeoNames has, plus Spain, Portugal and Yemen (and Réunion and Mayotte, which GeoNames lists on their own). Wikidata: the same query as the Atlas over 61 countries (the 60 plus France, because Wikidata gives Piton des Neiges `P17` France), in its own snapshot so the Atlas keeps its snapshot. Country IDs were found from their ISO codes (`P297`), not recalled. **Volcanoes are peaks now, in every region**: GeoNames code `VLC` joins `PK` and `MT`, and the Africa Wikidata query adds the classes volcano, stratovolcano, shield volcano, active volcano and dormant volcano. Without that, Kilimanjaro (Wikidata: dormant volcano, massif) and Emi Koussi (shield volcano) would be missing, and a Wikidata mountain linked to a GeoNames `VLC` record would be thrown out as "not a peak". Duplicate pairs outside north-west Africa are not reviewed yet; the panel says so.

**Peak results** (first build): 26,247 peaks, 4,374 with a stated height; 12,405 Wikidata items that GeoNames types as hill, ridge or range are skipped. The highest are Kilimanjaro (5,895 m), Mount Kenya (5,199 m), the Rwenzori's Margherita Peak (5,109 m) and Ras Dashen (4,533 m), each in its GMBA range. Unreviewed duplicates show at once: Kilimanjaro, Uhuru Peak, Kibo and an unnamed Wikidata summit are four records of one summit, and Mount Speke appears twice. `peaks.json` is 11 MB, against 4.6 MB for the Atlas. Unnamed Natural Earth elevation points no longer stop the build (their missing name was read as a name). The panel names an unnamed peak by its Wikidata ID when it has no GeoNames ID (it said "GeoNames null").

**Rivers.** Natural Earth lines touching the focus land, facts from a separate Wikidata snapshot. The gap-fill list (ADR 0006) applies unchanged, so the twelve north-west African rivers are drawn; no new ones yet, and the panel says so. A continent's worth of rivers at every zoom is clutter, so a river is drawn from map zoom (Natural Earth `min_zoom` − 2): the Nile from 0, the Niger and Zambezi from 1, the Limpopo from 3, the Sebou from 5. The Atlas keeps every river at every zoom (no `zoom_shift`). Which rivers a Wikidata snapshot must cover is now worked out per snapshot, so adding a region never changes another region's snapshot (tested).

**Unnamed rivers are left out.** Ten Natural Earth lines touching Africa (eight rivers once grouped) have no name in any language and no Wikidata ID, the longest 634 km in north-east Kenya. A line that can't be labelled, looked up or asked about is not drawn; `rivers.json` lists their Natural Earth IDs under `stats.unnamed_left_out`. Before this, their missing name was written as `NaN`, which is not JSON, and the app did not load. Every JSON writer now refuses `NaN`.

**River results** (first build): 180 rivers, 168 from Natural Earth and the 12 gap-filled. Seven are drawn from zoom 0 (the Nile, White Nile, Congo, Lualaba, Kagera and the Nile's two delta branches), nine more from zoom 1 (among them the Niger, Zambezi, Blue Nile, Kasai and Ubangi); 84 appear only from zoom 5. Tributaries link to their main rivers (White Nile to the Nile, Kasai to the Congo, Kafue to the Zambezi).

**Terrain.** Outlines touching the focus land (at least 25% of their area on it), and Wikidata points on it with at least 2 sitelinks, as in the Atlas (ADR 0008). **One feature per Wikidata item**: Natural Earth outlines some items more than once. Parts in one layer are drawn as one feature (Makgadikgadi Pans: Ntwetwe and Sua pans, 5,313 km² together). An item outlined in both the regions and the playas layer stops the build until `terrain_overrides.yaml` drops one: Etosha Pan and Makgadikgadi Pans, where the regions layer has a rough outline around the pan classed Desert and the playas layer the salt flat's shore. The playas outlines are kept; English Wikipedia's areas and a drawing of both are recorded in the entries. Also dropped: Afram Plains North Constituency, a Ghanaian electoral district that Wikidata also classes as a plain.

**Terrain results** (first build): 180 features, 54 outlined and 126 named points: 77 plateaus, 35 deserts, 34 plains, 19 ergs, 10 chotts, 3 hamadas, a depression (Bodélé) and a basin (Congo). Outside north-west Africa classes and duplicates are not reviewed; the panel says so (`terrain.note` in `regions.yaml`).

**Stable IDs: one source ID, one feature.** The first terrain build made Makgadikgadi's three outlines three features, and `feature_ids.csv` recorded its Wikidata ID under three internal IDs without complaint; the next build refused to run. `assign_linked` now fails when one source ID is in two features of one call, and reading the file fails when it gives a source ID two internal IDs (both tested). The rows written by the faulty build were never committed; the file was restored and rebuilt.

**Wikidata queries retry** when the public endpoint answers 429 or 5xx, waiting as long as it asks. The first Africa run was cut off by a 429 after 13 of about 430 queries, the second by a dropped connection in the terrain queries; both are now retried. The three snapshots took about an hour.

**Basemap.** Natural Earth II over the bbox `[-30, -40, 64, 42]`, zooms 1–6, same recipe as the Atlas.

**Globe.** The map is a globe (vertical perspective) up to zoom 3 and Web Mercator from zoom 5, blended between (ADR 0002). Only regions with focus land get it; the Atlas stays flat and bounded.

## Stage 2: hand review outside the north-west (2026-09-28)

The owner asked for the Africa map at the Atlas's level of detail. First a check of what "covers the Atlas" means: every range, peak and terrain feature of the Atlas region is in the Africa build under the same internal ID. Only ten European rivers (Ebro, Tagus, Douro and others) are not, by design: Africa draws rivers touching African land. Within the Atlas's area the Africa map differs by choice in two ways: rivers are thinned by zoom (the Sebou appears from zoom 5), and GMBA outlines from level 3 down are simplified. So the gap was the hand review the rest of Africa had not had.

**Plateaus that are also mountain ranges: both kept, linked (owner's choice).** About 30 highlands are in GMBA as ranges and in Natural Earth or Wikidata as plateaus: Fouta Djallon, Jos, Adamawa, Bié, Karoo, Tassili n'Ajjer, Ennedi, Nyika and more. The two outlines differ a lot. Often GMBA outlines only the rugged part (Fouta Djallon 23,600 km², the Karoo's scattered hills 1,500 km²) and Natural Earth the whole plateau (110,000 km², 185,000 km²), but not always: for some pairs linked by their shared Wikidata ID the outlines do not meet (Bié: none of GMBA's outline lies in Natural Earth's; Wikidata's points for Lunda, Batéké, Assaba, South Cameroon and Kouebokkeveld lie 50-350 km from GMBA's outline). So the panel says only that GMBA has a range for the same feature, drawn by different rules. The Atlas dropped the Hoggar's plateau point for its range, but that point had no outline to lose. Offered three ways (drop the plateau, drop the range, keep both), the owner chose to keep both and link them. `terrain.json` gives each plateau its GMBA range (`range`): the range with the same Wikidata ID, or one named by a reviewed `range` entry in `terrain_overrides.yaml` where the two have no ID in common (Great Karoo, Huíla, Assaba, Zomba, Tagant, Katanga). 28 are linked. Each panel links to the other, and the map leaves a range unlabelled while its plateau's label is shown, so no name appears twice. The terrain step now reads the region's `mountains.json`, so it runs after the GMBA step. Not linked, as different features: Roggeveld (plateau) and the Roggeveld Mountains, the Udi-Nsukka Plateau and the Nsukka-Udi Escarpment, the Loita Plains and Hills, the Danakil Desert and Alps.

**Terrain.** Reviewed entries in `terrain_overrides.yaml`:
- Dropped as not landforms we draw: the Sinai Peninsula (classed desert; a peninsula, like Iberia), Achada Santo António (a district of Praia), Kebira Crater (a proposed impact crater classed desert).
- Classes fixed: Giza Plateau (plain → plateau), Jabal at Tīh (plain → plateau), Aoukar (erg → depression).
- Natural Earth outlines with no Wikidata ID matched to the Wikidata point for the same feature (`same`): Calanshio Sand Sea (now an erg), Masai Steppe, Great Karoo, Tassili oua-n-Ahaggar (Wikidata's "Tassili of Hoggar", now a plateau). An outline without a Wikidata ID now takes the matched item whole, class and facts too.
- Wrong Wikidata links corrected (new `wikidata` section): the Sahel pointed at a small plain in Eritrea (now Q66065, 115 sitelinks), and the Libyan Plateau at a redirect, so its item was drawn a second time as a point. The build now stops when an outlined item has neither a class nor a label, the sign of a redirect.
- Names: Azande → Azande Plateau (the English label is also the people's name); Natural Earth's "Jabal as Sawdä’" → Jabal as Sawda.

Result: 173 features (54 outlined, 119 points), 7 fewer than the first build. The Atlas's terrain is unchanged.

Found and left as it is: the "at least 2 sitelinks" rule for terrain points counts Wikimedia Commons and Cebuano Wikipedia, whose articles a bot made from GeoNames. So a point with one real article passes (many of Réunion's "plaines", South African and Zambian farm-scale plains). The Atlas's reviewed points include six such items (Plaine de Mornag, Fadnoun Plateau and others), so tightening the rule changes both maps; it is left to the owner (next stages).

**Peaks.** Reviewed: pairs in which one record is among a range's five highest peaks, within 3 km and 40 m of height (or 1.5 km without a height), and every Natural Earth elevation point that matched no other record. 30 `same_peak` entries outside the north-west, plus Mount Lekst, missed in the Atlas review. A massif listed next to its own summit is merged, as Ouanoukrim was: Kilimanjaro was four records (massif, Uhuru Peak, Kibo and an unnamed summit item) and is now one, named Mount Kilimanjaro; likewise Mount Kenya with Batian, Mount Cameroon with Fako, Montagne d'Ambre with its summit. Mount Stanley and Margherita Peak became one peak, shown as Margherita Peak, the summit's name. Separate named summits on one mountain (Mount Kenya's Nelion and Point Lenana, the Rwenzori's many peaks) stay. Result: 26,213 peaks (34 fewer), 4,348 with a stated height.
- Reviewed merges apply only in regions that have their records: an entry whose records are all missing is skipped (the Atlas has no Kilimanjaro); one with only some missing still stops the build, as a likely typo.
- Displayed height where merged Wikidata items disagree: the value most records agree on, then the best-known item's (most sitelinks). Before, the item whose ID sorted first as text won, so Mount Speke would have shown 4,990 m from a bot item instead of 4,890 m. In the Atlas this moves Gouraya from 672 to 660 m (one record each; the better-known item says 660 m); Zerhoun keeps 1,118 m (two records against one). The other values stay as footnotes.

**Rivers.** Natural Earth's own lines first, in a new `river_overrides.yaml`, applied as the lines are read:
- Dropped: the Suez and Ismailiya canals, drawn in its rivers layer.
- Relinked: a 34 km piece of the Kunene and a 184 km piece of the Bandama were linked to one-article duplicate items and drawn as second rivers beside the real ones; "Lukeni" is the Lukenie River (Q913801), "Cess" the Cestos (Q4771055). The Lua's link pointed at a stream 700 km away and is removed (no item for this Lua was found); it is drawn under Natural Earth's name.

Then the gap-fill (ADR 0006), with the list chosen by rule instead of memory: Wikidata rivers in African countries with 25 or more sitelinks that no line on the map carries (a query of 2026-09-28; valleys and wadis it returned left out). 27 rivers. Mouth segments picked as for the Atlas; where HydroRIVERS runs a river on through a lake or lagoon, the segment nearest Wikidata's mouth point (Mara at Lake Victoria, Tano at the Aby lagoon). Every trace was checked against its image, and 25 are drawn: Mara, Bahr el Ghazal, Mono, Fish (Namibia), Cavalla, Casamance, Cross, Great Fish, Red Volta, Athi-Galana-Sabaki, Swakop, Wouri, Kuiseb, Falémé, Mékrou, Tano, Komati, Olifants (Limpopo), Breede, Bemarivo, Cacheu, Sankarani, Barka, Moa, Dawa. Left out: the Ruvubu, whose trace lies on Natural Earth's upper Kagera, and its headstream the Ruvyironza, whose Wikidata points are unmarked and the one near its head drains to Lake Tanganyika. Traced lines follow HydroRIVERS' bends and often run longer than the stated length (Komati: 663 km drawn, 480 km stated). Where the difference comes from a choice (Wikidata's source point on the Jur makes the Bahr el Ghazal 947 km against 716 km; the Wouri's larger branch continues up the Nkam), the entry says so. The length shown is Wikidata's.
- A gap-fill entry now applies only to the region its mouth segment lies in, including which rivers a region's Wikidata snapshot covers, so the Atlas's snapshot does not grow.
- Gap-filled rivers keep rank 9 and Natural Earth's first zoom for it, except the Bahr el Ghazal: a main arm of the Nile, it gets rank 6 like the Bahr el Zeraf (`rank` in the entry; each rank takes the first zoom Natural Earth gives it).

Result: 201 rivers, 164 from Natural Earth and 37 traced. The Atlas's rivers are unchanged.

**Snapshots.** The Africa terrain and river snapshots were re-fetched on 2026-09-28 (the Sahel's and the new rivers' items), checksums in the manifest.

## Consequences

- New regions and stages add their review files entry by entry, as the Atlas did: `peak_overrides.yaml`, `river_gapfill.yaml`, `terrain_overrides.yaml` apply to every region that contains the feature.
- The notes shown in the panel for unreviewed peaks, rivers and terrain live in `regions.yaml` (`peaks.note`, `rivers.note`, `terrain.note`) and must be narrowed as stages add review. Narrowed after stage 2.
- Upper-level outlines look coarse when zoomed in past the zoom they are drawn for. That is by design: drilling down draws the next level, which is finer.
- Deep zooms (7+) have no basemap tiles of their own yet; MapLibre stretches the zoom-6 tiles.
- `peaks.json` for Africa is 11 MB, loaded whole at start (about 1.3 s from the local dev server, cached). Fine for a private app; split it by range or zoom if it grows.
- Range and terrain labels are HTML markers without collision handling (CLAUDE.md), so at continent zoom some overlap (Madeira and Erg Chebbi, Danakil Desert and Socotra). MapLibre glyph labels would fix this.

## Next stages (not decided, listed so they are not forgotten)

- Peaks: duplicates below each range's five highest are not reviewed.
- Rivers: well-known rivers with fewer than 25 sitelinks (about 35 with 20-24: Lulua, Baro, Nyong, Bahr al-Arab and others), and the Ruvyironza.
- Terrain points: whether the sitelink rule should count only Wikipedias other than Cebuano (see stage 2). It would drop many small points on both maps.
- Terrain points whose Wikidata item is a region more than a landform (Kordofan, Kaokoveld) are kept as Wikidata classes them.
- When the Africa map covers everything the Atlas map shows, retire the Atlas region. As of stage 2 it holds everything the Atlas shows except rivers outside Africa.
