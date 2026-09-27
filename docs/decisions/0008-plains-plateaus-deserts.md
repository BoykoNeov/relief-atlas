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

**Trial of outlines grown from elevation (2026-09-27).** For nine test features we grew an outline from the named point across flat ground (Copernicus GLO-90 at ~400 m; "flat" = height range within 3.6 km below a threshold; all points competing for land; one set of settings per feature type) at three strictness levels. An outline counted as real only if its area changed less than twofold between loose and strict. Result: 1 pass (Mitidja), 3 half-right (Hodna, Tadla, Chelif: right where the plain meets mountains, arbitrary where it meets a neighbour), 5 fail (Gharb, Haouz, Saïss, Moroccan Meseta, Sersou). Elevation finds an edge only where a plain runs into mountains; most named plains here open onto other low ground, where the edge would be our invention. The trial's files were kept outside the repo (`W:\temp\claude\terrain_outlines\`); no elevation data entered the pipeline.

## Decision

- **Outlines come from Natural Earth only**, drawn as a blurred edge (never a crisp line), with "approximate extent" in the panel. A polygon is drawn when at least 25% of its area lies inside the region's extent (the Sahara, 27%, is kept; Ténéré, 9%, and Tassili oua-n-Ahaggar, 17%, are not). Its mapped area is computed from the whole polygon, not the part on the map.
- **Everything else is a named point**, shown as a label with a padded click area, and "location only" in the panel. No outline is drawn, estimated or grown for it.
- **Which points:** Wikidata items of the classes above whose coordinate is in the extent and that have at least 2 sitelinks. Items with 1 are mostly bot imports of GeoNames records. GeoNames is not a source for these features.
- **Type shown:** the most specific Wikidata class (chott, erg, hamada, plateau, plain, desert, in that order), else Natural Earth's class, unless a reviewed override says otherwise.
- **Mountains are never taken from here.** Natural Earth's `Range/mtn` polygons are not read, and a Wikidata item that is a mountain range as well as a plateau (Hoggar) is dropped: mountains come from GMBA only (ADR 0003).
- **The Sahara is a background region:** the large r1 label, no click area, and the parent of every feature, outlined or named point, whose label point lies inside its outline (28 in the Atlas region, including Chott el Djerid and Tanezrouft). Features outside it have no parent.
- **Source errors are fixed in `pipeline/features/terrain_overrides.yaml`**, one reviewed entry each, with a reason: dropped, reclassified, merged duplicates, misspelt names.
- **Label density:** a feature's name appears at the first zoom where no better-known name (by sitelinks) is within 120 px, and never before a floor set by its sitelinks (20+: zoom 3, 10+: 4, 5+: 5, else 6). The floor applies during placement, so a minor name alone in the desert cannot take the room of a famous one nearby.

## Consequences

- Plains and plateaus north of the desert cannot be "click the outline" quiz questions, only "click the name" or "where is X" with a tolerant radius.
- A plain enclosed by mountains (Mitidja, Hodna) could get a grown outline later, one reviewed feature at a time; the trial showed that does not scale.
- River drainage basins are a separate question (HydroBASINS, same licence as HydroRIVERS); not done.
- Names on the map are HTML markers without collision handling, like the range labels, until the EB Garamond glyph step exists. At wide zooms some overlap range names (Rharb over Rif).

## Implementation notes (2026-09-27)

`pipeline/features/terrain.py` builds `data/out/<region>/terrain.json` and `terrain.geojson` (outlines only). Atlas: 47 features, 12 outlined, 35 points.

- **Wikidata snapshot** `wikidata_terrain` (`pipeline/sources/wikidata.py`, `fetch_terrain`): one query per (class, country) pair, plus every Natural Earth polygon's Wikidata ID. The classes were read off known items, not recalled: Mitidja (plain `Q160091`), Rharb (plain + lowland `Q193071`), Tademaït (plateau `Q75520`), Tanezrouft (desert `Q8514`), Erg Chech (erg `Q319120`), Hamada du Drâa (hamada `Q757301`), Chott Melrhir (chott `Q1335003`).
- **Natural Earth errors found**, each in `terrain_overrides.yaml`: the Iberian Peninsula classed Plateau (dropped), Jabal Nafusah classed Plain (it is the escarpment above the Jafara plain) and spelt "Nafüsah", Tassili n'Ajjer classed Desert (a sandstone plateau).
- **Wikidata issues found:** Hoggar classed plateau (dropped, see above), "Algerian Desert" is the Sahara within Algeria (dropped), "plateau du Tinrhert" (Q16670408) duplicates Natural Earth's Hamada de Tinrhert (merged), "Fadnoun-Plareau" misspelt. French-only labels start in lower case; the first letter is capitalised.
- **Salt lakes (chotts)** are not in Natural Earth's lakes layer, so the basemap does not paint them; they are named points. Natural Earth's separate dry-lake layer (`ne_10m_playas`, public domain) does outline five of them (Djerid, ech Chergui, Melrhir, Fejej, Gharsa; checked 2026-09-27). Not added: the owner asked for names only; adding it is their call.
- **Elevations below sea level are kept** (Chott Melrhir −35 m, Shatt al Gharsah −17 m, Chott Merouane −41 m); only 0 is treated as missing.
- **Area:** where Wikidata states an area and an outline exists, both are shown, with a footnote that they can differ widely (Grand Erg Oriental: 185,000 km² stated, ~127,000 km² mapped).
- **IDs:** a merged pair gets one internal ID recorded under each key, as for peaks.
