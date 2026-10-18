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

**Gap-fill rivers by the land their mouth is on.** A region's gap-fill rivers were those whose mouth segment lies in its bbox. With overlapping extents that is not the rule the owner set for Asia (a river counts only if its mouth is on the region's land, ADR 0010 stage 2): Europe's bbox takes in Turkey and the Middle East, whose rivers are in the same HydroRIVERS file. A region with focus land now takes the entries whose mouth segment lies within 0.05° of that land (the sources' coasts differ). Africa's and the Atlas's lists are unchanged. Asia's lost three rivers whose mouths are on European land, 5 to 6 km from Asia's, which the bbox rule had let in: the Mzymta (Sochi), the Veleka (Bulgaria) and the Kara (the Arctic end of the Urals). Every other Asian river is unchanged. Asked, the owner chose to keep the Mzymta and the Veleka on the Europe map only, and to draw the Kara, the classic boundary river between the continents, on both, as the Urals are (rejected: all three on Europe only; all three on both). A gap-fill entry can now name other maps it is drawn on (`also_on`); the Kara's names Asia, and it is back on the Asia map under its old ID, unchanged but for its note. Asia has 294 traced rivers. Europe takes nine: those three, the Tundzha, Rezovska and Ergene of East Thrace (on both maps), and the Serebryanka, Ay and Ilek (on both maps: the Serebryanka's mouth segment touches Asia's land, the Ay's and the Ilek's lie 0.4 and 0.5 km from it, on the line with Sverdlovsk and Kazakhstan). The Ergene's lies 1 km from Asia's land, the Mzymta's 5.5 km (0.050°, the limit itself), the Kara's 6 km and the Veleka's 6.5 km.

**River results:** 165 rivers, 156 from Natural Earth and 9 traced, among them the Volga, Danube, Rhine, Dnieper, Don, Ural, Pechora, Northern Dvina, Vistula, Elbe, Loire, Thames, Tagus, Po and Rhône. Five unnamed Natural Earth lines are left out. Seen, not reviewed:

- Natural Earth draws five canals as rivers: the Caledonian, Moscow, Volga–Don and White Sea–Baltic canals and the Ferenc Canal. Africa's Suez and Ismailiya canals were dropped by reviewed entries (`river_overrides.yaml`).
- Lines without a Wikidata ID show Natural Earth's name, and two have lost their "ä": "Lule lv" and "Stora Lule lv" (the Lule älv). "Sane" is also unlinked.
- The Terek is not drawn: Natural Earth has no line for it.
- The Tobol is drawn whole: its Natural Earth line touches Orenburg province.

**Ceuta and Melilla.** Natural Earth's Spain includes them, and the `clip` box keeps them (north of 34° N). Checked after the first build: Ceuta was on Europe's land and not on Africa's (washed out there, as Spain's), Melilla on both only because it lies within 2 km of Morocco. Asked, the owner chose to put both on both maps, as East Thrace is (rejected: as they were; Africa only). Africa's focus land adds them as Spain's provinces ES-CE and ES-ML. On the Africa map only the wash over the land changed; its rivers and terrain were rebuilt and are byte for byte the same.

**Terrain.** As Asia: Natural Earth outlines with at least 25% of their area on the focus land, Wikidata points on it with at least 2 sitelinks; the stricter rule chosen for Africa (an article in a Wikipedia other than Cebuano, ADR 0009 stage 4) is not set. It would take out three points: Llanos de Líbar, Fellaheiði and the Hautes Chaumes of Moussey. The Wikidata snapshot has 3,625 items. No item is outlined in both Natural Earth layers, so nothing stopped the build. Result: 376 features, 13 outlined (the North European Plain, Great Hungarian Plain, Pontic–Caspian steppe, Caspian Depression, Central Russian and Volga Uplands, Massif Central, Finnmarksvidda and others) and 363 points (the Po Valley, Pannonian Basin, East European Plain, Meseta, Swiss Plateau…); 187 plateaus, 179 plains, 10 deserts; 11 linked to a GMBA range (the Massif Central, the Meseta, the Transylvanian Plateau, the Highlands of Iceland…). Seen, not reviewed: Slavonia (a region) and Fagradalsfjall (a volcano) are classed plain and plateau; the North European Plain and the North German Plain overlap; the Caspian Depression is on both maps.

**App.** `app/src/region.ts` lists Europe after Africa and Asia; the switch shows three buttons. Nothing else in the app changed: the build copies every listed continent's outputs, and the map credits HydroSHEDS because Europe has traced rivers.

**App results** (dev server, headless Chrome, 1600 × 950): from the click, Europe's panel shows in 0.7 s. Europe opens framed on the whole continent, from the Azores to Novaya Zemlya and Franz Josef Land, with the land beyond the bbox drawn pale; the basemap's straight east edge shows beyond the Urals, as Asia's west edge does. Drilling into the Caucasus Mountains shows the breadcrumb "All of Europe › Caucasus Mountains", Elbrus (5,642 m) as the highest point, the Russian side in full colour and the Georgian side washed out.

## Stage 2: Mont Blanc's top record, duplicate peaks, canals, broken river names, the Terek, Crimea (2026-09-29)

The owner asked to fix five items of the first build: Mont Blanc's top record, duplicate peaks, the canals, the two Swedish names without their "ä", the Terek, and Crimea's naming ("Crimea is Crimea").

