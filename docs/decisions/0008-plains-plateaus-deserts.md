# 0008 — Plains, plateaus and deserts: Natural Earth outlines where they exist, names only elsewhere

- Status: accepted
- Date: 2026-09-27

## Context

The product covers plains, plateaus, basins and deserts as well as mountains and rivers (CLAUDE.md, product pillars). These features have no agreed boundaries. What the cleared sources hold for north-west Africa (checked 2026-09-27):

| Source | What it has here |
|---|---|
| Natural Earth `ne_10m_geography_regions_polys` | Soft outlines for Saharan features only: the Sahara, the Grand Ergs, Erg Chech, Erg Iguidi, Hamada du Drâa, Hamada de Tinrhert, Tademaït, Tassili n'Ajjer, El Djouf, Murzuq. Nothing north of the desert. |
| Natural Earth `ne_10m_geography_regions_points` | Within the Atlas extent, only three capes. |
| Wikidata | Items classed plain, lowland, plateau, desert, erg, hamada or chott, with coordinates, names in many languages and sitelinks. The well-known northern plains (Gharb, Mitidja, Tadla, Saïss, Haouz, the High Plateaus, the Moroccan Meseta) exist only here, as points. |
| GeoNames | Hundreds of `PLAT` / `PLN` / `ERG` / `HMDA` points per country, most of them village-scale. |

**Trial of outlines grown from elevation (2026-09-27).** For nine test features we grew an outline from the named point across flat ground (Copernicus GLO-90 at ~400 m; "flat" = height range within 3.6 km below a threshold; all points competing for land; one set of settings per feature type) at three strictness levels. An outline counted as real only if its area changed less than twofold between loose and strict. Result: 1 pass (Mitidja), 3 half-right (Hodna, Tadla, Chelif: right where the plain meets mountains, arbitrary where it meets a neighbour), 5 fail (Gharb, Haouz, Saïss, Moroccan Meseta, Sersou). Elevation finds an edge only where a plain runs into mountains; most named plains here open onto other low ground, where the edge would be our invention. The trial's notes and scripts are in `docs/archive/terrain-outlines-trial-2026-09-27/`, its outlines and preview images in `data/trials/terrain-outlines-2026-09-27/` (not in git; moved out of a temp folder on 2026-10-08); no elevation data entered the pipeline.

## Decision

