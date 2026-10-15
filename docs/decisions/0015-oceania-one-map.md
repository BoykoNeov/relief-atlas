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
