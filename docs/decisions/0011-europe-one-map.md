# 0011 — Europe on one map, a third continent

- Status: accepted
- Date: 2026-09-29

## Context

Africa (ADR 0009) and Asia (ADR 0010) are built in stages from the same sources. The owner asked for Europe next. Europe raises questions of its own:

- **Where Europe ends.** Natural Earth lists all of Russia under Europe and all of Turkey, Cyprus and the Caucasus countries under Asia. The Asia map already takes Russia's Urals, Siberian and Far Eastern federal districts, and all of Turkey.
- **Countries that reach overseas.** Natural Earth's France includes French Guiana, Guadeloupe, Martinique, Réunion and Mayotte; the Netherlands the Dutch Caribbean; Norway Bouvet Island; Spain the Canaries; Portugal Madeira, the Selvagens and the Azores.
- **GMBA's grouping.** GMBA has a Europe group (12157) under Eurasia, with eight groups below it. It files the Urals under the Central and Northern Siberian Mountains (Asia's), the Caucasus under Western Asia (Asia's), Cyprus under Europe (on the Asia map), Iceland and the Faroes under the North Atlantic Islands, the Azores under the Macaronesian Islands (with the Canaries and Madeira, Africa's), and Svalbard, Jan Mayen, Bear Island, Franz Josef Land and Novaya Zemlya under the Arctic Ocean.

The owner's decisions (2026-09-29), each offered with alternatives:

1. **The Urals and the Caucasus whole on both maps**, as the same features, as Socotra is on Africa and Asia. Rejected: the Caucasus on both and the Urals on Asia only; both on Asia only (Elbrus would not be on the Europe map).
2. **Every outlying island group**: Iceland and the Faroes, the Arctic islands (Svalbard, Jan Mayen, Bear Island, Franz Josef Land, Novaya Zemlya), the Azores.
3. **East Thrace on both maps**: Turkey's European provinces also count as Europe. Rejected: on the Asia map only.
4. **The whole continent first**, as Asia's stage 1: every source, no new hand review. Rejected: with a first list of traced rivers; one slice (the Alps) first.

Proposed and not objected to: only Russia's European part (the complement of Asia's), Cyprus left on the Asia map, the Canaries and Madeira left on the Africa map, a third button in the app's continent switch.

## Decision

**Region `europe`** in `pipeline/regions.yaml`, built by the same steps as Africa and Asia.