- **Outlines come from Natural Earth only**: its region polygons, and its playas (dry-lake) layer for salt lakes (added 2026-09-27, see below). Drawn as a blurred edge (never a crisp line), with "approximate extent" in the panel. A polygon is drawn when at least 25% of its area lies inside the region's extent (the Sahara, 27%, is kept; Ténéré, 9%, and Tassili oua-n-Ahaggar, 17%, are not). Its mapped area is computed from the whole polygon, not the part on the map.
- **Everything else is a named point**, shown as a label with a padded click area, and "location only" in the panel. No outline is drawn, estimated or grown for it. The owner's rule (2026-09-27): outlines where the sources we use have them; the rest stay names, and an outline may be added later one feature at a time, only from a credible source.
- **Which points:** Wikidata items of the classes above whose coordinate is in the extent and that have at least 2 sitelinks. Items with 1 are mostly bot imports of GeoNames records. GeoNames is not a source for these features.
- **Type shown:** the most specific Wikidata class (chott, erg, hamada, plateau, plain, desert, in that order), else Natural Earth's class, unless a reviewed override says otherwise. An override may also set a type no source gives: semi-arid scrubland, for the Caatinga (ADR 0012, stage 6), and tropical savanna, for the Cerrado (stage 7). Ice dome is a type of its own, for Antarctica's Domes A, C and F and Talos Dome, set by reviewed entries (ADR 0016, owner's decisions of 2026-10-18). A Wikidata salt pan is a chott, and an item of a class not queried can be added by a reviewed entry (ADR 0012, stage 7). The chott type is shown as a salt flat; salt lakes that hold water are a type of their own, as are seasonal lakes of mostly fresh water, and a local word in a feature's name (chott, salar, pan, kavir...) is explained in its panel (ADR 0012, stage 8).
- **Mountains are never taken from here.** Natural Earth's `Range/mtn` polygons are not read, and a Wikidata item that is a mountain range as well as a plateau (Hoggar) is dropped: mountains come from GMBA only (ADR 0003).
- **The Sahara is a background region:** the large r1 label, no click area, and the parent of every feature, outlined or named point, whose label point lies inside its outline (28 in the Atlas region, including Chott el Djerid and Tanezrouft). Features outside it have no parent.
- **Source errors are fixed in `pipeline/features/terrain_overrides.yaml`**, one reviewed entry each, with a reason: dropped, reclassified, merged duplicates, misspelt names.
- **Label density:** a feature's name appears at the first zoom where no better-known name (by sitelinks) is within 120 px, and never before a floor set by its sitelinks (20+: zoom 3, 10+: 4, 5+: 5, else 6). The floor applies during placement, so a minor name alone in the desert cannot take the room of a famous one nearby.

## Consequences

- Plains and plateaus north of the desert cannot be "click the outline" quiz questions, only "click the name" or "where is X" with a tolerant radius.
- A plain enclosed by mountains (Mitidja, Hodna) could get a grown outline later, one reviewed feature at a time; the trial showed that does not scale.
- River drainage basins are a separate question (HydroBASINS, same licence as HydroRIVERS); not done.
- Names on the map are HTML markers without collision handling, like the range labels, until the EB Garamond glyph step exists. At wide zooms some overlap range names (Rharb over Rif). (Since ADR 0010, stage 5, the app moves or hides the less important of two overlapping labels.)

## Implementation notes (2026-09-27)

`pipeline/features/terrain.py` builds `data/out/<region>/terrain.json` and `terrain.geojson` (outlines only). Atlas: 47 features, 12 outlined, 35 points; with the playas, 48 features, 16 outlined, 32 points. Each outlined feature records its layer (`outline_source`), which the panel credits.

- **Wikidata snapshot** `wikidata_terrain` (`pipeline/sources/wikidata.py`, `fetch_terrain`): one query per (class, country) pair, plus every Natural Earth polygon's Wikidata ID. The classes were read off known items, not recalled: Mitidja (plain `Q160091`), Rharb (plain + lowland `Q193071`), Tademaït (plateau `Q75520`), Tanezrouft (desert `Q8514`), Erg Chech (erg `Q319120`), Hamada du Drâa (hamada `Q757301`), Chott Melrhir (chott `Q1335003`).
- **Natural Earth errors found**, each in `terrain_overrides.yaml`: the Iberian Peninsula classed Plateau (dropped), Jabal Nafusah classed Plain (it is the escarpment above the Jafara plain) and spelt "Nafüsah", Tassili n'Ajjer classed Desert (a sandstone plateau).
- **Wikidata issues found:** Hoggar classed plateau (dropped, see above), "Algerian Desert" is the Sahara within Algeria (dropped), "plateau du Tinrhert" (Q16670408) duplicates Natural Earth's Hamada de Tinrhert (merged), "Fadnoun-Plareau" misspelt. French-only labels start in lower case; the first letter is capitalised.
- **Salt lakes (chotts)** are not in Natural Earth's lakes layer, so the basemap still does not paint them. Natural Earth's separate dry-lake layer (`ne_10m_playas`, public domain) outlines five of them. The owner at first asked for names only; on 2026-09-27 they asked for outlines wherever our sources have them, so the layer was added. Checked by eye against Wikidata's points and stated areas, and against an elevation model:
  - Chott el Djerid (5,050 km² mapped, 5,360 stated), Chott el Fejej (783), Shatt al Gharsah (Chott el Gharsa; 737 mapped, 1,300 stated) and Chott ech Chergui (1,269 mapped, 2,000 stated) are drawn. Each outline contains its own Wikidata point, except Chott ech Chergui's, which lies about 2 km outside it (a coarse point on a long, thin lake; accepted). Chott ech Chergui is new: Wikidata classes it as a lake, not a chott, so it was not a named point before; its type comes from Natural Earth's class (Playa → chott).
  - **Chott Melrhir's outline is dropped** (one entry in `terrain_overrides.yaml`). It covers 831 km² in the south-west corner of the basin, around Chott Merouane's Wikidata point. Melrhir's own point lies 15 km outside it. The ground below sea level there (Copernicus GLO-90 from the trial above, not in the pipeline) is one basin of about 7,500 km². Melrhir and Merouane stay named points; Melrhir's panel says why.
  - Natural Earth's Chinese name for Fejej (杰里德盐湖, "Jerid salt lake") is dropped: it is nearly the name it gives Djerid.
  - One unnamed playa without a Wikidata ID (9.2 E, 22.4 N) is skipped.
  - Salt-lake outlines get their own panel note ("small-scale outline of the salt flat"), not the "no agreed boundaries" note: a salt lake has a shore.
  - Chott ech Chergui's label (sitelinks 22) now takes the room of the Hautes Plaines label (14), which appears from zoom 6.5 instead of 4, by the label-density rule above.
- **Checked for other outlines, none found (2026-09-27):** Natural Earth's lakes layer has nothing in the extent; GMBA has no item matching any named point (its Wikidata IDs checked); the regions layer's other polygons are below the 25% rule. Wikidata's geoshapes (P3896) were not used: they are Commons map files licensed one by one, often derived from OpenStreetMap (share-alike), so each would need clearing first.
- **Elevations below sea level are kept** (Chott Melrhir −35 m, Shatt al Gharsah −17 m, Chott Merouane −41 m); only 0 is treated as missing.
- **Area:** where Wikidata states an area and an outline exists, both are shown, with a footnote that they can differ widely (Grand Erg Oriental: 185,000 km² stated, ~127,000 km² mapped).
- **IDs:** a merged pair gets one internal ID recorded under each key, as for peaks.