**Canals.** Six Natural Earth rows, five canals, are dropped in `river_overrides.yaml`: the Caledonian Canal (its cut between Loch Lochy and Loch Linnhe), the Ferenc Canal (Natural Earth's "Ferenc Csatorna", the Danube–Tisa–Danube system in Bačka), the Volga–Don Canal (two rows), the White Sea–Baltic Canal and a 2 km row of the Moscow Canal. The Moskva and the Volga lose them as children; Wikidata still lists the Moscow Canal among the Moskva's tributaries, as a name only.

**Lines without a Wikidata link.** Natural Earth drew seven, under its own names; three had lost a letter. Each is relinked by a reviewed entry, and its mouth point checked against Wikidata's:
- "Lule lv", "Stora Lule lv" and its centreline across Stora Lulevatten: the Lule River (Q857676), drawn as one river. Stora Luleälven (Q955159, 3 sitelinks) ends at Vuollerim, 50 km above where Natural Earth's upper line ends, so the line is not that river alone; the Lule River's stated 450 km includes it. Natural Earth's line stops 20 km short of Luleå.
- "Tornelven" is the Torne River (Q121538), "Sane" the Saône (Q187834), "Luirojoki" the Luiro (Q1519449). The Muonio now nests under the Torne and the Doubs under the Saône.
- "Drau" is not the Drava, which has its own line: it lies in Iceland and continues Natural Earth's Þjórsá line upstream. HydroRIVERS' path from its upper end to the Þjórsá's mouth runs along all of it (212 km; Wikidata says 230 km), so it is relinked to the Þjórsá. Relinking would have given the Þjórsá the "Drau" feature's ID, the lower of the two; `moved_from: unlinked` keeps the Þjórsá's own. The Þjórsá now shows from zoom 3, as the "Drau" line did (Natural Earth ranks it 6).
Two old IDs (the two Lule lines' features) became one feature; neither had a Wikidata link, so no river lost its ID.

**The Terek** is traced from HydroRIVERS (Wikidata's source point in Georgia below Kazbek, the mouth segment into the Caspian 1.4 km from Wikidata's mouth point; 617 km, Wikidata 623 km; checked by eye). Following the larger branch upstream would turn off at the Malka's mouth, which Wikidata's point for the Malka confirms. No Natural Earth line runs along it. It is on the Europe map only: its mouth is in Dagestan, and Asia's land is Russia's Asian federal districts. The Europe river snapshot was fetched again for the new items (3.8 MB); the other changes in it are Wikidata's own edits (coordinates listed in another order, two tributaries now labelled in English: the Morobbia and the Gurk).

**River result:** 159 rivers, 149 from Natural Earth and 10 traced.

**Crimea.** The owner's policy is written in `docs/naming.md`: the panel's "Countries" line says "Crimea", not Russia or Ukraine, where a source names either country only because of the part of the feature in Crimea; features that also lie in that country elsewhere keep it; nothing is added to a list that names neither. Crimea's land is Natural Earth's provinces UA-43 (Crimea) and UA-40 (Sevastopol). `pipeline/features/naming.py` applies it where the mountain, river and terrain steps write countries. A sliver (under 10 km² of an outline or 1 km of a line) does not count as lying in a country: the sources' coasts differ. A share was tried first and rejected: GMBA's Europe group has only 0.8% of its area in Russia outside Crimea (6,400 km² on the Kola Peninsula), and it lost Russia. On the Europe map two features change: the Crimean Mountains (GMBA: UKR) and the Southwestern Plain (Wikidata: Ukraine, Russia). The Europe group, the East European Highlands and the Pontic–Caspian steppe also reach Crimea and keep their lists. The Atlas's, Africa's and Asia's ranges, rivers and terrain were rebuilt and are byte for byte the same.

**Peaks: Mont Blanc's top record.** "Central Pillar of Frêney" (Q102174232) is a rock pillar and climbing route on Mont Blanc's south face that Wikidata classes as a mountain and gives Mont Blanc's own height (4,810 m); it was the Alps' highest record. It is dropped (`not_a_peak`). A scan of the names of peaks with heights for climbing words (pillar, spur, couloir, arête, ridge, route and their French, Italian and German forms) found no other route with a borrowed height; crêtes, Grate and Wände are named tops in the sources and stay. The review below found a few more non-summits filed as peaks: a path (Droga Jordana on Lomnický štít), a gully (Żleb Karczmarza), two saddles by Rakytov, a boundary stone (Perdigueroko Mugarria), a cave and vent (Algar do Carvão), a volcanic field (Olot), a cairn (Carn an Truagh) and "the geographic centre of the Basque Country"; all dropped.

**Peaks listed twice.** Reviewed as Asia's stage 3: pairs in which one record is among the five highest peaks of a range, within 3 km and 40 m of height (or 1.5 km where one has no height), and every Natural Earth elevation point that matched no other record. That was 3,462 pairs, four times Asia's, because the Alps, Pyrenees, Carpathians and Dinarides have many named tops close together; all were read. Names in scripts or languages the app does not show (187 records) were read from Wikidata's labels during the review. Found:
- One peak in two sources, spellings, languages or scripts: Botev Peak, Carè Alto, Mädelegabel, Spalla and La Spedla (the Bernina's south summit in Italian and Romansh), Ochi, Retezat (four records), Punta Penia (three), Norwegian and Sami names at one point (Nasa Mountain and Násavárri, Ølfjellet and Uvbbagájsse), Latin and Cyrillic pairs in Bulgaria and North Macedonia, Wikidata items labelled only in Slovak, Polish or Basque beside GeoNames' records.
- A mountain beside its own summit: Öræfajökull with Hvannadalshnúkur, Mount Pico with Piquinho, Mount Ida with Timios Stavros, Babia Góra with Diablak, Hoher Meissner with Kasseler Kuppe, Vitosha with Cherni Vrah, Tymfi with Gamila, Snøhetta with Stortoppen, Novaya Zemlya's highest point three times (Mount Kruzenshtern, Gora SGE, Natural Earth's Gora Sedova).
- Ranges and massifs filed as peaks at their summit's point or height (Ciucaș Mountains, Sierra del Jobo, Mokra Planina, Macizo de la Maladeta, Kučaj Mountains…): merged where GeoNames puts the massif's name at the summit's point and height, as Asia's, and dropped where the record is the range itself, as Asia's Guancen Mountains.
- Kept apart: named summits of one mountain (Piz Bernina and La Spedla, Maglić and Crnogorski Maglić, Dufourspitze, Grenzgipfel and Dunantspitze, Petite and Grande Bosse, Mount Mézenc's two summits), and different names at one point where nothing showed them to be one mountain (Niederer Dachstein and Mitterspitz, Lizumer Reckner and Geier).

309 merges and 52 drops (59 records) in `peak_overrides.yaml`.

**GeoNames records far from their summit.** Wikidata links some items to a GeoNames record far away, and a merged peak is drawn at its GeoNames record. Where another record gives the summit, the far one is dropped and the item joined to the right one: Mount Yamantau (its GeoNames record 66 km away; not found by the 3 km review, but named in the first build's notes), Torre Cerredo (5.9 km), Trevinca (2.4 km), Pico Espadán (2.2 km), Snježnik (1.7 km), Mount Helicon (1.1 km from Paliovouna, its summit). Trevinca's second record had also carried Peña Trevinca Norte (2,041 m, a separate summit 1.7 km away) through the same-name rule; it stays joined, because the ID file cannot split one feature in two without a decision (ADR 0004; made in stage 3, `<source>_apart`, but Trevinca was not revisited).

**Where a merged peak is drawn**, as in Asia: every merge that moved a peak more than 1 km was measured (38 peaks did; the largest are Yamantau and Torre Cerredo, both onto their summits). Where GeoNames' model height at the new point lay far below the summit, the merge was replaced by dropping the badly placed record (Leaota, Venjetindan, Alatjåkko, Bogdan, GeoNames' "Orjen", the two Monte Argentario records) or taken out (Jadovnik, Puech de l'Escournadouyre). The rest move onto points within about 300 m of the summit's height. Merging Natural Earth's and GeoNames' "Halti" into Ráisduottarháldi was taken out: those records stand on Finland's lower top (Natural Earth names it Haltiatunturi), so the merged peak moved there; the three records stay as in the first build.

**Further runs.** Merging changes which peaks are a range's five highest. A second run found 166 pairs not read before, ten of them duplicates (Penteleu, Vezhen, Añelarra, Lochen and Lochenstein, Düssi and Düssistock…); a third found 6, none.

**Peak results:** 94,259 peaks (375 fewer), 56,398 with a stated height. The highest of each range checked above stay the expected ones: Mont Blanc (4,806 m) tops the Mont Blanc Massif, Botev Peak, Musala, Vihren, Bobotov Kuk, Hvannadalshnúkur and Mount Pico are one record each. Merged peaks show the name of their best-known Wikidata item, read one by one; five changed spelling (Årjep Saulo, Duolbagáisá, Ippočohkka, Veliki Bat, Gora Okat’yeva).

**Other maps.** `peak_overrides.yaml` is shared. The Atlas's and Africa's peaks were rebuilt and are byte for byte the same. Asia's change as intended: Mount Yamantau is one peak at its summit, under the internal ID of GeoNames' Gora Yamantau (the lower of the two; the old Mount Yamantau feature's ID is no longer used), Kabargin Oth Group is dropped, and seven peaks nearby get a new first zoom.

**Seen, not fixed:** 58 of the ranges' highest peaks are drawn more than 3 km from their Wikidata point, 22 of them where GeoNames' model height shows the drawn point is off the summit: Mytikas, Olympus's summit, 236 km away (at a point 325 m high); Sveti Jure, Biokovo's summit, 33 km; La Torrecilla 88 km; Pirin 38 km; Pushkin Peak (Caucasus) 7 km. Each needs its right record found, as for Yamantau. Some peaks show a Chinese or Cyrillic name where their item has no English label (Reifhorn as 賴夫山, Streichkopf, Rostotska), and one is named "Category:Seespitz (Koralpe)", a Wikimedia Commons label. (Both done in stage 3, below; four peaks are still drawn off their summit.)

## Stage 3: peaks drawn far from their summit, names in another script (2026-09-30)

**The review.** Each of the 58 ranges' highest peaks drawn more than 3 km from its Wikidata point was read, with the heights at every candidate point read from Copernicus GLO-30 (the highest cell within 400 m). GeoNames' own model height is an average over its cell and runs low on sharp summits, so it could not settle which point is the summit. The DEM tiles were read over the network, window by window, as a review aid only: nothing is downloaded or drawn from them, so there is no manifest entry; Copernicus DEM is cleared in `docs/licensing.md`. Three causes were found:
- **Wikidata links an item to a GeoNames record of another mountain with the same name**, and the merged peak was drawn there: Mytikas, Olympus's summit, to two hills called Mýtikas near Athens (229 and 236 km), Pico de la Cruz in Biscay to one in Murcia (553 km), Puig de les Bruixes on Mallorca to one in the Pyrenees (313 km), Sveti Jure on Biokovo to one above Split (33 km), and 13 more (Colle La Croce, Monte Monna, Zwölferkogel, Digerkampen, Tagweidkopf, Midtiklumpen, Treskavica, Lysec, Coll de Redó, Galmihorn, Puig dels Llops, Sarajevo's Ozren, Monte Chiavino). A new entry, `not_same_peak`, keeps such records apart: the build never joins its first key directly to the others, and stops if other records still join them into one peak. Where the right summit record exists, the item is joined to it (`same_peak`): Mytikas to Mount Olympus (shown as Mount Olympus, the best-known item, as Kilimanjaro), Treskavica to Đokin Toranj, Sarajevo's Ozren to Bukovik, Midtiklumpen to Åakerebahke (its Southern Sami name), and others.
- **GeoNames' point is off the summit**, often rounded to whole minutes, while Wikidata's is on it. A new entry, `draw_at`, draws the peak at one of its other records: 15 peaks (Große Steinwand, Haldde, Pushkin Peak, Södra Sytertoppen, Viglen…).
- **A range or massif filed as a peak** with its summit's height at a point far below it: "Pirin", "Párnonas Óros", "Blefjell", "Monti Picentini"; and copies with a mistyped coordinate: Karlhöhe's GeoNames record exactly one degree south, La Torrecilla's 88 km east. Dropped (`not_a_peak`), with their Wikidata items where those carried nothing else.

14 merges, 10 records dropped, 17 `not_same_peak` and 15 `draw_at` entries in `peak_overrides.yaml`. Each move changes which peaks are a range's five highest, so both reviews were run again: the 3 km review found three more (Viglen, Mount Othrys, Lertjønnkollen, whose Wikidata item is labelled only in Nynorsk and was drawn unnamed) and, after those, Monte Plauris; the duplicate-pair review of stage 2 found one pair not read before (two summits in the Monti Picentini, 1,599 and 1,565 m in the DEM, kept apart).

**Result.** 22 of the 58 are still drawn more than 3 km from their Wikidata point. For 18 the DEM puts the drawn point on the summit (within 60 m of the stated height) and Wikidata's point off it (Storenga 73 km, Ristačohkka 19 km, Monte Calvo, Mount Tomorr, Vezzana…). Four are drawn off their summit, and no record in any source lies on it:
- Džini Beg (2,610 m) is drawn where the DEM has 2,052 m at most. Wikidata's point, 5 km north, has 2,514 m, and it is Skakalo Peak's point too (2,494 m, 130 m away).
- Kolsvikfjellet (800 m) is drawn at 677 m; Wikidata's point is rounded to whole minutes and lies beside another mountain (Skråavantjahke).
- Presolana (2,521 m) and Tymfi (2,497 m, merged with Gamila in stage 2) are drawn 280 and 500 m below their summits; Wikidata's points are no better.
They stay as they are: a point is never estimated. The 22 ranges whose highest peak changed were checked the same way; each new highest peak lies within 60 m of its stated height in the DEM (Megala Tourla for Parnon, Cervialto for the Monti Picentini, Ruen and Ograzhden for the ranges "Pirin" had topped, Veliki Kabal, Stuhleck…). El Pla del Prat, which now tops two Catalan ranges, is a flat-topped summit (1,316 m, the DEM's 1,321 m within 400 m), not a plain.

**IDs.** A record cut off by `not_same_peak` becomes a feature of its own, but in the ID file its key, and the keys of records joined to it (such as the Bavarian Tagweidkopf's own Wikidata item), named the feature it was wrongly part of. That feature keeps its ID with the first key; the others are filed anew under `geonames_apart` and `wikidata_apart` (18 features, 22 lines, appended). This is the decision stage 2 said was missing to split one feature in two (ADR 0004); Trevinca's pair was not revisited. Where a merge joined two features, the lower ID is kept, as in stage 2: Monte Plauris now has Monte Soreli's.

**Names.** Without an English label, a peak now shows a label in the Latin script before one in another script, still in the snapshot's order (Reifhorn, not 賴夫山; Chastelendossen; Picacho de la Sierra de Cabra), and a Wikimedia Commons page title ("Category:…") is not read as a name. Nothing is transliterated: a peak labelled only in Cyrillic keeps it. 46 Europe peaks were renamed, 37 of them from Chinese. The Latin label is sometimes lowercase French ("mont Vinaigrier", "mont Mimat", "roc du Taurupt") or keeps Wikipedia's disambiguation ("Falkenfluh (Oberdiessbach)", "Schwarzkogel (Rosaliengebirge)", as the English "Ruen (peak)" did before); not fixed.

**Peak results:** 94,258 peaks, 56,395 with a stated height; 25 moved, 197 get a new first zoom.

**Other maps.** The Atlas's, Africa's and Asia's peaks were rebuilt and compared peak by peak. No ID changed and no range's highest point changed on any of them. The Atlas: six peaks named in Arabic now show their French or Latin-script label (djebel Chouabine, Jbel Mghila…); Africa: the same five that are on its map, plus Falaise de Tambaoura and Marojejy (from Cyrillic). Asia: Pushkin Peak moves 6.9 km onto Dykh-Tau's east ridge (the Caucasus is on both maps; two peaks nearby get a new first zoom), Chorten Nyima and Monte Ptysh get Latin names, and two Japanese peaks named "Category:Mount Anbo (Gifu)" and "Category:Mount Kengyo" are now unnamed, since the snapshot keeps no other label for them.

## Stage 4: lesser peaks drawn far from their summit (2026-09-30)

**The review.** 213 Europe peaks were drawn more than 3 km from their Wikidata point; 22 are ranges' five highest, decided in stage 3. The other 191 were read the same way: Copernicus heights at the drawn point, at Wikidata's point, at each GeoNames record the item links, and at the peak records near Wikidata's point. 32 were drawn on their summit already, 76 have no stated height, and in 83 the drawn point is off the stated height by more than 60 m. The rules, in order:
- **Drawn on the summit** (within 60 m of the stated height): left, whatever Wikidata's point says (Bolshoi Tkhach, Col Visentin, Alluitz…).
- **Wikidata links the item to another mountain with the same name** (a record with its own height that the DEM confirms at its point, or more than 10 km away): cut apart (`not_same_peak`), and the item drawn at its own point. Gamskarspitze in the Karwendel was drawn at one in the Hohe Tauern, 180 km east; Rosseck 107 km off, Markovo Kale at Vranje at one in North Macedonia, 119 km south; Pian della Regina 330 km; the Simplon's Wasenhorn (3,246 m) at a Wasenhorn of 3,447 m, 26 km north. Where the right record sits at Wikidata's point, the item is joined to it (`same_peak`): the two Birehubels, each linked to the other's record 22 km away, swap; Malyovitsa, Vidojevica, Pic Turbat, Montcau and others. Wasenhorn now also takes Punta Terrarossa, its Italian name (a second Wikidata item, same height, 30 m away).
- **The same mountain, GeoNames' point off the summit** (rounded to whole minutes, no height or a copied one) within about 10 km, or with the same height: drawn at Wikidata's point (`draw_at`): Feuerkogel, Semnoz, Monte Adone, Singitjåkko, Store Lauvhøi and others; or at another GeoNames record of the item's (Schwarzenberg, Sinacher Gupf).
- **No stated height, and Wikidata's point rounded to whole minutes**: most such items are bot copies of an old GeoNames point (Lsjbot's Q31… and Q34… items), so neither point is better; left. Drawn at Wikidata's point only where GeoNames' point is rounded and on a slope and Wikidata's is precise and on a local top (Brunstadhornet, Monte Scarafano, Punta Cupetti).
- **Copies**: a Mislkopf record exactly one degree south of the summit, and a Hochbuchberg item whose own GeoNames record is a hill (as for any such item), dropped (`not_a_peak`).

21 merges, 2 records dropped, 50 `not_same_peak` and 35 `draw_at` entries in `peak_overrides.yaml`. Both reviews were run again after each rebuild. The 3 km review found nothing new. The duplicate-pair review of stage 2 found three pairs not read before, all from this stage's moves: Puig d'Alp beside Cap del Serrat Gran and Puig de la Mena (other names, 2,402 and 2,413 m, 1.3 and 1.6 km away; kept apart), and Großer Hochkasten beside Feuertalberg, 430 m apart. Feuertalberg's new point is right (a top of 2,390 m in the DEM); Großer Hochkasten was drawn at GeoNames' point on its slope (1,964 m), 2 km from Wikidata's point on its summit (2,386 m), and is now drawn there. It had been under the 3 km bar.

**Result.** 127 Europe peaks are still drawn more than 3 km from their Wikidata point, 22 of them ranges' highest (stage 3). Of the 105 others, 27 are drawn on their summit and 67 have no stated height (left by the rule above). Eleven are drawn where the DEM is more than 60 m from the stated height and no record in any source matches it: Blankaspitze, Hochturm, Maja e Harapit, Corno Baitone, Sllivë, Gora Zadnyaya Belalakaya, Sinanitsa (Wikidata gives 2,378 m, GeoNames 2,516 m), Kjerkfjellet and Guølvienčakke (stated 997 and 1,148 m; the DEM has 1,293 and 1,329 m where they are drawn and more at Wikidata's points, so their stated heights may be what is wrong), Hinterer Brunnenkogel (Wikidata's point is on Vorderer Brunnenkogel's summit), and Montagne de l'Épine, a ridge drawn on its high part (1,427 m in the DEM) while its Wikidata item gives a lower part (1,038 m). Pian della Regina's Wikidata item, now apart, is drawn at its own point, which the DEM puts 800 m below its stated height (2,473 m); Kobilica and Vrtop are one summit listed twice. None changed: a point is never estimated.

**Not reviewed: peaks 2 to 3 km from their Wikidata point.** 220 peaks, 171 with a stated height, 48 of them among a range's five highest (Kebnekaise, Mount Ainos, Gramos, Newtontoppen, Krafla…). Großer Hochkasten shows the band holds real errors. Reviewing it is the owner's decision. (The owner chose to; done in stage 5, below.)

Four peaks joined a range's five highest in this stage (Puig d'Alp, Pointe de la Terrasse, Torreta de l'Orri, Visokia Kartal); each is drawn within 60 m of its stated height in the DEM.

**IDs.** A key that `not_same_peak` cuts off gets a new ID only if it was part of the first key's feature. One already filed under another feature's ID keeps it: Zwölferkogel, cut apart from Elferkogel, keeps f203420, where the stage 3 rule would have given it a new one. Kjerringberget's entry lists GeoNames' record first, since that is the peak drawn and it keeps the ID; the Wikidata item near Trondheim, 711 km south, is cut off. 20 IDs went in merges (the lower one kept); 46 features are new (56 lines under `geonames_apart` and `wikidata_apart`, 2 more for the Birehubel swap, appended).

**Peak results:** 94,284 peaks, 56,401 with a stated height; 76 moved, 4 renamed (Gora Karivkhokh as Kariukhokh, Pic de Turbat as Pic Turbat…), 4 displayed heights changed (Pic Turbat 2,731 → 3,028 m, Cim de l'Ortigar 2,455 → 2,748 m, Cima Mughera 1,161 → 1,272 m, Aiguilles de Chabrières now 2,420 m), 304 get a new first zoom. No range's highest point changed.

**Other maps.** The Atlas's and Africa's peaks were rebuilt and are unchanged. Asia's differ only where the Caucasus is on both maps: Kariukhokh and Bolorkond merged as on Europe's map (Bolorkond's far record cut off with a new ID) and Gora Tymysh drawn 3.6 km away at Wikidata's point.

## Stage 5: peaks drawn 2 to 3 km from their Wikidata point (2026-09-30)

**The review.** The owner chose to review the 220 peaks left in stage 4, top five or not, by the stage 4 rules (Copernicus heights, the highest cell within 400 m, at the drawn point, at Wikidata's point and at peak records near it; within 60 m of the stated height counts as on the summit):
- **67 drawn on their summit**: left (Kebnekaise, Gramos, Mount Ainos…).
- **82 drawn off their summit while Wikidata's point is on it.** Mostly GeoNames' record of the whole mountain, or a point rounded to whole minutes, down its slope. 64 are drawn at Wikidata's point (`draw_at`): Newtontoppen, Spitsbergen's highest, Fokstuguhøi, Dundret, Xerovouni, Telethrio, Rilets, Hochalmspitze, Spákonufell (drawn by the shore before)… Two are joined to the record on their summit (`same_peak`): Piz da las Trais Linguas to Cima Garibaldi, its Italian name, and Mælefjell to Mælefjellet. In 16 the drawn record is another top: 11 with a height of their own that the DEM confirms at their point (a Croix de Chamrousse of 2,440 m beside the item of 2,253 m; Katzel, Stellenkopf, Skredahøin, Pizzo Meda, Weiße Wand, Girenspitz…), 5 under another name (Aiguille de Laisse at Roc de la Balme, Tlili at Kırma Dağı, Karaboaz at Karabugar, Karaoulia at Karomiliá, Kolfinerriegel at Kollerriegel). Those links are cut (`not_same_peak`), so the item is drawn at its own point and the record becomes a peak of its own (except three, see "Found on the way": Croix de Chamrousse's record is dropped, Stellenkopf's and Straniger's are joined to Sadnig and Hochwipfel).
- **19 off their summit at both points.** Huetstock and Ringstindane are joined to the best record near them and drawn there, 72 m below their stated height in Copernicus, as Presolana and Tymfi in stage 3 (Huetstock to GeoNames' Huetstock and Wild Geissberg, two records at one point, 2,604 m against 2,676 m; Ringstindane to "Ringstindane, store", 8 m from Wikidata's point, 2,052 m against 2,124 m, and cut from the eastern top Wikidata links). Maja e Pecmares is drawn at Wikidata's point, a top of GeoNames' height (2,424 m; Wikidata gives 2,305 m). Three links are cut: Maja e Sorres (644 m) was drawn on a Maja e Sorrës 1,200 m higher, Polathöhe on GeoNames' Pohleshöhe, An Socach (921 m) on An Socach West Top (842 m; its own point is off its summit too, and no record lies on it). 13 are left: Becco di Mezzodì, Cabeço Gordo (Faial's highest), Krafla, Hofgaardtoppen, Punta al Finello and others, and Shota Rustaveli Peak, which is drawn on a top of GeoNames' height (4,859 m; Wikidata gives 4,960 m).
- **50 without a stated height**: by the stage 4 rule, only Gelvenjåhka is drawn at Wikidata's point (GeoNames' is rounded and on a slope, Wikidata's on a top); 49 left. **2 in southern Georgia**, on a Copernicus tile that is not published (it also covers Armenia): Shambiani and Tsqaltsitela, left.

**Found on the way.** The duplicate-pair review of stage 2 was run on the rebuild, around every peak that moved. It found:
- Copies left by the cuts: GeoNames' "Stellenkopf" of 2,745 m stands on Sadnig's summit with Sadnig's height, and GeoNames' "Straniger" (2,185 m) 200 m from Hochwipfel's; both are joined to those peaks, which were themselves drawn 630 and 780 m off their summits at GeoNames' points and are now drawn at Wikidata's. GeoNames' "Croix de Chamrousse" of 2,440 m stands 60 m from le Grand Van (2,448 m); joined to it, the peak took that record's name (le Grand Van's item has no English label), so the record is dropped (`not_a_peak`) instead.
- Massifs next to their own summit, their Wikidata points on one top: Schneealpe and Windberg, Voralpe and Stumpfmauer (merged). An unlabelled Wikidata item of 2,002 m 40 m from "Ringstindane, østre" (merged).
- The name rule (a record without a GeoNames ID joins a record with a similar name within 1 km) would join Kleines and Großes Marchenthorn, once drawn on their summits, to Hinteres Marchenthorn and Großes Zinthorn; three `not_same_peak` entries keep the four apart. The entries name the GeoNames key: the rule joins a record by its first key.

9 merges, 1 record dropped, 22 `not_same_peak` (19 wrong links cut, 3 name joins prevented) and 71 `draw_at` entries in `peak_overrides.yaml`. Both reviews were run again after the last rebuild: nothing new over 2 km, and no pair not read.

**Result.** 130 Europe peaks are drawn 2 to 3 km from their Wikidata point (28 of them a range's five highest), all read above; 15 with a stated height are drawn more than 60 m from it in the DEM with no record nearer (the 13 left, Huetstock and Ringstindane); the 127 over 3 km are unchanged. Gelvenjåhka and Puig Pedrós's Wikidata item are drawn on their summits, 1.6 and 1.1 km outside every GMBA range, and so are no longer on the map (peaks outside the ranges are dropped); GeoNames' Puig Pedrós (435 m) stays. The cut records whose name is their item's leave two peaks of one name 2 to 3 km apart (Katzel, Michaelerberg, Pizzo Meda, Skredahøin, Weiße Wand, Girenspitz), as the sources give them. Seen, not fixed:
- Golubac (1,183 m) and Visoka Glavica (1,175 m), two French Wikipedia articles whose Wikidata points lie 20 m apart on one top (1,184 m in the DEM); one point may be copied. Not merged.
- Midtre Sølen (no height) lies 80 m from Sølen, now drawn at Wikidata's point; Kardašica (643 m) 20 m from Belava's summit (949 m); Tristenspitze (2,716 m) 480 m from Weiße Wand (2,717 m), on a top of its own (2,703 m).
- A GeoNames "Ringstindane" with Store Ringstind's height (2,124 m, no Wikidata item) stands 1.4 km east of the summit, on a 1,963 m top.
- Kolfinerriegel is its Wikidata label; GeoNames' Kollerriegel is another top.

**Peak results:** 94,291 peaks (7 more), 56,404 with a stated height; 88 moved, 4 renamed (Cima Garibaldi as Piz da las Trais Linguas, Windberg as Schneealpe, Kollerriegel as Kolfinerriegel, an unnamed item as "Ringstindane,østre"), one displayed height changed (Piz da las Trais Linguas 2,915 → 2,843 m, the value most of its records give; 2,915 m is a one-article item's), 261 get a new first zoom. No range's highest point or five highest peaks changed, and no peak changed range.

**IDs.** 21 lines appended (19 under `geonames_apart`, 2 under `wikidata_apart`). Where a merge joined two features, the lower ID is kept: Schneealpe has Windberg's, Piz da las Trais Linguas Cima Garibaldi's, Ringstindane that of "Ringstindane, store".

**Other maps.** The Atlas's and Africa's peaks were rebuilt and are byte for byte the same. Asia's differ only in the Caucasus: Tlili, Pik Ine, Lelaashkha and Chimgis-Magali are drawn at Wikidata's point, GeoNames' Kırma Dağı is a peak of its own, eight peaks get a new first zoom.

**Not measured: peaks 1 to 2 km from their Wikidata point** (1,906 in Europe, 210 of them a range's five highest). Sadnig, Hochwipfel, Windberg and Stumpfmauer, found above, were 600 to 900 m off their summits.

## Stage 6: more rivers, from Natural Earth's Europe file and HydroRIVERS (2026-10-01)

The owner asked for more rivers in Europe. The map had 159, most of them large: the Neckar, Spree, Arno, Isar, Clyde, Havel and Vardar were missing.

**The candidates.** A Wikidata query of Europe's 55 countries found 3,714 rivers with 10 or more sitelinks; 2,911 not on the map have their mouth point (or, for 25 with only a source point, any point) on Europe's land. By sitelinks: 126 with 40 or more, 353 with 30 or more, 921 with 20 or more (canals, river sections and distributaries left out: the Upper, High and Alpine Rhine, the Deûle, the Schie, the Windawski Canal, the Akhtuba, the Little Danube…). Sitelinks measure fame, not size: the Rubicon (35 km), Amstel (31 km) and Acheron (58 km) are among the 40+.

**Natural Earth's Europe file.** Natural Earth publishes a supplement of smaller rivers for Europe (`ne_10m_rivers_europe`, 1,325 lines, 1,035 on Europe's land, 320 rivers linked to Wikidata), not used before. It names and links its lines by river system, not by river: a tributary carries its main river's name and Wikidata ID. Its "Adige" line is the Eisack and the Rienz, its four "Oka" lines are the Ugra and other tributaries, its "Fulda" line runs up the Eder, its "Kupa" up a tributary, a "Msta" line lies across Lake Ladoga. Told this, the owner chose to use it line by line (rejected: not using it, tracing every missing river from HydroRIVERS instead).

Every line was checked against Wikidata's points for its river and for that river's tributaries, and against HydroRIVERS' path down from the river's source point. The 83 rivers whose every line lies at least 80% on that path were kept as they are; the other 237 were drawn and read one by one, and so were the 25 named lines with no Wikidata link. In `river_overrides.yaml`:
- 131 lines dropped: tributaries under their main river's name (Adige, Oka, Donets, Sura, Vychegda, Elbe, Dnieper, Oder, Guadalquivir, Ialomița…), lake centrelines beyond a river's mouth or above its source (Lake Ilmen for the Shelon, Saimaa for the Vuoksi, Päijänne for the Kymi, Lake Inari for the Paatsjoki, the Rybinsk Reservoir for the Mologa…), lines far from their river (the "Uša", the "Beysug", the Adygean "Belaya" line in the Urals), the Iijoki's and the Arboga's lines (in pieces, or 200 km for a river Wikidata gives 45 km), and 11 named lines with garbled names and no Wikidata point on them ("Hossanj", "Mane", "Verkselv", "Kokemaen"…). The supplement's lines for the Tundzha, Ergene and Ilek (traced for the Asia map and on both) and the Terek are dropped: those traces are whole. Its Shagan line is dropped too: that river ends on Asia's land and is traced on the Asia map.
- 97 lines cut (`split`), each where a tributary's Wikidata mouth point, the river's own source or mouth point, or HydroRIVERS' path for it says the line leaves the river; 39 of the pieces go to the tributary they are (the Luga's line up the Oredezh, the Pripyat's up the Turiya, the Unstrut's up the Gera, the Aller's up the Leine and the Oker, the Dunajec's up the Poprad…), the rest are dropped (pieces running down the river below its mouth: the Zwickau Mulde down the Mulde, the Treska down the Vardar, the Arc down the Isère…).
- 22 lines relinked: lines named for a main river that are a tributary (the "Belaya" line is the Ufa, two "Vyatka" lines the Kobra and the Cheptsa, the "Prut" the Cheremosh, the "Shannon" the Boyle, the "Kemijoki" the Tenniöjoki, the "Maritsa" the Topolnitsa…), the "Vrbas" line linked to an item with no English label, and four named lines with no link (the Bityug, the Pissa, and lake centrelines of the Ähtävänjoki and the Kalajoki).

320 rivers on the map have supplement lines, 312 of them new to it; 8 already drawn gain a stretch the main file lacks (the upper Sava, Desna, Pripyat and Saône, a stretch of the lower Drava, the Volga above Rzhev, the Esla, the Lule). The upper Oka is not among them: those lines are tributaries. It is read for the Europe map only (`natural_earth` in `regions.yaml` now takes a list); the Atlas, Africa and Asia maps read the main file as before. Its rivers get Natural Earth's ranks 10 to 12 and first show at zoom 4 to 5.

**Rivers still missing, traced.** The owner chose 30 or more sitelinks: 204 rivers not drawn by either file. Tracing measured every line against the lines already drawn, which found six more drawn by Natural Earth under another river: its Drina line runs up the Tara, its Drin up the Black Drin, its Morava up the South Morava, its Kola line from Kandalaksha is the Niva, its Weser line up the Werra, and the supplement's Swale down the Ouse. Each piece goes to its river (`split`), and those six are not traced. Natural Earth's Danube line starts at the Breg's source; that piece is dropped and the Breg traced, since a piece keeps its line's width and first zoom, here the Danube's. The supplement's Alta line (193 km) stays: Wikidata gives the Alta 229 km, the river with the Kautokeino, though its source point lies 6 km above the mouth. Left out: the Moyka and the Fontanka (St Petersburg's channels, 5 and 8 km) and the Nieuwe Maas (a delta channel), as in Asia.

Mouths were picked by script (as in Asia, ADR 0010 stage 2), then by walking down from Wikidata's source point; where the two disagreed, the pick that fits Wikidata's stated length and basin area was taken, and 24 were decided by hand. Every trace was drawn and read: 194 traced, `checked_by: claude`. Eight were fixed on the way: the Uzh's first mouth was on another river; the Loir went up the Conie, the Eisack up the Rienz and the Piva up the Komarnica (each started at its own head, `source_by_hand`); the Bristol Avon's source point drains straight to Bristol (traced up the larger branch); the Seman's first segment was the Osum's; the Crișul Alb and the Syas ran on past their mouth points (into Lake Ladoga for the Syas). Where a trace stops short of Wikidata's mouth point at an estuary (the Clyde, Mersey, Dee, Medway, Tamar, Exe, Warnow), the entry says so.

**Result.** 670 rivers on the Europe map (159 before): 466 from Natural Earth (320 with supplement lines, 5 from pieces of main-file lines) and 204 traced (10 before). 410 nest under a drawn river. The Wikidata river snapshot was taken again (469 rivers before tracing, 7.9 MB with their tributaries). The ID file grows by 1,079 lines, some for traces later replaced.

**Other maps.** The Atlas's and Africa's rivers were rebuilt and are byte for byte the same. The Psou's mouth is the border between Russia and Abkhazia, on both continents' land, so by the rule of stage 1 it is drawn on both maps; Asia's river snapshot was taken again for it. Asia's rivers otherwise differ only where Wikidata changed since 2026-09-28: three tributary lists (the Jordan, Kokcha and Hai) and three sitelink counts.

**Seen, not fixed.** The Bodrog's first 12 km lie beside the supplement's Latorica line, whose piece below the Latorica's mouth stops a little short. The supplement's lines are coarser than traced ones and some sit a few kilometres off HydroRIVERS' course (the Merkys, the Sázava, the Glan). Rivers with 20 to 29 sitelinks (about 500) are not traced.

## Consequences

- The other maps are unchanged by the shared-code changes, except Asia's two rivers above (the Mzymta and the Veleka) and the wash over Ceuta and Melilla on the Africa map: Africa's and Asia's focus land were rebuilt and are equal to the previous; the Atlas's, Africa's and Asia's gap-fill lists compared entry by entry; Asia's rivers rebuilt (only the three gone); the Atlas's, Africa's and Asia's peaks rebuilt and compared byte for byte.
- The ID file stays append-only; the Urals and the Caucasus keep one internal ID each. Since stage 3 a peak record cut off from a wrong link gets a new ID under `geonames_apart` or `wikidata_apart`; since stage 4 only if it was part of the feature it is cut from.
- The notes in the panel for peaks, rivers and terrain say Europe is not reviewed yet (`regions.yaml`). The peaks note was narrowed and the rivers note updated in stage 2; the peaks note narrowed again in stages 4 and 5; the rivers note rewritten in stage 6.
- Later stages, as for Africa and Asia: duplicate peaks (the highest done in stage 2; lesser peaks not yet); peaks drawn far from their summit (58 of the highest reviewed in stage 3, four still off their summit; the other peaks over 3 km in stage 4, eleven still off their summit; those 2 to 3 km off in stage 5, the owner's choice; those 1 to 2 km off not measured); the five canals and the unlinked river lines (done in stage 2); rivers Natural Earth lacks (the Terek done in stage 2; Natural Earth's Europe file and every river with 30 or more sitelinks in stage 6; those with 20 to 29 not yet); terrain classes and duplicates; the stricter rule for terrain points (a real Wikipedia article, ADR 0009 stage 4), which the owner chose for Africa only.

## Stage 7: duplicates among lesser peaks; peaks drawn 1 to 2 km from their Wikidata point (2026-10-06)

### Part A: duplicates among the lesser peaks

**The review.** Every Europe peak, at Africa's stage-3 reach (ADR 0009 stage 3), with Europe's word lists (ADR 0010
stage 3, ADR 0012 stage 2). Names were compared over every name of each record: GeoNames' alternate names and every
Wikidata label and alias, fetched for the 13,726 items concerned (labels in scripts the app does not show, Chinese and
Arabic, left out; generic words for mountain and peak dropped, keeping the name when nothing else is left). Candidate
pairs:
- names matching at 0.85 or more within 1.5 km, or within 3 km and 40 m of height;
- every pair within 100 m;
- pairs within 500 m, or within 3 km and 40 m of height, of which one record is not in GeoNames;
- similar names 1.5 to 5 km from one of a range's five highest peaks.

13,732 pairs (642 more had been read in stage 2 and were skipped, unless a record had been renamed since). The
earlier rules settled 10,701 without reading: heights more than 40 m apart (1,950), qualified names on both sides
(Gross/Klein, Nordre/Søre, Mali/Veliki…; 123), and different names (8,628). The other 3,031 were read, with
Copernicus GLO-30 heights at each record's point where a merge would move a peak more than 300 m.

**The scale.** 1,587 pairs are one peak, 17 times Africa's 93, for three reasons: GeoNames lists many Alpine and
Carpathian tops twice, an old record and a newer one (Mitter-Berg and Mitterberg, Romanian Dealul/Vârful pairs);
Wikidata's Norwegian place-name items (Q101…) and Lsjbot items sit at GeoNames' Sami and Norwegian records; and the
"mul" labels fetched in stage 12 of ADR 0012 named items that had shown no name (Slovak, Basque, Faroese).

**Entries.** 1,542 `same_peak` (3,113 peaks become 1,542). 6 `not_a_peak`: four ranges filed as peaks beside their
summits (the Cambunian mountains beside Kamvounia, Štitar Planina, Sierra de La Tesla, Orjen), as Karancs Hills in
stage 2. 57 `draw_at`: a merged peak drawn at the record on its summit where the build's rule would draw it off
(Copernicus, highest cell within 400 m; a point rounded to whole minutes is not used where the default point is a top
above the stated height, ADR 0012 stage 9). 7 `name` entries, where the merged peak's rule-given name is a label with
Wikipedia's disambiguation or GeoNames' comma form ("Puig Pelat, Vilaplana", "Studenica, Kosovo",
"Aibmevarri,stuora", "Obicz - Beskid Niski 788 mnpm"…).

**Checks.** Every cluster was simulated with the build's own `describe()` before writing: no merged cluster spans more
than 40 m of height; none holds two `draw_at` keys, a dropped record or a `not_same_peak` pair. 52 merged peaks are
drawn more than 60 m from their stated height with no record on it (listed in `drawA.txt`), left. A second pair run on
the rebuild found 104 new pairs; none merged.

**Result.** 94,307 → 92,733 peaks; 402 renamed, 242 moved, 432 displayed heights changed (the merged peak shows the
value most of its records give), 7 ranges' highest point changed (the Cambunian mountains' range now names Kamvounia;
the others are the same summit under its surviving ID), 29 ranges' five highest changed.

**Held (28 pairs).** Same name 2 to 5 km apart where one has no height (Bel Kamen, Crni Vrh, Crven Kamen, Mala
Ljubišnja, Porta, Keipen, Tikva); one name in two languages 2 to 2.6 km apart with heights 15 to 40 m apart (Ağcaqaya
Dağı/Adjaga, Hahnen/Hanen, Trois/Tres Comtes, Piz Mez/Murter, Crni/Cerni Vis, Tossal/Tuc de la Mina, Punta di/Piz Rims,
Smrek/Smrk, Zadná hoľa/Homôľka, Zladovska planina/Zelenčev Vrh); which record an item is (Pointe d'Ormelune, Anayet,
Starmachowski Groń, Bora and the Latorița Mountains); qualifiers (Kongsnuten: GeoNames' Søre, the item's Store, 20 m
apart; Veliki Maljenik/Malinik; Gaulis/Austre Gaulis, 1,327 and 1,328 m, 1.8 km apart); Mithi/Minthi.

**Held as classes, not reviewed here.**
- 98 pairs of one name within 300 m whose heights differ by more than 40 m, kept apart by the stage-3 rule; several
  look like one peak with one wrong height (Gora Agepsta 3,357 / Agepsta 3,257 m, Piz d'Aela 3,214 / Piz Ela 3,339 m,
  Piz Combul 2,424 / 2,901 m, Frieder 1,780 / 2,050 m, Bentsjordtinden 1,169 / 938 m).
- 119 existing peaks in which the build's name rule, before this review, joined records whose names differ by
  qualifiers on both sides (Großer/Kleiner Piz Buin, Hinter/Vorder Gassenstock, Infierno Occidental/Oriental/Central;
  list in `qualjoins.txt`). Undoing them is a different review (it splits features and IDs).

### Part B: peaks drawn 1 to 2 km from their Wikidata point

**The review.** After part A, 1,928 peaks were drawn 1 to 2 km from their Wikidata point (211 among a range's five
highest, 1,277 with a stated height). Each was read as in stages 4 and 5: Copernicus heights (highest cell within
400 m) at the drawn point, at each Wikidata point, at each GeoNames record the item links and at peak records near
Wikidata's point. The reader was fixed for points within 400 m of a whole degree (it read one tile only); the 137
points measured before the fix were read again and 56 changed.

- **416 drawn on their summit:** left.
- **685 off their summit while Wikidata's point is on it.** 647 drawn at Wikidata's point (`draw_at`: Aizkorri,
  Blegoš, Clisham, Großer Bösenstein, Hochseiler, Mogielica, Lamachan Hill…). 21 cut from the GeoNames record they were
  drawn at (`not_same_peak`, the item first): 8 records of another top with their own height confirmed at their point
  (Kukurtlu from Gora Kukurtli-Kolbashi, 4,624 m; Kser, Pic de les Valletes, Pic d'Arnousse from Monte Astún, Hochjoch
  from Giogo Basso, Punta Moitzus, Alpenbühel, Sonntagsbühel) and 13 under another name (Ahornberg at Karlstein, Potoški Stol at
  Mali Stol, Hinterer Polster at Polster, Hinterer Schober at Schober…). Two are joined to the record at their Wikidata
  point (Monte Toraggio to Mont Torrage, its French name; Puig des Maurous to Puig dels Moros, its Catalan name). Two
  GeoNames records stand on another peak's summit with its height (Alpenbühel's on Weisswände, Sonntagsbühel's on
  Dammeggernock; GeoNames has the names of Sonntagsbühel and Dammeggernock swapped): cut and joined to that peak, as
  Stellenkopf on Sadnig. Left: 7 whose drawn point is itself at the stated height, under a higher top within 400 m
  (Hahnenkamm, Schermberg, Vigla, Kracker, Mittagspitze, Töllmarkogel, Tagweide); 2 by the rounded-point rule (ADR 0012
  stage 9: Galberečakke, Korakovouni); Rauddalstindane, whose summit point is Wikidata's second, not the first a
  `draw_at` entry uses.
- **166 off at both points.** 52 drawn at Wikidata's point, at least 100 m nearer the stated height (ADR 0010 stage 8:
  Capo Betta, Vorderer Brunnenkogel, Gora Semenov-Bashi, Kheva…). Lonzaköpfl cut from GeoNames' Lonza Höhe (2,498 m).
  113 left, among them 5 where the stated height may be what is wrong (Raro: both points near 1,980 m, Wikidata 2,589 m;
  Zerneuer Kopf, a bot item carrying GeoNames' model height; Canteduc, Monte Carpasina, Shniku).
- **646 without a stated height:** by the stage-4 rule, 212 drawn at Wikidata's point (GeoNames' point rounded and on a
  slope, Wikidata's precise and on a top); 434 left, 3 of them because the higher ground lies by GeoNames' point (Store
  Jukleggi) or the top is Wikidata's second point (Ciecień).
- **15 on a Copernicus tile that is not published:** left.

**Found on the way.** The duplicate-pair review was run on the rebuild around every moved peak (twice). Merged: the
copy left by a cut on Tolminski Kuk (GeoNames' Kser, 2,086 m, 60 m away); Jaworzynka with Javorina; Gora Shuligul with
Vârful Şuligu; Arbanaška planina with Vijogor, its summit; Pade with Vârful Padeș; Tjatja with Tsahtsa and Skanatjåkko
with Skanátjåhkkå (Sami spellings); two Kýčera items; Gruda with Velika Gruda (GeoNames' consecutive records). Five
`not_same_peak` entries keep name joins from forming once peaks moved (Seeköpfl and Seekopf, Pointe-Basse and Pointe
Haute de Mary, Hinterer and Vorderer Polster, the two Pic d'Arnousse items, Alpenbühel and Weisswände).

Seen, not merged (different names, outside the pair rules): Olševa 150 m from GeoNames' Govca, both 1,929 m;
Hymettus 170 m from Évzonos, its summit; Valisera 160 m from GeoNames' Mittags Spitze, both 2,716 m; Schneehüenerstock
2 m from GeoNames' Unghürstöckli, both 2,773 m.

**Peaks pushed over 2 km by part A.** Part A's merges moved ten peaks from under 2 km to 2 to 3 km from their
Wikidata point (the merged peak takes another record's point). Read by the stage 4-5 rules: nine are drawn on their
summit (Monte Musi, Spalska Gora, Jara, Pico Tempestades, Monte Croccia, Piet, Mont Tauch, Monte Bove, Bukova
Glavica), left; Rocher d'Arguille (merged with GeoNames' Bec d'Arguille, 2,885 and 2,889 m, 3 km apart) is off at both
points and drawn at Wikidata's, 199 m nearer (ADR 0010 stage 8). Peaks that left the over-2 km bands did so because a
merge gave them another record's point; those now 1 to 2 km off were in the part B reading.

Seen, left (a record of the stated height near Wikidata's point, but under another name or 0.6 to 1.5 km away):
Vaiuga (GeoNames' record on a top of its own 2,443 m; Wikidata 2,361 m), Flåtten, Maurerkogel, Poikilo, Dirndln,
Gamshöhe, Seekarkopf, Pointe de Porcilelle, Bregu i Tashecit, and the left Mittagspitze, Töllmarkogel, Hahnenkamm.

**Entries.** 913 `draw_at`, 29 `not_same_peak` (24 cuts, 5 name joins prevented), 13 `same_peak`.

**Result.** 92,733 → 92,734 peaks; 928 moved, 3 heights now shown (merged items), 1 renamed (Jaworzynka as Javorina).
21 new features (the records cut off); 10 peaks left the map, drawn on their summit outside every GMBA range (Sedlova
Polyana, Fjórðungsalda, Lisvotjåkko, Varåive, Särvfjället, Middagsvalen, Frösörun, Svedbergfjellet, Monte das Raposas,
Cabeço do Monte de Vento), as Gelvenjåhka in stage 5. 12 peaks changed range. Two ranges' highest point changed:
Holica moved into the Volcanic Lowland of Vihorlat, so the Laborets'-Uzhans'ke nyz'kohirya now has no peak with a
height and no highest point; Pico de Escaleta (2,469 m), now drawn on its summit, is inside the Massif du Burat and
higher than Era Entecada. 9 ranges' five highest changed. 991 peaks are still drawn 1 to 2 km from their Wikidata point: 416 on their
summit, 434 without a height, 113 off at both points, 10 left by the rules above, 3 held, 15 without DEM data.

**Held.**
- (Moiazza is held, below; it is not left.)
- Oberstdorfer Hammerspitze: drawn at GeoNames' Hammerspitze (2,259 m) on a 2,161 m top; Wikidata's point is 7 m from
  GeoNames' Südl. Hammerspitze (2,258 m). Which top is it?
- Sasso di Magnello (Wikidata 2,731 m, GeoNames 2,526 m): Wikidata's point is 60 m from GeoNames' Madone (2,748 m).
- Sierra de la Culebra (1,243 m, Peña Mira's height): one Wikidata point in Spain off any top, the other on Portugal's
  Serra da Coroa (1,271 m top).
- Moiazza (a range's highest, 2,878 m): off at both points; GeoNames' Cima Moiazza Sud, of the stated height, lies
  860 m from Wikidata's point. Join it there (as Huetstock in stage 5), or leave?

**Other maps.** Rebuilt after both parts. The Atlas's, Africa's and South America's peaks files are byte for byte
unchanged (Ceuta, Melilla and the Canaries took no entry). Asia's differ only where it shares peaks with Europe (the
Caucasus and Urals): 135,684 → 135,596 peaks; 89 IDs gone, each a merge also made on Europe's map; 1 new (Gora
Kukurtli-Kolbashi, cut from Kukurtlu); 23 renamed by the merges (Donguzorun now shows as Babis Mta, its item's English
label and English Wikipedia's title; Gora Gadyl as Gora Bashkara; Gora Lyolbar as Lalveri…); 18 moved (Kukurtlu,
Gora Semenov-Bashi, Bolshoy Bermamyt, Kheva…); 26 heights now shown or changed; 4 ranges' five highest changed (Gora
Kukurtli-Kolbashi enters three); no range's highest point changed. One Asia-only peak, Arsiani, changed its first zoom
only (8.5 for 9), because Kanli Dağı beside it was merged with Kanli and moved 1.5 km.

**Tests.** `tests/test_europe_peaks_lesser.py` and `tests/test_europe_peaks_1_2km.py`; the whole suite passes (150).

**IDs.** `feature_ids.csv` is not committed; the 21 new features (f298414 onwards in the trial builds) get their IDs
when the map is built again after merging. The Asia comparison above was made with Europe built first.

**Commits.** 2d9e2df (part A), ac01cfd and f128976 (part B), on `cleanup-europe-peaks`, not pushed.

## Stage 8: terrain points with a real article, a terrain review, rivers with 20 to 29 sitelinks (2026-10-06)

The owner's choices (2026-10-06), in a round of clean-ups on every continent: the stricter rule for terrain points on the Europe map, the terrain review Asia and South America had, and the rivers with 20 to 29 sitelinks left in stage 6, by the same method.

### Terrain points need a real Wikipedia article

The rule chosen for Africa (ADR 0009, stage 4: an article in a Wikipedia other than Cebuano's, whose articles on these features a bot made from GeoNames) is set for Europe (`min_wikipedias: 1` in `regions.yaml`). Europe's terrain snapshot, fetched again on 2026-10-06 with "mul" labels (ADR 0012, stage 12), already lists each item's Wikipedias, so nothing had to be fetched for it. It takes out the three points stage 1 named, each with a Cebuano bot article and a Wikimedia Commons category as its only sitelinks:

| point | Wikidata | sitelinks | Wikipedias |
|---|---|---|---|
| Llanos de Líbar (plain, Cortes de la Frontera, Spain) | Q23984630 | 2 | ceb |
| Fellaheiði (plateau, east Iceland) | Q27007177 | 2 | ceb |
| Hautes Chaumes of Moussey (plateau, Vosges) | Q31679695 | 2 | ceb |

None is a well-known feature. `terrain.json` lists them under `stats.points_left_out_few_wikipedias`. Seen: the snapshot's `wikipedias` also lists Abstract Wikipedia ("abstract"), which the rule counts as a Wikipedia; no Europe point is kept only by it.

### Terrain review

All 379 features of the 2026-10-06 build were read against their Wikidata items (classes, descriptions, labels, "part of"), the Wikipedia articles linked to them, GeoNames' records and Natural Earth's own fields, and checked by rule as Asia's were (ADR 0010, stage 5): pairs of labels within 40 km sharing a name word or within 2 km, points inside outlines, names or descriptions whose type word contradicts the class, terrain items also drawn as peaks (same Wikidata item, or a peak of a similar name within 5 km), terrain items inside or beside a GMBA range of the same name, and each point against the coordinate of its Wikipedia article (288 compared; none is misplaced as the Kumtag Desert was: the largest gap, the Haller Ebene's 107 km, is English Wikipedia's coordinate being wrong). Each change below follows an earlier stage's rule for the same kind of case, cited in its entry in `terrain_overrides.yaml` (`checked: 2026-10-06`):

- **Not drawn (6).** Lake Mattmark, a reservoir (as Laguna Miñiques, a lake); the Ust' Pinega Formation, an Ediacaran rock formation (not a landform, as the Pampa Pabellón tailings); Sredorek, a village whose articles are all about the village, drawn at a second Wikidata point 47 km away (as Pampa Aullagas and Papel Pampa); Le Parmelan, the Plateau de Beauregard and Sarajevo's Ozren, mountains Wikidata also classes as plateaus, which are already drawn as peaks from the same items (as Sierra de Sol; the first two even under the same internal ID).
- **Classes (2).** Dolný vrch and Koniarska planina, karst plateaus ("planina") of the Slovak Karst that Wikidata classes as plains: plateaus (as the Ob Plateau).
- **Natural Earth outlines linked (2).** Natural Earth's "Baltic Plains" outline (113,250 km², the coastal lowlands of Estonia, Latvia and Lithuania) has no Wikidata ID and the wrong English name, "North-Estonian Coastal Plain" (its German name is the East European Plain's); its own, French and Russian names are the Baltic Lowland, Wikidata Q16688137, whose point lies inside it. Its Stavropol Upland outline (41,465 km²) has no Wikidata ID; Q2316805 is the Stavropol Upland (14 sitelinks, classed upland, so Natural Earth's class Plateau stays). Both linked by `wikidata` entries, as the Manchurian Plain and the Kazakh Uplands in Asia; the first is named "Baltic Plains", Natural Earth's own name, since the item has no English or French label.
- **Names (6).** "Category:Ostrauer Scheibe" (a Commons page title) as Ostrauer Scheibe, its German label; "Santa Eugènia de Berga, Catalonia" (a municipality's name on the item for the natural region) as Plain of Vic, English Wikipedia's title; "Tavoliere salentinno" (misspelt) as Tavoliere salentino; "Federation of the Seven Communities" (the historical federation, on the item for the plateau) as Altopiano dei Sette Comuni, its Italian label; "Blidinje Nature Park" as Blidinje, its "mul" and French label (English Wikipedia: "Blidinje plateau"), as Salar del Huasco; and the Baltic Plains above.
- **A plateau that is also a GMBA range (1).** The Antrim Mountains (Antrim Hills; Wikidata classes the item as a plateau, English Wikipedia as a range) are GMBA's Antrim Plateau, 3 km from the item's point. GMBA links its range to an Antrim Plateau in Western Australia (Q21897086), so the two share no Wikidata ID; a `range` entry links them, as Zomba and Tagant in Africa. Other plateaus that Wikidata also classes as ranges or mountains (Regglberg, Tschögglberg, Hrušica, the Javornik Hills, Mežakla, Banjšice, Bijela Gora, Stuorraguolban, the Kraków-Częstochowa Upland, the High Fens) lie inside larger GMBA ranges or none, with no GMBA range of their own: kept, as Hachimantai in Asia.
- **Stated values hidden (1).** Kroppefjäll's areas of 8, 10 and 1 km², the forest, land and water parts of the nature reserve, which the build read as areas of the whole (11 km², kept), as Lençóis Maranhenses's.

**Checked and kept**, with the rule: Fagradalsfjall and Brennisteinsfjöll (volcanoes Wikidata also classes as plateaus, not in the peak data: as Hachimantai); Slavonia, Lubusz Land, Teltow, Barnim and the Sarcidano (historical regions Wikidata also classes as plains or plateaus: as Kordofan and Barlovento); Zominthos and the Kops Plateau (plateaus with archaeological sites); the Plateau d'Assy, Katharo, the Alpe del Vicerè, Piani d'Erna and Piani di Artavaggio (plateaus Wikidata also classes as settlements or frazioni, whose articles describe the plateau); Kambos on Chios (Greek Wikipedia describes the plain); the Pannonian Basin, Great Hungarian Plain and Puszta, the North European and North German Plains, the Meseta and its two halves, the Causses and the single causses, Ekeberg and Ekebergsletta (different features, or a part beside its whole, as the Amazon basin and lowland); Geitlandshraun, a lava field Wikidata classes as a desert (French Wikipedia: "un désert de lave"); the Lieberose, Błędów, Siedlec and Starczynów deserts (open sand areas their names and articles call deserts).

**Seen, not changed:** the two Dniester Hills: Q5285859 ("Dniester Hills" in English, Podișul Nistrului, the Dniester Plateau, in Romanian) and Q14426322 (the Northern Moldavian Plateau, whose English Wikipedia article is titled "Dniester Hills"); both are drawn under different names. Many Russian, Belarusian and Ukrainian items carry GeoNames-style transliterations as English labels (Polotskaya Nizina, Sarpinskaya Nizmennost', Zilairskoye Plato); not renamed. Velika Rudoka, a summit of the Šar Mountains: see the held list. Montagne de Suerme's stated area (38.27 ha, a protected area's) shows as 0 km² after rounding. GMBA's Antrim Plateau is linked to an Australian plateau (Q21897086): a mountains-data error, not fixed here.

**Snapshot.** The two linked items are fetched only because an outline names them, so Europe's terrain snapshot was taken again (2026-10-06): 1,069,677 bytes before, 1,070,172 after (sha256 ff600ded7ebc01af733acd91b20ace2a79f5165cea61704dcc8d604a75445704), recorded in `manifest.yaml`. Nothing else in it changed what the build draws.

**Result:** 379 features before, 370 after (3 points left out by the Wikipedia rule, 6 not drawn by the review): 13 outlined, 357 points; 185 plateaus, 175 plains, 10 deserts. The Stavropol Upland now has its Wikidata facts (14 sitelinks, Russia) and shows from zoom 4. The other maps' terrain files are byte for byte the same.

**Held for the owner:**
- *Velika Rudoka* (Q20568528), a summit of the Šar Mountains on the Kosovo–North Macedonia border, is drawn as a plateau: Wikidata classes the item as a plateau, and its peak record is left out because GeoNames files it (786200) as a plateau (PLAT). Options: drop it from terrain and add it as a peak (a new kind of entry), or keep it as it is.
- *Hrgud* (Q3443036, Bosnia and Herzegovina), a mountain Wikidata classes as a plain; it is not drawn as a peak. Options: drop it (no rule draws a peak from terrain data), or keep it.
- *Fucine Lake* (Q914789) *and Feneos lake* (Q12880051), former lakes, now plains (English Wikipedia: the Fucine was drained in the 19th century), classed as plains under the lakes' names. Options: keep (they are plains now), rename to the plains' names (Piana del Fucino; Feneos plain), or drop.
- *Somontano de Barbastro* (Q1367756), a comarca (administrative district) classed as a plain. Options: keep as a region (as Kordofan) or drop.
- *Catalaunian Plains* (Q2955921), the ancient name of the plain of the battle of 451, near Châlons; perhaps the same land as the Champagne plain. Options: keep, or drop as a historical name.
- *Small urban open spaces* classed as plains: Ekebergsletta (Q5350379, Oslo), Letná Plain (Q121080487, Prague), Arsk Field (Q1025310, Kazan). Options: keep, or drop as places in a city, not landforms.
- *North European Plain outline* (Natural Earth): 2.06 million km², reaching 66° E, linked to the North European Plain item (Q560549) rather than the European Plain (Q877091), and labelled in Komi where the panel has no English. Options: leave, relink to the European Plain, or cut it at the Urals (a new kind of fix).
- *Missing well-known features*: Salisbury Plain (Q1472049) is classed as calcareous grassland, so no query finds it. Options: add it by an `add` entry (new for Europe), or leave it out.

### Rivers with 20 to 29 sitelinks

Stage 6 traced every river with 30 or more sitelinks whose mouth is on Europe's land and that neither Natural Earth file draws; this stage takes those with 20 to 29 (owner's choice, 2026-10-06), by the same method: candidates from a Wikidata query (sitelinks, mouth points, basins, lengths; a mouth on Europe's focus land, as `gapfill_in` decides), mouths picked on HydroRIVERS by script in four ways (nearest outlet of the basin, walk down from Wikidata's source point, the last segment before the drawn river it flows into, the segment nearest the mouth point) and by hand where they disagreed, every trace measured against every drawn line, against the other new traces and against Natural Earth's lakes, and every trace checked by eye on a contact sheet (`checked: 2026-10-06`, `checked_by: claude`, a `note` wherever something was decided).

**Candidates: 501** (the query of 2026-10-06; a provisional one of the same week gave 498, and three rivers, the Crasna, Cirocha and Žitava, went from 19 to 20 sitelinks between them). Four rivers have 30 or more sitelinks now but are not drawn: the Akhtuba (a distributary of the Volga), the Fontanka and Moyka (city channels) and the Nieuwe Maas (a delta channel), left out in stage 6 for those reasons.

- **Traced: 458**, in one block at the end of `river_gapfill.yaml` (250 with 23 to 29 sitelinks, 208 with 20 to 22). Hand decisions: 77 mouths or sources set by hand, each with its note (rivers that end where they enter a reservoir or mouth lake, as ADR 0009 stage 5: the Bolshoy Cheremshan, Konka, Maly Irgiz, Yeruslan, Kubena, Tereshka, Ivalo, Trubizh, Kosva, Tiasmyn, Zay, Sit, Toce and others; rivers that start at their source lake's outlet: the Salaca, Polist, Würm; rivers whose larger branch upstream is a side river, so the line takes the river's own branch: the Kotorosl from Lake Nero, the Sele, Crathis, Wiltz, Ondava, Albula, Demer, Erne, Nera; Wikidata source points that are wrong or lie in another basin: the Idrijca, Vefsna, Verzasca).
- **Drawn already by a Natural Earth line under another river's name: 7.** Parts moved to the river they are (`split`, as the Tara and the Black Drin in stage 6): the Gudbrandsdalslågen (the first part of the Vorma line, Lesja to Lake Mjøsa), the Ruza (the second part of the Moskva line), the Drammenselva (a part of the Begna line), the Vytegra (the Kovzha line north of the watershed), the Österdal River (the Dalälven lines above Djurås, five entries) and the Bolva (the Desna line above Bryansk); and the Europe file's "Narcea" line, which is the Nalón (relinked). These rivers are not traced.
- **Natural Earth pieces dropped: 13.** Pieces beyond a river's mouth, now drawn by a new trace or by the river they run down: the Glan's (down the Nahe), the Sacco's (down the Liri and Garigliano), the Grote Gete's (down the Gete, Demer, Dyle and Rupel), the Piedra's (down the Jalón), the Ouanne's (down the Loing), the Salto's (down the Velino and Nera), the Auvézère's (down the Isle), the Annalee's (three pieces of the Erne) and the Kovzha line's centreline across Lake Onega; the Limmat line's Linth canal part (the Linth's trace draws it); and the Rhine line's Vorderrhein part, dropped and the Vorderrhein traced, as the Breg in stage 6.
- **Left out: 34**, by kind: delta channels, distributaries, city channels and a strait (Donaukanal, Little Danube, Oude Maas, Noord, Hollands Diep, Great Neva, Nogat, Świna, Norrström, Tammerkoski; as the Nieuwe Maas); rivers whose course HydroRIVERS does not have or joins to another river (Crasna to the Someș and Mrežnica to the Dobra above their mouths, Jijia, Emscher, Tsna, Vodla, Wda, Olona, Suna, Pina, Abens, Gizeldon, Lanë, Ilisos, which shares the Cephissus's mouth, Rospuda, Tuntsajoki, Lauwers, Allia, Ibaizabal); short outflows of lakes Natural Earth does not draw, where the larger branch runs on through the lake (Ölfusá, Sog, River Corrib, Akerselva, Loiret).
- **Held: 2** (below).

A stage-6 entry fixed on the way: the Samara's trace ran 188 km up the Vovcha, its larger branch at their meeting (13,035 km² against 6,628). The Vovcha, a candidate here, is traced, and the Samara now takes its own branch from its head near Dobropillia (a point picked by hand; 243 km drawn, 320 km stated).

**Measured and left.** Overlaps of 10 or 11 km with drawn lines, as stage 6 left such: the Bille with the Elbe at Hamburg, the Teberda with the Kuban, the Sava Dolinka with the Sava (Natural Earth's Sava line starts about 10 km up the Sava Dolinka). Many traces lie along unnamed Natural Earth lines, which are not drawn (the Oril for 165 km of one 237 km line; the Syun, Tiasmyn, Kosa, Pyoza, Usta, Vad, Savala and Para look the same): South America's stage 3 would link such lines, stage 6 did not, and this stage follows stage 6. Two items have no English label, the Topľa and the Odra (Croatia); the snapshot's "mul" labels name them.

**Snapshot.** Europe's rivers snapshot was fetched again (2026-10-06), since the new rivers and the relinked items must be in it: 8,001,156 bytes before, 10,302,494 after (sha256 aeefe6aff0de4f15ff477fded91604ec24d0e538f6ba1a212c84d08045170773), recorded in `manifest.yaml`. It lists 24,289 items against 18,632: 5,661 added (the new rivers and their tributaries), 4 gone (tributaries of the Narcea, no longer fetched since no line is the Narcea), and 666 items' records changed upstream since the morning's fetch of stage 12 (the Samur's sitelinks, 38 to 39, is the only change the build shows).

**Result.** 670 rivers before, 1,134 after: 466 to 472 from Natural Earth (the Narcea gone, the Nalón and the six moved rivers added), 204 to 662 traced. 157 rivers list new tributaries; six take a new river as their parent (the Swale the Ure, the Uzh the Laborec, the Barduelva the Målselva, the Someșul Cald the Someșul Mic, the Otta the Gudbrandsdalslågen, the Jiloca the Jalón). No new river reaches another map: the Atlas, Africa, Asia and South America river files are byte for byte the same.

**Held for the owner:**
- *Angrapa* (Q5613, 28 sitelinks). Its trace runs 68 km along the Europe file's line that stage 6 relinked to the Pissa, which starts near Gołdap, not at the Pissa's source: that line looks like the Gołdapa and the lower Angrapa. Options: cut the line where the Pissa joins and give the lower part to the Angrapa (then trace the Angrapa above it), or leave both as they are.
- *Vorkuta* (Q1199347, 27 sitelinks). HydroRIVERS joins it to Natural Earth's Usa line 93 km above Wikidata's mouth point. Options: trace it to where HydroRIVERS joins it (Wikidata's point is then wrong, as the Okpara's in Africa), or leave it out.

**Merge (2026-10-06).** The clean-up stages of this date on all four maps were built side by side, one task per branch (eight: Africa's far-drawn peaks and the Kagera; Asia's lesser duplicates with the terrain rule, and its peaks 1 to 2 km off; Europe's peaks, and its terrain and rivers; South America's lesser duplicates with the Salí, and its peaks 1 to 2 km off), all from the commit after ADR 0012 stage 12, and merged one by one. Internal IDs were assigned after the merge, by rebuilding every map in turn (the ID file gains 966 lines), so no two branches could hand out the same number. Where two branches reviewed the same peaks (the Caucasus and the Urals are on the Asia and Europe maps), some entries were written twice: 48 `same_peak`, 13 `draw_at` and one `not_same_peak`. They agree, and are kept as written. The panel notes two branches both changed were joined by hand. Every map was rebuilt and compared feature by feature with its outputs before the merge: the changes are those the stages report, and the Atlas region's are two peaks moved (Jebel Ayachi, Mont Bissa, as Africa's stage 7 says) and the zooms they change. Tests: 196 passed. App (dev server, headless Chrome, 1600 × 950): each continent opens; Europe's Bílina and Gimone, traced in its stage 8, open their panels (Rivers › Elbe › Bílina, 82 km; Rivers › Garonne › Gimone, 136 km). The console's one warning is the peak icon's, as on every continent. On this map also: Asia's stage 11 merged 68 peaks in the Caucasus, Lesser Caucasus and Urals, and its stage 12 moved 13 there. The river and terrain snapshots fetched again for stage 8 (in that branch's own copy of the data) were copied into the main data unchanged; their bytes and sha256 are the manifest's. The Narcea is no longer drawn: the Natural Earth line linked to it is the Nalón (stage 8), and the Narcea itself is not traced.

## Stage 9: the terrain and rivers held in stage 8, decided (2026-10-07)

The owner asked for the items held in stage 8 to be fixed, leaving the choices (and new categories, if needed) to Claude. No new category was needed.

### Terrain

- **Not drawn (7).** Velika Rudoka, a 2,658 m summit of the Šar Mountains, and Hrgud, a mountain in Herzegovina (Wikidata classes them as a plateau and a plain): a summit is not a plateau. They are not drawn as peaks either: the peak data reads only items and records filed as mountains or summits, and a reviewed entry that adds a peak from another class would be a new kind of entry, not made for two summits. Somontano de Barbastro, an administrative district (comarca). The Catalaunian Plains, the ancient name of the battle site of 451, whose land is drawn as Champagne crayeuse. Ekebergsletta, Letná Plain and Arsk Field, open spaces in Oslo, Prague and Kazan: places in a city, not landforms.
- **Former lakes, named for the plains they are now (2).** The Fucine Lake, drained in the 19th century, is shown as Fucino, its "mul" and Italian label (Italian aliases "Piana del Fucino", "Conca del Fucino"). The Feneos lake item, which Wikidata classes as a lake and a plain (Russian label "Фенеос (равнина)"), is shown as Feneos Plain; Wikidata's separate Feneos basin item (Q25081686, alias "Feneos plain") has one sitelink, too few to be drawn itself.
- **The European Plain.** Natural Earth's "Northern European Plain" outline (2.06 million km²) runs from Brittany (4.75 W) to the Urals (66.3 E): the whole European Plain, not the North European Plain, which English Wikipedia ends in Poland and the Baltic states. It is linked to the European Plain (Q877091, 33 sitelinks) by a `wikidata` entry and filed anew (`apart`), since it was filed under the North European Plain's ID; the North European Plain keeps that ID and is drawn as a named point inside it, beside the East European Plain.
- **Salisbury Plain added** (`add`, the first for Europe), as a plateau (`type`): Wikidata classes it only as calcareous grassland; its description and English Wikipedia call it a chalk plateau. 18 sitelinks; first shown at zoom 4.

**Snapshot.** Europe's terrain snapshot was taken again (2026-10-07) for the two items the entries name: 1,070,172 bytes before, 1,071,589 after (sha256 8adaadd4c2bd65b135f8b6aa6de1ed2915ffa091118030fad355211ff4904b17), recorded in `manifest.yaml`. Nothing else in it changed what the build draws.

**Result:** 370 features before, 365 after (7 not drawn, Salisbury Plain and the European Plain added): 13 outlined, 352 points. 17 features change the zoom at which they first show, as labels near the changes take or give up room (Cranborne Chase, beside Salisbury Plain, from 5 to 8; the North German Plain, under the European Plain's label, from 3.5 to 5; the Monegros Desert from 7.5 to 5.5).

### Rivers

- **Natural Earth's "Pissa" was the Gołdapa and the lower Angrapa.** The Europe file's line, relinked to the Pissa in stage 6, starts south-east of Gołdap, passes 1.3 km from Gołdap and 0.5 km from Ozyorsk and runs down the Angrapa to Chernyakhovsk; the Pissa rises at Lake Vištytis (25.9 km from the line) and flows through Gusev (7.0 km from it). The line is dropped (its stage-6 relink and cut entries removed), and both rivers are traced from HydroRIVERS: the Angrapa from Wikidata's source point near Węgorzewo to the Pregolya's trace at Chernyakhovsk (105 km traced, 96 km drawn; Wikidata 172 km; basin 3,530 km² against 3,639 km²), and the Pissa from Lake Vištytis through Gusev to the Angrapa (84 km traced, 78 drawn; Wikidata 98 km; basin 1,250 km² against 1,440 km²). The Pissa, with 17 sitelinks, is below stage 8's rule; it is traced because it was drawn before. It keeps its ID and now flows into the Angrapa, which flows into the Pregolya. The Gołdapa is not drawn.
- **The Vorkuta.** Stage 8 had measured a stream that flows north from near Wikidata's source point, which lies 10.9 km outside the Vorkuta's basin; that is where "93 km above Wikidata's mouth point" came from. Traced down from Vorkuta town, HydroRIVERS meets Natural Earth's Usa line 1.4 km from Wikidata's mouth point, so the point is right. The Vorkuta is traced up its larger branch (149 km traced, 143 drawn; Wikidata 182 km; basin 4,016 km² against 4,550 km²), passing the town 1.3 km off, and flows into the Usa.

**Result:** 1,136 rivers (1,134 before), 665 traced. Besides the three rivers, only the Usa and the Pregolya change (each gains a tributary). Tests: `tests/test_owner_decisions_2026_10_07.py`.

## Stage 10: peak questions held for the owner, decided (2026-10-07)

At the owner's request, by the method of ADR 0010 stage 13 (one agent, branch `held-peaks`, merged on main).

**Scope.** Stage 7's 28 held pairs, its two classes held without review (98 pairs of one name within 300 m whose
heights differ by more than 40 m; 119 peaks in which the name rule had joined records whose names differ by a
qualifier on both sides), the near-review's held items (Oberstdorfer Hammerspitze, Sasso di Magnello, Sierra de la
Culebra, Moiazza) and the two whose top is Wikidata's second point (Rauddalstindane, Ciecień), and stage 5's and 7's
"seen, not merged" pairs (Olševa and Govca, Hymettus and Évzonos, Valisera and Mittags Spitze, Schneehüenerstock and
Unghürstöckli, Midtre Sølen, Kardašica). Two seen items were found settled already (GeoNames' Ringstindane with Store
Ringstind's height now merged; Golubac's neighbour no longer drawn).

**The 28 pairs.** 17 kept apart on two tops (Bel Kamen, 31 m col; Crni Vrh; Crven Kamen; Porta; Keipen and Keipen,l;
Tikva; Pointe d'Ormelune and Pointe d'Archeboc, 43 m; Tossal and Tuc de la Mina; Punta di and Piz Rims, 42 m; Pico de
Anayet; Zelenčev Vrh, 35 m; Hahnen and Hanen; Trois/Tres Comtes; Piz Mez and Murter; Crni and Cerni Vis; Gaulis and
Austre Gaulis, 73 m). Merged: Mala Ljubišnja (28 m knob), Smrk and Smrek (12 m), Anayet with Vértice de Anayet,
the Starmachowski Groń item with both Groń records (one massif, 16 m), Søre and Store Kongsnuten (the one-letter rule,
24 m apart), Veliki Maljenik and Malinik, Minthi with GeoNames' Míthi Óros (drawn at Minthi's point), Ağcaqaya Dağı and
Adjaga (one entry, written with Asia's). The Latorița Mountains (a range item at Bora's summit) dropped. Kept: Zadná
hoľa and Homôľka (two items 1.1 km apart, the first on a knob of its height).

**The 98 one-name pairs.** All read: 87 merged (one name, one top: a bot-made item with a stray height beside the main
record, in 80 of them at one point within 100 m — Piz d'Aela and Piz Ela, Frieder, Monte Altissimo, Piz Combul,
Westliche Karwendelspitze, Petites Jorasses, Grieshorn and Corno Gries, Hoher Angelus, Parnassus and Liákoura, An
Teallach and Bidein a' Ghlas Thuill…); three cut-and-merge fixes where an item was linked to another summit's record
(Zanaihorn from Chli Zanaihorn; Hagelstock from Spilauer Stock, which is Gamsstock, and joined to GeoNames' Hagelstock
at its point); "Mistberget (tower)" and its bot item dropped (a tower); kept apart: Kleines and Großes Teufelshorn,
Pic and Dent de Soques, the two Ringstindane now 1.4 km apart; kept: Čerhov and Čergov (both the range), Latemar, two
pairs already decided by earlier `not_same_peak` entries, Kreuzberg and Rauenberg (two names at one rounded point).

**The 119 qualifier joins.** 110 split: each summit whose name differs by a qualifier (Großer and Kleiner Piz Buin,
Hinter and Vorder Gassenstock, Eastern and Central Breithorn, Infierno Occidental, Central and Oriental, the six
Klammerköpfe…) becomes a peak of its own, with `not_same_peak` entries between the records the name rule had joined
(the earlier stages' Marchenthorn entries). A plural or unqualified record stays with its main summit (Bretterköpfe
with Hoher Bretterkopf; Gassenstock with Hinter Gassenstock; Massif du Combeynot with Pic Ouest; Aiguilles d'Arves with
its highest, the Méridionale). Three items linked to another summit's GeoNames record are cut (Südliche Chalausspitze,
Mittlere Linderspitze, the Aiguille du Midi's Piton Sud). 9 kept: joined by an item's own GeoNames links (Kleiner and
Unterer Traunstein, Upper and Hohe Winde, Kleiner and Vorder Walenstock), one summit at one point (Hinteres and Hohes
Tenneck, Søre Blåbreahøe), and two where the point is copied (Nedre Staupåtinden, Maly Javorník). One more join of the
kind, outside the list, found on the way: Klein Grieshorn, cut from the Grieshorn.

**Held items.** Oberstdorfer Hammerspitze: merged with GeoNames' Südl. Hammerspitze (the item's Cebuano alias) and
drawn at its Wikidata point; GeoNames' Hammerspitze, where it was drawn, is a knob 1.15 km away (44 m col). Moiazza:
joined to GeoNames' Cima Moiazza Sud (2,878 m, on its summit) and drawn there; cut from Monte Moiazza (the northern
summit's record, merged with Cima Moiazza Nord at its point). Sierra de la Culebra: the item is the range (two points
45 km apart, Peña Mira's height), dropped. Rauddalstindane and Ciecień: drawn at their second Wikidata point. Sasso di
Magnello: kept (its bot item's 2,731 m looks like Madone's; reported).

**Seen items.** Merged: Olševa and Govca (Olševa's alias), Hymettus and Évzonos (its summit, per its item),
Schneehüenerstock and Unghürstöckli (each GeoNames record lists the other). Kept: Midtre Sølen, Kardašica, Valisera.

**Found on the way** (pair search around every record this stage changed, run twice): Cima Moiazza Nord and Monte
Moiazza; the two Cap Dera Baquo summits with their French and Spanish GeoNames records; Uhca Goddečohkka and Máttit
Gierddotvárri with their GeoNames records; the Linderspitzen group with Nördliche Linderspitze, its highest; Kleiner
Falkenstein with its summit crag; Pollegó Superior; the Meije with its Grand Pic (merged). Infierno Central and the
Pics d'Enfer were not merged (the group item then chains the Infiernos together).

In `peak_overrides.yaml`: 111 `same_peak`, 288 `not_same_peak` (with the Wikidata-key duplicates described above), 4
`not_a_peak`, 5 `draw_at` (2 with `point: 2`), 10 `name`. Edited: Videnitsa's `draw_at` re-keyed to the merged
Виденица item, on the summit.

**Result** (built on main after the merge): 92,731 peaks become 92,758 (106 gone in merges, 133 new from the splits), 55,899 to 55,910 with a stated height; 30 moved, 44 renamed, 79 shown heights changed, 150 get a new first zoom, none changed range. Six ranges' highest point changed: Infierno Central (3,082 m) now tops the Sierra de Tendeñera, not Infierno Occidental (3,073 m), which had carried the joined group; the Aibga Ridge's is Agepsta at 3,257 m (shared with Asia's map); three ranges whose highest point was an unnamed item now name it (Cime de Roccassiera in two, Rosu); one is the same summit under another ID (Concarena). 39 ranges' five highest changed.

**Shown heights: fixed by a reviewed entry (`show_height`, new).** The display rule shows a Wikidata item's height first, and where merged items disagree, the value most records agree on, else the best-known item's. In 14 merges here that put a one-article or rounded value first while another record's height fits Copernicus at the drawn point. A new entry, `show_height`, names the record whose stated height is shown first (never a typed number: the build stops if the record is not part of the peak or has no stated height); `peaks.py` and the file's header describe it. All 59 entries (Asia 15, Europe 14, South America 30) were checked again against Copernicus at the drawn point, within 400 m: each chosen value fits within 60 m (150 m above 5,000 m) and the value shown before does not. Frieder now shows 2,050 m, not 1,780 m; Papia 505 m, not 225 m; Punta di Fanis di Mezzo 2,989 m; Tichak 1,295 m.

**IDs.** 110 qualifier splits create new features. In a `not_same_peak` entry the first record keeps the feature's ID and the others are filed anew. As the branch wrote them, 15 splits gave the old ID to the summit the feature was not named after (Veliki and Mali Vitrenik, Großer and Kleiner Bocktalskopf, Infierno Occidental and Oriental, Pico Central and Oriental de la Cascada…). 18 entries were reordered so the named summit's record comes first; a comparison of every ID of the Asia, Europe and South America maps before and after (a changed name whose old name now stands under a new ID within 5 km) finds none left. Merged features keep the lower ID. The merge of Halti with GeoNames' Haltiatunturi gave it a one-article bot item's label, "Haltiatunturi"; a `name` entry keeps Halti.

**Still open, for the owner:** bot items' model heights as stated heights (4,983 Europe peaks, 318 among a range's five highest; see ADR 0010 stage 13); Sasso di Magnello's 2,731 m, which looks like Madone's and no record corrects.

## Clean-up (2026-10-17)

The open items of stages 2 to 10 were read against the current outputs and fix lists; fixes in each fix list's section "Europe and the Americas clean-up (2026-10-17)".

Fixed by earlier rules: Peña Trevinca Norte (Q12397465, 2,041 m, 1.7 km from Trevinca), joined to Trevinca in stage 2 because the ID file could not then split a feature, is a peak of its own (`not_same_peak`), by the qualifier rule of stage 10 and its own item, whose height Copernicus GLO-30 confirms (2,040 m within 400 m), not by prominence: it stands about 10 m above the col. The stage-2 `same_peak` entry still lists it and is overridden. The Bodrog's trace began on HydroRIVERS' segment of the Latorica's last 9.4 km, the one nearest Wikidata's source point, so its first 12 km lay along the Latorica; it now starts on its own first segment, 0.7 km below the meeting at Zemplín (58 km drawn, 67 before; Wikidata 67 km), and the Ondava's end moves 0.7 km to meet it. Montagne de Suerme's only area, 38 ha, a protected area's, is hidden, as Kroppefjäll's parts. 33 peaks among a range's five highest show their name without Wikipedia's disambiguator, from GeoNames' name or another label ("Ruen (peak)" as Ruen, "Golyam Perelik (peak)", "Profitis Ilias, Thira"…), as Mount Victory (ADR 0015, stage 2); stage 3 had left these, so this extends that precedent, and the owner kept it (2026-10-18), as for the 4 in South America and 22 in North America.

Checked and left: the two Dniester Hills items are two plateaus about 100 km apart, drawn under different names; Kobilica is drawn on a 2,521 m top fitting its 2,528 m (Wikidata's point is on another top, 3.3 km west); Falkenfluh and Schwarzkogel have no source giving their names bare. Still open: the peaks drawn off their summit with no record on it (stages 3 to 5); GMBA's Antrim Plateau linked to an Australian item; transliterated English labels.

Held for the owner: Merkys, Sázava and Glan, whose Natural Earth lines lie a few km off HydroRIVERS' course (leave, or redraw from HydroRIVERS as an exception like the Paraguay's); the disambiguators in about 670 lesser peaks' names on the Europe and Americas maps (apply the same rule to all, or leave).

Results: 92,768 peaks (92,767 before: Peña Trevinca Norte); four Caucasus peaks show Asia's corrected heights; rivers 1,136 and terrain 365, as before. Tests: `tests/test_europe_americas_cleanup.py`.

## Owner's decisions (2026-10-18)

The clean-up's held items, decided by the owner, with South America's and North America's (ADR 0012 and 0014, owner's decisions of 2026-10-18). Fixes in the fix lists' sections "Europe and the Americas, owner's decisions (2026-10-18)" and "North America, owner's decisions (2026-10-18)".

**Disambiguators in all peak names.** The clean-up's rule for a range's five highest (a `name` entry showing the bare name where one of the peak's own records gives it, as Mount Victory, ADR 0015 stage 2; kept by the owner) now covers every peak on the Europe, South America and North America maps: 181 entries, 80 in Europe ("Okolchitsa (peak)", "Croaghaun, County Carlow", "Puig Estela (Riudaura)", "Gandstock (2098)"…), 43 in South America, 58 in North America. Each is keyed on the record that gives the bare name: a GeoNames record (159), else the Wikidata item (22), since Oceania's map reads Chile's and the United States' GeoNames dumps without those items, and a GeoNames-keyed entry whose name only Wikidata gives stops its build (Guallatiri, 2026-10-18). Eleven use a source's spelling with other capitals or accents ("Veliki Vrh", "Profítis Ilías", "Cerro el Yerbanís"). Of 616 names in the "X (Y)" or "X, Y" form on the three maps (the clean-up's "about 670" also counted the 59 it fixed), 435 are left: no record gives the bare name (283 in Europe, 241 of them Wikidata items without a GeoNames record; 131 in South America; 15 in North America); GeoNames' inverted qualifiers, which are part of the name ("Skålnatten,store"); "Bois Noirs (Livradois)", whose only bare form is lower case; "Roßkopf (Tuxer Alpen)", whose only bare form is French "Rosskopf". The "X - Y" forms (49 in Europe, "Kobyła - 1232 m npm Tatry", "Mont Lozere - Pic Cassini") are not Wikipedia's disambiguators and are left. Counted on the other maps, not changed: Africa 18 such forms (10 with the bare name in a source), Asia 188 (23), Oceania 11 (10), Antarctica 58 (5), Atlas 2 (1); some are alternate names or inverted articles, not disambiguators. "Otryt (mountain range)" now shows as Otryt, which hides that it is a range filed as a peak (stage 8's rule may apply; not reviewed).

**Historical states** are left out of the Countries line (ADR 0010, owner's decisions of 2026-10-18): on this map the Sal, Cheptsa, Sviyaga, Istra and Pshish (Soviet Union, Russian Empire) and Lubusz Land (Lands of the Bohemian Crown, Kingdom of Poland).

**Unchanged, by the owner's decision:** Merkys, Sázava and Glan, whose Natural Earth lines lie a few km off HydroRIVERS' course.

Results: 92,768 peaks, as before; 80 names changed. Tests: `tests/test_europe_americas_decisions.py`.

## Qualifiers in peak names on every map (2026-10-18)

The owner chose to finish what the decision above left: Wikipedia's qualifiers in every peak name ("Mount Blue (Maine)", "Ruen (peak)", "Croaghaun, County Carlow"), on all eight maps.

1. **A record's bare name, on the other maps.** The rule above (a `name` entry showing a bare name one of the peak's own records gives) now covers Africa, Asia, Oceania, Antarctica and the Atlas: 44 entries ("Djebel Ghorra (Jendouba)", "Gamsberg (Namibia)", "Tiger Hill, Kargil", "Paya Taung(Sagaing)", "Mount D'Urville, Antarctica"…), keyed on the GeoNames record that gives the name, else the Wikidata item; "Baya, Ganassi" shows a merged item's label, Baya Mountain.
2. **Else the label without its qualifier (`trim`).** Where no record gives the bare name, an entry with `trim: true` shows a source's name with its qualifier cut off: all after the first comma ("X, Y"), else a bracket at the end ("X (Y)"); `without_qualifier` in `pipeline/features/peaks.py`. It is still checked against the peak's own names, so an entry cannot make up a name, only drop the qualifier (and start it with a capital, as every map name: "гора Улутау (Халиловский сельсовет)" as Гора Улутау). 534 entries: Iranian, Turkish and Japanese items qualified by province or county ("Mount Zarrin (Damavand County)", "Mount Küre (Ankara)", "Mount Kunimi (Tokushima)"), Russian labels qualified "(гора)", Polish peaks qualified by range in German ("Kobyła (Isergebirge)"), Andean items qualified by province ("Kunturiri (Sajama)"), heights ("Kalantzi (1331 m)"), and the three the decision above left for their spelling ("Roßkopf (Tuxer Alpen)", "Bois Noirs (Livradois)"). Several peaks now share a name (four Kunturiri, two Mount Bibi Shahrbanu), as their sources' bare names do.
3. **Kept as they are:** qualifiers that tell summits of one mountain apart ("Jabal Harf Tila (major)" and "(minor)", "Mount Currie (NW summit)", "Meall nan Eun (eastern summit)", "Chandra Parbat (South)", "Veliki Međed (Sjeverni vrh)"), unnamed peaks known by their qualifier ("P. 6809 (NW RIMO)"), numbers ("Peak 11,272"), GeoNames' inverted qualifiers ("Skålnatten,store", "Ringstindane,østre"), Spanish inversions ("Tabar, Sierra de"), the "X - Y" forms, and Antarctica's inverted names (below).

**Held for the owner:**
- Antarctica's 52 inverted names from GeoNames ("Beck, Mount", "Satellite, The", "Romanovskogo, gora", "Lowel Thomas, Monte"): cutting the end would leave "Beck"; turning them round ("Mount Beck") would be a name no source gives.
- Dual names in brackets: Mount Ellery (Barumpa), Mount Abrupt (Mount Murdadjoog), Mount Humphries (Whakaihuwaka), Mount Laurie (Îyâmnathka), Anû Kathâ Îpa (Bald Eagle Peak); alternate names: Col Burgiou (o Burgion), Kel Kaya (Dermen Kaya), Kučko Ramo (Trorogi krš), Chorna Hora (Pip Ivan), "Picco di Mezzodì / Weissenfelser Mittagskogel / Poldnik (Kopa)", Leolaco (Dai-Sua), Mount Troun (Sakib).
- GeoNames' "(historical)", a name no longer in use: Kohala, 1268 Feet Mountain, Mong Fo Shan.
- "Republic (peek)".
- Ranges or fields filed as peaks: Sverdrupfjella (H.U.), Манырак (горы), Лагуна-Бланка (вулканическое поле).
- Labels that are not a name: "Red Mountain is located in Wadi Maqsi, specifically Wadi Falah…", "Hassan Tayara (film)", "Mountain in Minō, Osaka prefecture, Japan", "Vevčani (North Macedonia : Opština)", "Stari Grad Kaštela(Pećine)", "Ben Bulben, Gleniff and Glenade Complex", "Steamboat Springs, Nevada".

**Decided (owner's decision, 2026-10-18): Kamchatka volcanoes under their Russian names.** Seven Kamchatka volcanoes on the Asia map have only two labels in Wikidata, an English translation and the Russian name, and the English one without its qualifier would be an ordinary English word: Big, Yellow, Pan, Bear, Oval, Tundra and Central ("(volcano)", "(volcano in Kamchatka)"). They are shown under their Russian label without its qualifier, in the Latin script: Bolshoy, Zhyolty, Kastryulya, Medvezhy, Ovalny, Tundrovy, Tsentralny, as the Latin labels of their neighbours read (Kamenisty, Polovinny). No source spells them so, so the entries (`transliterate: true`, keyed on the items) are checked against the Russian label put into the Latin script by English Wikipedia's rules for Russian (WP:RUS; `transliterated` in `pipeline/features/peaks.py`): "е" is "ye" at the start of a word and after a vowel or a sign, "ё" is "yo", and "-ий" and "-ый" at the end of a word are "-y". The owner chose this over the Cyrillic labels (Большой), which the existing rule allowed.

Tests: `tests/test_peak_qualifiers.py`, `test_set_name_trims_only_a_qualifier_at_the_end` in `tests/test_peaks.py`.
