# 0015 — Oceania on one map, a sixth continent

- Status: accepted
- Date: 2026-10-15

## Context

Africa (ADR 0009), Asia (ADR 0010), Europe (ADR 0011), South America (ADR 0012) and North America (ADR 0014) are built in stages from the same sources. The owner asked for Oceania next. It raises questions of its own:

- **New Guinea.** GMBA files the whole island (12755: the New Guinea Highlands, the Bird's Head, Raja Ampat, the Schouten Islands, the D'Entrecasteaux Islands, the Louisiade Archipelago) under Eurasia › South-East Asia › Malay Archipelago. The Asia map left it out "for a later map of Oceania" (ADR 0010: `gmba_exclude`, and its land cut out of Asia's). Natural Earth puts Papua New Guinea under Oceania and Indonesia's half (its provinces Papua and Papua Barat) under Asia, with Indonesia.
- **Hawaii and the US Pacific atolls.** GMBA files Hawaii under Oceania › Polynesia; Natural Earth's United States includes it, and its United States Minor Outlying Islands (listed under North America) hold the atolls with Navassa. The North America map left them out "for an Oceania map" (ADR 0014).
- **Easter Island.** On the South America map (ADR 0012) as its own root; GMBA files it under Polynesia.
- **Far-off islands.** GMBA's Oceania has New Zealand's Auckland and Campbell Islands. Australia's Heard and McDonald Islands, 4,000 km south-west of Australia, are filed under the Indian Ocean with France's Kerguelen; Natural Earth lists them under the open ocean.
- **The 180th meridian.** Fiji, Tonga, Samoa, Kiribati, New Zealand's islands and Hawaii's north-western islands lie on both sides of it.

The owner's decisions (2026-10-15), each offered with alternatives:

1. **New Guinea whole**, its Indonesian half included, as one GMBA group, so the central ranges are not cut at the border. Rejected: Papua New Guinea only; New Guinea on no map.
2. **Hawaii on this map.** Rejected: on no map for now.
3. **Easter Island on both maps**, as the Darién highlands and the Commander Islands. Rejected: South America only.
4. **Heard and McDonald Islands left out**, with the other southern Indian Ocean islands, for a later map. Rejected: on this map, which would reach 73 E for one small island.

As the other continents' stage 1: every source at continent scale, Natural Earth rivers only, no new hand review.

## Decision

**Region `oceania`** in `pipeline/regions.yaml`, built by the same steps as the other continents.

**Ranges.** `gmba_root` is GMBA's five Oceania groups and New Guinea: Australia (12156), New Guinea (12755), Melanesia (18831), New Zealand (12532), Polynesia (12892, with Hawaii and Easter Island) and Micronesia (18830). Not GMBA's own Oceania (12160) as a single root beside New Guinea: that would put a one-click "Oceania" group between the top and Australia. With six roots there is a top entry, named "Oceania" (`top_name`), with the region's `top_note`; GMBA's own Oceania entry is kept only as an ancestor for the index, as the other maps' ancestors are. GMBA spells Hawaii's group "Hawaian Islands"; the name is shown as GMBA gives it.

**Kita-Iō-jima on the Asia map.** GMBA's "Ogasawara Islands" (18941, under Micronesia) is one outline of 3 km² on Kita-Iō-jima, in the Volcano Islands, part of Japan's Ogasawara municipality (Tokyo prefecture), whose land is Asia's. As the Commander Islands (ADR 0014), Asia's `gmba_root` adds it, and its top note says so; Asia's other ranges keep their colours. New Guinea stays excluded from Asia's map, and Asia's top note now says it is on this one. North America's top note says Hawaii is on this map, South America's that Easter Island is too.

**Focus land** (`pipeline/features/focus.py`, no code change): Natural Earth's countries on Oceania (Australia with Macquarie Island, New Zealand with its outlying islands, Papua New Guinea, the Pacific states and territories, Norfolk, the Coral Sea and Ashmore and Cartier Islands), plus Indonesia's provinces Papua and Papua Barat (ID-PA, ID-PB, with Raja Ampat), Hawaii (US-HI) and the US Pacific atolls (UM-71, 79, 67, 95, 81, 84, 86: Midway, Wake, Johnston, Palmyra, Baker, Howland, Jarvis; not Navassa, UM-76), and the land under Easter Island's and Kita-Iō-jima's ranges (`islands`). Checked (`tests/test_oceania.py`): Sydney, Hobart, Macquarie Island, Auckland, Campbell Island, Port Moresby, Jayapura, Puncak Jaya, Waigeo, Honolulu, Midway, Wake, Hanga Roa, Kita-Iō-jima, Guam, Suva, Nouméa, Papeete, Apia, Bougainville and Darwin are in; Heard Island, Dili, Ambon, Tokyo, Santiago, Navassa and Christmas Island are out.

**Bbox** [112, -56, -105, 30], across the 180th meridian: Western Australia (112.9 E) to Easter Island (109.4 W), Macquarie Island (54.8 S) to Midway (28.2 N). Taken from the land's extent; not sized by measuring views.

**Range results:** 816 ranges in six groups (New Guinea 338,689 km², Australia 204,733, New Zealand 148,592, Melanesia 79,681, Polynesia 16,448, Micronesia 548 mapped), plus five ancestors (Eurasia, South-East Asia, the Malay Archipelago, GMBA's Oceania). `mountains.geojson` is 2.6 MB at Africa's simplification settings. No range overlaps another; no sliver needed fixing. Asia gains one range (Kita-Iō-jima); its other ranges, their colours and its peaks are unchanged (compared with the outputs before). North America's and South America's ranges change only by their top notes.

**Peaks.** GeoNames dumps for 18 countries and territories: 14 new (American Samoa, Australia, Fiji, Micronesia, Guam, the Northern Marianas, New Caledonia, New Zealand, French Polynesia, Papua New Guinea, the Solomon Islands, Vanuatu, Wallis and Futuna, Samoa), Indonesia, Japan, Chile and the United States already fetched. Wikidata: Africa's classes over Oceania's countries and territories (IDs from their ISO codes, P297), and five countries by box (`boxes`, as North America's United States): France over its Pacific territories, the United States over Hawaii, Micronesia and American Samoa, Indonesia over New Guinea's west, Chile over Easter Island, Japan over the Volcano and Ogasawara Islands. Snapshot: 28,425 items.

**Peak results** (first build): 9,836 peaks, 3,047 with a stated height (12,045 Wikidata items skipped as hills, ridges or ranges in GeoNames). `peaks.json` 4.5 MB, `peaks_map.json` (what the app loads) 1.4 MB. The highest of each group are the expected ones: Puncak Jaya (4,884 m) for New Guinea (the top entry, a grouping, has none, as on the other maps with several roots), Mount Kosciuszko for Australia, Aoraki / Mount Cook for New Zealand, Mount Balbi (Bougainville) for Melanesia, Mauna Kea for Polynesia and Hawaii, Mount Ruapehu for the North Island, Mount Ossa for Tasmania, Mont Orohena for the Society Islands, Silisili for Samoa, Terevaka for Easter Island. Easter Island's range and its two peaks have the same IDs on both maps. Kita-Iō-jima's range holds no peak. Unreviewed duplicates show at once, as on the other continents' first builds: the Carstensz group lists Puncak Jaya, Sumantri, Ngga Pulu, "Carstensz East" and "Osua Sukarno Timur" as New Guinea's five highest; Mauna Kea's list has Puʻuwēkiu, its summit, and Mauna Loa's "Mauna Loa Summit Cairn"; "Saint Mary Peak" and "St Mary Peak" (Flinders Ranges); Micronesia's highest is GeoNames' "Agrihan Stratovolcano - Fumarolic Activity". Not reviewed; the panel says so.

The build prints notes that some `name` entries in `peak_overrides.yaml` are "no longer needed" (Canaan Mountain, Brokeoff Mountain…). They are North America's entries, which this map sees because it reads the whole United States GeoNames file; the notes reflect this map's sources, not North America's, and are not a reason to delete the entries.

**Rivers.** Natural Earth lines touching the focus land, drawn from Natural Earth's zoom minus 2, as elsewhere. None traced from HydroRIVERS yet (its Australasia file, read for Asia, covers this map). Natural Earth's Australia supplement (`ne_10m_rivers_australia`) is not read. **River results:** 87 rivers (the Murray, Darling, Fly, Sepik, Waikato, Mamberamo, Clutha, Swan, Burdekin, Digul…); one unnamed line left out. The Wikidata snapshot covers 84 rivers and 916 tributaries. Seen, not reviewed: three lines have no Wikidata link and show Natural Earth's name (Baliem, "Motueka Left Branch", "Motueka Right Branch"); Hawaii and the Pacific islands have no Natural Earth river.

**Terrain.** As the other continents: Natural Earth outlines with at least 25% of their area on the focus land, Wikidata points on it with an article in a Wikipedia other than Cebuano's (`min_wikipedias: 1`). No reviewed entry was needed for the build to pass. **Terrain results:** 58 features, 17 outlined (the Great Sandy, Gibson, Great Victoria, Simpson, Strzelecki and Tanami deserts, the Nullarbor, the Barkly Tableland, the Kimberley Plateau, the Western Plateau, the Darling Downs, the Atherton Tableland, the North Island Volcanic Plateau, the Murray–Darling and Great Artesian basins, Fortescue Plains) and 41 points; 21 plains, 20 plateaus, 14 deserts, 2 basins, 1 salt flat; 3 linked to a GMBA range. Seen, not reviewed: the Barkly Tableland and the Kimberley Plateau are drawn twice (Natural Earth's outline has no Wikidata ID, and Wikidata's point is drawn beside it, as the Horn Plateau was in North America); Natural Earth spells the Nullarbor "Nullabor Plain"; the Great Artesian Basin is a groundwater basin, not a landform; "Fortescue Plains" is a playa outline (the Fortescue Marsh), shown as a salt flat; the Mamaku Ranges are drawn as a plateau, as Wikidata classes them; the Tirari Desert and the "Tirari-Sturt stony desert", a bioregion that holds it, are both drawn.

**Contested places** (`docs/naming.md`). Natural Earth's disputed areas in the extent are Swains Island (American Samoa, claimed by Tokelau), Wake (claimed by the Marshall Islands), Matthew and Hunter Islands (New Caledonia, claimed by Vanuatu), and Asian ones beyond the focus land. No range, river or plain or plateau lies on them, so no panel changes; no rule is written yet.

**Basemap.** 721 tiles, 2.5 MB, zooms 1 to 6, the relief fading out toward the bbox's edges where neighbouring land lies inside it (Borneo, the Philippines, Taiwan, Baja California; ADR 0014, stage 9). A first build stopped short of memory while Asia's peaks were rebuilt beside it (the strip's 0.9 GB array could not be allocated); built alone, it passed.

**App.** `app/src/region.ts` lists Oceania after North America. Six buttons no longer fit the 280 px tree in one row, so the switch is two rows of three (`styles.css`): Africa, Asia, Europe; South America, North America, Oceania.

**App results** (dev server, headless Chrome, 1600 × 950): Oceania's panel shows its six groups and top note, the map its six group names. New Guinea's panel shows Puncak Jaya (4,884 m), 888 peaks, its seven sub-ranges, and the map its ranges, peaks (Mount Wilhelm, Mount Victoria, Mount Bosavi) and rivers; Polynesia's frames Hawaii to Easter Island. The console's one warning, a peak icon asked for before it is loaded, shows on every continent. `npm run build` passes and copies the six continents.

**Tests:** `tests/test_oceania.py` (the roots, the focus land, the six groups under one top, Easter Island's range and peaks the same on both maps); the whole suite, 264 passed.

**The opening view (owner's choice, 2026-10-15).** Framed on the whole top extent, Western Australia to Easter Island and Campbell Island to Hawaii, the globe was centred in the mid-Pacific (about 180°, 12° S), with Australia and New Guinea squashed near its western edge. The owner chose to open on the main land instead. `top_frame` in `regions.yaml` names the roots the top entry is framed on (Australia, New Guinea, Melanesia, New Zealand); `gmba.py` writes them on the top entry as `frame`, and the app spans those children, not all of them, for the top entry's extent (`loadRegion` in `app/src/data.ts`). A `top_frame` naming anything but some of several roots stops the build. Polynesia and Micronesia frame themselves when picked. Checked (dev server, headless Chrome) at 1280 × 720, 1600 × 950 and 2560 × 1440: the opening view shows Australia, New Guinea, New Zealand and the Melanesian arc to Fiji; picking the top entry from a close-up of Australia lands on the same view. The other maps write no `frame`, so their views are unchanged.

Seen on the way, not fixed: a peak "Maungawhau / Mount Eden" (196 m; Mount Eden is a volcano in Auckland) is drawn on the Auckland Islands, 460 km south of New Zealand, and listed among their highest peaks.

## Not done in this stage

- No hand review: duplicate peaks, peaks drawn away from their summit, Natural Earth's river links, terrain kinds and duplicates.
- No rivers traced from HydroRIVERS; Natural Earth's Australia supplement not read (the owner chose to review it in a later stage, as North America's).
- The bbox is not sized by measuring views at several window sizes.

## Stage 2: the first hand review (2026-10-15)

The owner asked for the three peak and river items of stage 1's "Not done": duplicate peaks, peaks drawn away from their summit, Natural Earth's river links. Done in one session, by the methods of ADR 0014's stages 8, 10, 12 and 13, with the owner's earlier rules applied, not held again (one name on one top is one peak; two names at one point stay apart unless a source links them; qualified names stay apart; a mountain next to its own summit is merged, as Kilimanjaro; a range or group record beside its summit is dropped; the ridge rule; the slope rule). Copernicus GLO-30 was read at every candidate point (highest cell within 400 m; 150 m allowed above 4,000 m, where it reads New Guinea's summits low: Puncak Jaya 4,790 m). Plains, plateaus and deserts are not part of this stage.

### Duplicate peaks

Candidate pairs among all 9,836 peaks, across the 180th meridian too: one name or similar names (GeoNames' alternate names and every Wikidata label and alias compared) up to 3 km apart, any two records within 150 m, a range-like name beside a range's five highest, and Africa's rule for a massif next to its own summit (within 3 km and 40 m of a range's five highest, 1.5 km without a height); 847 pairs. English Wikipedia's article intros were read for the 134 items that have one. In `peak_overrides.yaml`, "Oceania, duplicate peaks": 139 `same_peak`, 8 `not_a_peak`, 21 `draw_at`, 13 `name`; 7 merges held for the owner (below).

- **Rounded points.** GeoNames' Australian, New Zealand and New Caledonian records often share points rounded to the minute: 319 pairs of different names at one point, mostly different peaks (Mount Lindsay, Abbotsmith, Kapular, Kapunda and Dowe at one point by Mount Kaputar). They stay apart (as Kreuzberg and Rauenberg, ADR 0011), unless GeoNames links the names: its older record lists the names of newer records made at the same point from the gazetteer's other names (Mount Remarkable with Wongyarra and Willowie, Mount Serle with Arta-wararlpanha, Couradda Mount with Gins and Grattai Mountain). 81 such pairs merged, with one name spelt two ways (Thackeray and Thickery, Micaligo and Michelago); 22 more pairs of one name up to 1.5 km apart are merged where one record's 400 m disc rises only toward the other's top or a knob under 30 m lies between them (Mount Walli, Mount Rhino, Gordons Knob).
- **A mountain next to its own summit:** Mauna Kea with Puʻuwēkiu (drawn at the cone; Puʻukea stays), Haleakalā with Puʻu ʻUlaʻula and Natural Earth's point 3.5 km off, Mont Temehani with Tefatua and Tefatoaiti (French Wikipedia), Mauna Loa with its summit cairn, Mount Buffalo with The Horn (drawn at The Horn), Mother Cummings Peak with Cummings Head, the West Maui volcano with Puʻu Kukui (English Wikipedia: its summit peak), Kakaramea with its massif's item.
- **Dual and former names** confirmed by a Wikidata alias or English Wikipedia: Mount Woodroffe and Ngarutjaranya, Pigeon House Mountain and Didthul, St Mary Peak / Ngarri Mudlanha, Mount Ningadhun and Castle Rock, Mount Coree and Pabral (four records, drawn at the one on the summit), Mount Gulaga and Mount Dromedary, Mont Puke and Natural Earth's "Mont Singavi", Bola and Wangore, Mount Obree and "Ghost Mountain" (named Mount Obree).
- **One volcano under several records:** GeoNames lists the Northern Marianas' volcanoes under descriptive names ("Active Stratovolcano Mount Pagan", "Dormant Sarigan Stratovolcano"); Manam, Anatahan and Mount Victory have second items with only Russian or German labels.
- **A Wikidata item without a GeoNames link beside a GeoNames record of its name,** beyond the build's 1 km for similar names: Temetiu and Mont Temeti, Mount Sarawaget and Mount Sarawaket (drawn at the item's point, on the top; Mount Bangeta stays apart), Bon Irau and Gunung Irau, Mont Tautuapae and Taatuapae.
- **Not peaks, dropped:** two island items filed as mountains (Agrigan Island, Aneityum), South Pagan's group record, the Watagan Mountains (a range, twice), Brown Mountain forest, Natural Earth's "Barrington Tops" point (the plateau's name).
- **Names** (`name`): the English or main name where the name rule picks a merged variant by item number (Governor Mountain, not Corrunbral Borawah; Mount Lambie, not Honeysuckle Hill), without a bracketed qualifier (Mount Gladstone, Mount Franklin), Puu Kukui for the West Maui volcano's peak.

**Held for the owner (7 merges, not applied):** the merges that rest on the reviewer's judgment rather than a source or an earlier rule. Mount Kurow and Mount Kohurau (Wikidata, no sitelinks), 108 m apart on one top: Kurow is thought to be the anglicised Kohurau, but no source links them (the owner merged such pairs in North America; asked here rather than assumed). Pago and Witori (no sitelinks): Pago is thought to be the young cone in Witori's caldera; English Wikipedia's Pago article does not say so. Pyramid Hill and Pyramid Mountain, 1.6 km apart, with a 21 m knob between them. Four pairs of one name whose records lie more than 1.5 km apart on one top: West Bluff (2.6 km), Blue Knob and Blue Nob (2.8 km), The Black Mountain and Black Mountain (1.7 km), Mount Perseverance and Perseverance Mountain (1.8 km). Recommended: merge all but Pago and Witori. **Decided (owner's decision, 2026-10-16):** as recommended; the six merged, each drawn at the record nearer the top by Copernicus GLO-30 (`draw_at`), Pyramid Hill and Pyramid Mountain under Pyramid Mountain, the record on the top (`name`), Mount Kurow under its English name, as North America's; Pago and Witori stay apart. (The Stockyard and Stockyard Mountain, 1.7 km apart, were held too, but once The Stockyard is drawn at its Wikidata point the build's own name rule joins them through a second Stockyard Mountain item; merged, with an entry saying so.)

### Peaks drawn away from their summit

| | Over 3 km | 2 to 3 km | 1 to 2 km |
|---|---|---|---|
| Peaks read (with a stated height) | 55 (40) | 88 (51) | 741 (300) |
| Already on their summit | 11 | 9 | 62 |
| Drawn at another record (`draw_at`), height fits | 21 | 37 | 181 |
| Drawn at Wikidata's point by the slope rule (no height) | 2 | 1 | 119 |
| Wrong links cut | 3 | 0 | 0 |
| No stated height, left | 13 | 36 | 322 |
| Still off their summit, no record on it | 6 | 5 | 54 |

Most moves are New Zealand peaks whose GeoNames point is rounded to the minute, often 500 m or more below the summit, while the bot-made Wikidata item's point is on it (Mount Pluvius, Evans Peak, Mount Doris, Julius Peak). Mount Bosavi, Sumantri, Mount Zeil, Mount Murchison, Cathedral Mountain and Mount Canobolas are drawn at Wikidata's point; Takuan Group at its item's, 206 m from GeoNames' Taraka Mountain (kept apart: two names). For peaks without a height, the slope rule is applied only where Wikidata's point is itself on a top (within 30 m of the highest cell within 400 m); 64 whose point is on a slope too are left.

- **Wrong links cut** (`not_same_peak`): Maungawhau / Mount Eden, Auckland's volcanic cone (196 m), was linked to GeoNames' Mount Eden on the Auckland Islands, 1,670 km south, and drawn there with Auckland's height (stage 1's "seen"); the GeoNames record stays, without the item. The two Victorian Mount Buggerys' items had their GeoNames links crossed (each item's point is the other record's); relinked. The Alpine Shire's shows 1,153 m, the other's height, which its GeoNames record repeats (Copernicus GLO-30: 1,608 m); no record gives another.
- **Shown height** (`show_height`): Temetiu shows GeoNames' 1,213 m, which Copernicus supports at the summit (1,254 m), not Wikidata's 1,190 m.
- **Left the map:** six peaks whose right point lies outside every range (Mount Toby, Te Atua, Taumatamaire, Ratamaroke, McIntosh, Mangapurupuru).
- **Checked after moving:** every moved peak was checked for another peak now drawn within 300 m. Granite Knob would have been drawn on Lees Knob's record and Diadem 106 m from the higher False Diadem; both placements were taken back. Benton Peak (1,823 m), now 45 m from GeoNames' Mills Peak (1,825 m), and Mount Richardson, 214 m from Mount Barton, are two names each and stay apart.
- **Seen, not changed:** Mount Bulla Bulla's Wikidata point lies exactly 2° of longitude from its summit (a typo; the peak is drawn on the summit); four names at one point with one height on Tanna (Ménélam, Lowébati, Fanavat, Arroboua, 373 m) and Puʻuanahulu Mountain beside Anahulu Mountain are kept by the rules; Grattai Mountain shows 1,412 m where Copernicus reads 1,061 m (English Wikipedia: 1,301 m); Mount Kapular and Kapunda at the rounded point by Mount Kaputar may be misspellings of it; Barrington Volcano (the extinct shield, 1,550 m) is listed among its range's peaks.

### Natural Earth's river lines

Every one of the 108 rows on the map was drawn on HydroRIVERS (the Australasia file, already in the manifest), with Wikidata's source and mouth points and Natural Earth's lakes, and checked by eye; in `river_overrides.yaml`, "Oceania": 6 relinks, 6 cuts, 2 rows dropped, 1 hidden fact.

- **Wrong links:** the "Dumaresq" line was linked to the Weir River, another tributary of the Macintyre; Natural Earth's Ohau line in Canterbury to the Ōhau of Horowhenua, 578 km away; Southland's Waiau to Canterbury's Waiau Uwha. Natural Earth's unlinked Baliem and Motueka Right Branch are linked.
- **Lines running on into other rivers, cut and given to them:** Natural Earth's "Avon" line, linked to the Swan, is the Avon above Walyunga; its Darling starts 124 km up the Barwon, its Barwon 157 km up the Macintyre, its South Esk runs 18 km down the Tamar, its Mackenzie 221 km up the Comet, its Roper 88 km up the Waterhouse. Its Lachlan runs on down the last 85 km of the Murrumbidgee, but passes 6.3 km from the confluence, beyond the 3 km a cut allows; left, and said in the panel's note (the Murrumbidgee is not drawn).
- **Lakes:** rows wholly in natural lakes are dropped (Taupō, Manapouri), as North America's were; rows through reservoirs are their river's course, as the Ord's through Lake Argyle, so the Ohau row in Lake Benmore below the Ōhau and Tekapo mouths is the Waitaki's (Wikidata's Waitaki source point).
- **Code, `rivers.py`:** the main file gives the Roper's two rows one ID, so a `split` entry on a repeated ID applies to the row its cut point lies on, and to exactly one (the other maps' rivers are unchanged byte for byte). A new `hide_fact` section hides a stated value that is wrong, with a note in the panel, as terrain.py does: Wikidata gives the Baliem 70 km, English Wikipedia 414 km, the drawn line 396 km.
- The river snapshot was fetched again (2026-10-15) for the new items (Avon, Comet, Waterhouse, Dumaresq, the Canterbury Ōhau, Baliem, Motueka Right Branch). Natural Earth's unnamed line from Lake Murray down the lower Strickland to the Fly stays left out.

**Results.** 9,675 peaks (9,836 before; 9,669 once the held merges were decided), 3,015 with a stated height (3,047); 375 drawn elsewhere than before (357 by the review of peaks away from their summit, the rest at the record a merge draws them at). 90 rivers (87 before): the Avon, the Comet and the Waterhouse added, the Weir and Horowhenua's Ōhau gone, the Dumaresq and Canterbury's Ōhau in their place. The other maps' peaks and rivers are unchanged byte for byte (rebuilt in memory and compared; `feature_ids.csv` gained only Oceania's rows). Tests: `tests/test_oceania_review.py`.

### Not done in this stage

- Plains, plateaus and deserts (the Barkly Tableland and Kimberley Plateau drawn twice, "Nullabor Plain", the Great Artesian Basin).
- Natural Earth's Australia river supplement and rivers traced from HydroRIVERS (the Murrumbidgee among them).
- Peaks without a stated height drawn within 1 km of Wikidata's point.

## Stage 3: plains, plateaus and deserts (2026-10-16)

The owner asked for the first item of stage 2's "Not done". All 58 features were read against Wikidata, GeoNames, Natural Earth's layers and English Wikipedia; the fixes are in `terrain_overrides.yaml`, "Oceania (ADR 0015, stage 3)". Four were the owner's decisions, asked in plain terms with a recommendation; the rest follow earlier rules.

- **Drawn twice** (`same`, as North America's Horn Plateau): Natural Earth's Barkly Tableland and Kimberley Plateau outlines have no Wikidata ID, and Wikidata's items, whose points lie inside them, were drawn again as points. Each is now one feature, the outline with the item's names, facts and country.
- **Outlines linked** (`wikidata`): the Darling Downs (Q1166361, "farming region of Queensland"; still a plain, Natural Earth's class, as the item's class is none of ours). Natural Earth's playa outline "Fortescue River Floodout", English name "Fortescue Plains", is the Fortescue Marshes (Q24185321, a wetland, its point inside the outline): linked and shown under the item's name, still a salt flat, dry most years (owner's decision; a seasonal lake was the other option). Natural Earth's names in other languages, which name the river or its floodout, are left out (`drop_langs`).
- **Misspelt:** Natural Earth's English name and Wikidata's English label are "Nullabor Plain"; shown as Nullarbor Plain, as Natural Earth's own NAME field, GeoNames and English Wikipedia spell it (`name`).
- **Summit heights given as the plateau's** (`hide_fact`, the owner's rule of ADR 0012 stage 6): the North Island Volcanic Plateau's 2,797 m is Mount Ruapehu's summit; the Great Papuan Plateau's 2,650 m is Mount Sisa's, a peak on its northern edge (English Wikipedia). Hidden, with a note.
- **Not drawn** (`drop`, owner's decision): the Ninety Mile Desert (Coonalpyn Downs, South Australia). Wikidata's point and GeoNames' (144 E, 36 S, rounded to the degree) lie in Victoria, about 350 km east; no cleared source gives its place, and none is estimated. Leaving it with a note was the other option.
- **Kept, with a note** (owner's decisions; dropping was the recommendation): the Great Artesian Basin, a groundwater basin, not a landform (a `type` entry carries the note; its type stays basin); the Tirari–Sturt stony desert, a WWF ecoregion that takes in the Tirari, Sturt Stony and Pedirka deserts, whose only point lies 5 km from the Pedirka Desert's.
- **Seen, not changed:** the Mamaku Ranges, which Wikidata classes as a plateau (also called the Mamaku Plateau, an ignimbrite plateau), stay a plateau linked to GMBA's range; Knobs Flat, Makerua Swamp (drained) and the Wakatipu Basin stay plains as Wikidata classes them; Sunset Country, mallee scrub, stays a desert; Natural Earth's German and Spanish names for the Kimberley Plateau are in capitals.

The Oceania terrain snapshot was fetched again (2026-10-16) for the two linked items; nothing else in it changed but the order of one Japanese item's classes. **Results:** 55 features (58 before), 17 outlined, 38 points; `feature_ids.csv` gained two rows, the linked items under their outlines' IDs. The other maps' terrain is unchanged (every entry is keyed on an Oceania item). Tests: `tests/test_oceania_review.py`.

### Not done in this stage

- Natural Earth's Australia river supplement and rivers traced from HydroRIVERS (the Murrumbidgee among them).
- Peaks without a stated height drawn within 1 km of Wikidata's point.