**Top ranges.** `gmba_root` lists GMBA's Europe (12157), the Ural Mountains (12031), the Caucasus Mountains (12686), the North Atlantic Islands (14269: Iceland, the Faroes), Svalbard (11966), Jan Mayen (19108), Bear Island (19103), Franz Josef Land (19109), Novaya Zemlya (11679) and the Azores (14266; not the Macaronesian group, which holds Africa's islands). `gmba_exclude` leaves Cyprus (12887) out, and cuts it out of the outlines of Europe and the Mediterranean islands, whose mapped areas say so (ADR 0010). The top entry is "All of Europe", not "Europe": GMBA's own group below it has that name, and the breadcrumb would read "Europe › Europe". Its note says what it groups. Checked and left: GMBA's only range under Western Asia that touches Greece is the Bozburun Peninsula (Turkey's, with some Greek islets), which stays on the Asia map; the Aegean islands, Crete and the Dodecanese are under Europe.

**Shared ranges keep their IDs.** The Urals and the Caucasus, with every range below them, are the same features on the Asia and Europe maps: the GMBA step reused their internal IDs and added none for them (the ID file gained rows only for Europe's own ranges and the eight groups above the roots).

**Focus land** (`pipeline/features/focus.py`, three new settings, none used by the other regions):

- `clip`: a box the continent's countries are cut to. Europe's is [-32, 34, 180, 90]: everything west of the Azores or south of Gavdos (34.8° N, south of Crete) goes, which removes every overseas piece listed above, and the Canaries, Madeira and the Selvagens, which are Africa's.
- `without`: countries left out of the continent. Russia is left out and added back by province, so Europe's Russia comes from the same layer as Asia's and the two meet exactly.
- `provinces` now takes a list, and chooses provinces by their ISO 3166-2 code (`iso`) as well as by `region`. Russia: the Central, Northwestern and Volga regions (Natural Earth's "Volga" also holds the Southern and North Caucasian districts, and Crimea and Sevastopol, which Natural Earth files under Russia; Europe's land includes Crimea either way). Turkey: Edirne (TR-22), Kırklareli (TR-39), Tekirdağ (TR-59), Istanbul (TR-34) and Çanakkale (TR-17), whose `region` field is empty. With `largest_only`, only the largest connected piece is kept: Natural Earth already splits Istanbul province at the Bosphorus and Çanakkale at the Dardanelles, so Anatolia's side, Gökçeada and Bozcaada stay on the Asia map only. No cut line was drawn by hand.

Checked (`tests/test_europe.py`): Moscow, Kaliningrad, Perm, Orenburg, Sevastopol, Elbrus, Edirne, Fatih, Gelibolu, Reykjavík, Tórshavn, Longyearbyen, Jan Mayen, Franz Josef Land, Novaya Zemlya, Ponta Delgada and Gavdos are in; Yekaterinburg, Üsküdar, Çanakkale city, Gökçeada, Funchal, Las Palmas, Cayenne, Saint-Denis (Réunion), Willemstad, Bouvet Island, Nicosia, Tbilisi and Baku are out. Europe and Asia share East Thrace (about 2.5 square degrees) and nothing else but slivers of about 0.01 km² on the Georgian and Azerbaijani borders, where Natural Earth's countries and provinces differ slightly. Africa's and Asia's focus land, rebuilt with the new code, equals the previous one exactly.

**Ranges and basemap results** (first build): 1,899 ranges under the top entry, with 8 groups above them. `mountains.geojson` is 7.5 MB at Africa's simplification settings. The bbox is [-35, 30, 75, 83], the ranges spanning 31.3° W to 69° E and 34.8° N to 81.9° N: the app draws land beyond it pale, so it sets only where the basemap has relief. The basemap is 707 tiles, 7.6 MB, zooms 1 to 6.

**Peaks.** GeoNames dumps for 56 countries and territories: Europe's, with Svalbard and Jan Mayen, the Faroes, Åland, Kosovo, Gibraltar, the Isle of Man, Jersey and Guernsey on their own, plus Russia, Spain, Portugal and Greece (fetched for the other maps), and Georgia, Armenia, Azerbaijan and Turkey for the Caucasus and East Thrace. Without the last four, the Caucasus pairs reviewed for Asia would be found only in part, which stops the build as a likely typo. Wikidata: Africa's query (mountain, summit and five volcano classes) over 55 countries, whose IDs were found from their ISO codes (`P297`): Kosovo has one (Q1246). Svalbard's and Jan Mayen's peaks carry Norway, the Faroes' the Faroe Islands (checked 2026-09-29); the Netherlands is the country Q55, not the Kingdom.

**Reviewed pairs of other regions.** GeoNames and Wikidata records are read by country, and a country can reach another continent: Spain's GeoNames dump has the Canaries, and Wikidata gives France some peaks in Algeria (historical statements; the query matches any country not deprecated, ADR 0010 stage 6). So two reviewed pairs of the Africa map were found only in part (Roque de Taborno on Tenerife, Akouker in the Djurdjura), which stops the build. Such a pair is now skipped when every record found lies more than 0.1° from the region's ranges; such records are dropped after merging anyway. First tried and rejected: leaving out every record that far from the ranges before merging, as for Natural Earth's summits (ADR 0010). It changed the Africa map: Tat Ali's GeoNames point lies in the Danakil ranges and its Wikidata point outside them, so Tat Ali lost its Wikidata link.

**Peak results** (first build): 94,634 peaks, 56,619 with a stated height. `peaks.json` is 44 MB, `peaks_map.json` (what the app loads) 8.4 MB. The highest of each range are the expected ones (Elbrus 5,642 m, Mont Blanc, Narodnaya, Aneto, Galdhøpiggen, Musala, Mulhacén, Hvannadalshnúkur, Mount Pico, Newtontoppen), and unreviewed duplicates show at once, as on Africa's first build: the highest record in the Alps is "Central Pillar of Frêney" (4,810 m), a climbing route on Mont Blanc that Wikidata classes as a summit, above Mont Blanc (4,806 m) and two of its subsidiary points (Monte Bianco di Courmayeur, the Rocher de la Tournette); Mount Yamantau and Botev Peak are each two records, and massifs stand next to their own summits (Mount Pico and Piquinho, Öræfajökull and Hvannadalshnúkur). Not reviewed; the panel says so.

**Rivers.** Natural Earth lines touching the focus land, facts from a new Wikidata snapshot (158 rivers and 8,280 tributaries). `hydrorivers` is set (HydroRIVERS' Europe file, already downloaded for Asia) for gap-fill rivers whose mouths lie on Europe's land.

**Gap-fill rivers by the land their mouth is on.** A region's gap-fill rivers were those whose mouth segment lies in its bbox. With overlapping extents that is not the rule the owner set for Asia (a river counts only if its mouth is on the region's land, ADR 0010 stage 2): Europe's bbox takes in Turkey and the Middle East, whose rivers are in the same HydroRIVERS file. A region with focus land now takes the entries whose mouth segment lies within 0.05° of that land (the sources' coasts differ). Africa's and the Atlas's lists are unchanged. Asia's lost three rivers whose mouths are on European land, 5 to 6 km from Asia's, which the bbox rule had let in: the Mzymta (Sochi), the Veleka (Bulgaria) and the Kara (the Arctic end of the Urals). Every other Asian river is unchanged. Europe takes nine: those three, the Tundzha, Rezovska and Ergene of East Thrace (on both maps), and the Serebryanka, Ay and Ilek (on both maps: the Serebryanka's mouth segment touches Asia's land, the Ay's and the Ilek's lie 0.4 and 0.5 km from it, on the line with Sverdlovsk and Kazakhstan). The Ergene's lies 1 km from Asia's land, the Mzymta's 5.5 km (0.050°, the limit itself), the Kara's 6 km and the Veleka's 6.5 km.

**River results:** 165 rivers, 156 from Natural Earth and 9 traced, among them the Volga, Danube, Rhine, Dnieper, Don, Ural, Pechora, Northern Dvina, Vistula, Elbe, Loire, Thames, Tagus, Po and Rhône. Five unnamed Natural Earth lines are left out. Seen, not reviewed:

- Natural Earth draws five canals as rivers: the Caledonian, Moscow, Volga–Don and White Sea–Baltic canals and the Ferenc Canal. Africa's Suez and Ismailiya canals were dropped by reviewed entries (`river_overrides.yaml`).
- Lines without a Wikidata ID show Natural Earth's name, and two have lost their "ä": "Lule lv" and "Stora Lule lv" (the Lule älv). "Sane" is also unlinked.
- The Terek is not drawn: Natural Earth has no line for it.
- The Tobol is drawn whole: its Natural Earth line touches Orenburg province.

**Ceuta and Melilla.** Natural Earth's Spain includes them, and the `clip` box keeps them (north of 34° N). Checked after the first build: Ceuta is on Europe's land and not on Africa's, Melilla on both (within 2 km of Morocco). On the Africa map they were already washed out, as Spain's. Not changed; left for the owner.

**Terrain.** As Asia: Natural Earth outlines with at least 25% of their area on the focus land, Wikidata points on it with at least 2 sitelinks; the stricter rule chosen for Africa (an article in a Wikipedia other than Cebuano, ADR 0009 stage 4) is not set. It would take out three points: Llanos de Líbar, Fellaheiði and the Hautes Chaumes of Moussey. The Wikidata snapshot has 3,625 items. No item is outlined in both Natural Earth layers, so nothing stopped the build. Result: 376 features, 13 outlined (the North European Plain, Great Hungarian Plain, Pontic–Caspian steppe, Caspian Depression, Central Russian and Volga Uplands, Massif Central, Finnmarksvidda and others) and 363 points (the Po Valley, Pannonian Basin, East European Plain, Meseta, Swiss Plateau…); 187 plateaus, 179 plains, 10 deserts; 11 linked to a GMBA range (the Massif Central, the Meseta, the Transylvanian Plateau, the Highlands of Iceland…). Seen, not reviewed: Slavonia (a region) and Fagradalsfjall (a volcano) are classed plain and plateau; the North European Plain and the North German Plain overlap; the Caspian Depression is on both maps.

**App.** `app/src/region.ts` lists Europe after Africa and Asia; the switch shows three buttons. Nothing else in the app changed: the build copies every listed continent's outputs, and the map credits HydroSHEDS because Europe has traced rivers.

**App results** (dev server, headless Chrome, 1600 × 950): from the click, Europe's panel shows in 0.7 s. Europe opens framed on the whole continent, from the Azores to Novaya Zemlya and Franz Josef Land, with the land beyond the bbox drawn pale; the basemap's straight east edge shows beyond the Urals, as Asia's west edge does. Drilling into the Caucasus Mountains shows the breadcrumb "All of Europe › Caucasus Mountains", Elbrus (5,642 m) as the highest point, the Russian side in full colour and the Georgian side washed out.

## Consequences

- The other maps are unchanged by the shared-code changes, except Asia's three rivers above: Africa's and Asia's focus land were rebuilt and are equal to the previous; the Atlas's, Africa's and Asia's gap-fill lists compared entry by entry; Asia's rivers rebuilt (only the three gone); the Atlas's, Africa's and Asia's peaks rebuilt and compared byte for byte.
- The ID file stays append-only; the Urals and the Caucasus keep one internal ID each.
- The notes in the panel for peaks, rivers and terrain say Europe is not reviewed yet (`regions.yaml`).
- Later stages, as for Africa and Asia: duplicate peaks (Mont Blanc's first); the five canals and the unlinked river lines; rivers Natural Earth lacks (the Terek, and many smaller ones), traced from HydroRIVERS; terrain classes and duplicates; the stricter rule for terrain points (a real Wikipedia article, ADR 0009 stage 4), which the owner chose for Africa only.
