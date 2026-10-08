# Option 2 trial: outlines for plains/plateaus grown from elevation (2026-09-27)

Data: Copernicus GLO-90 read at ~400 m (173 tiles, lat 29-38, lon -10..11), in Atlas LAEA metres.
Method (grow.py): "flat" = height range within 3.6 km below a threshold; each seed (GeoNames point)
grows through flat ground within a height band around its own height; all 14 seeds compete, so
each flat cell goes to the nearest seed through flat ground. Small gaps closed, holes filled.
One parameter set per type, three levels:

| level  | plain: relief / band | plateau: relief / band |
|--------|----------------------|------------------------|
| loose  | 90 m / +-300 m       | 90 m / +-400 m         |
| middle | 60 m / +-200 m       | 60 m / +-300 m         |
| strict | 35 m / +-120 m       | 35 m / +-200 m         |

Stability test: loose area / strict area <= 2 means the ground sets the edge.
Wikidata has no stated area (P2046) for any of these items, so no outside figure to compare with.
Overlap with GMBA mountain outlines is 0 km2 for all plains, but that is expected by construction
(GMBA outlines rugged ground, the flat rule excludes it) and proves nothing.

| feature | loose / middle / strict km2 | ratio | verdict by eye (preview_*.png) |
|---|---|---|---|
| Mitidja | 1158 / 941 / 628 | 1.8 | passes; edges follow the Blida Atlas foot and the Sahel hills |
| Hodna | 10915 / 7185 / 4460 | 2.4 | half-right: north and south edges hug the mountain feet, but the west edge is where it meets the Sersou seed (competition), and loose leaks west into the High Plateaus |
| Chelif | 1319 / 842 / 580 | 2.3 | only the lower plain near Relizane; did not run upstream. Borderline |
| Tadla | 5371 / 3988 / 2366 | 2.3 | east edge follows the Atlas foot; west edge is a straight line where it meets the Meseta seed, i.e. set by the competition, not the ground |
| Gharb | 11399 / 7257 / 3532 | 3.2 | strict looks like the real Gharb; middle runs ~150 km south down the coast |
| Meseta Marocaine | 21150 / 15614 / 4222 | 5.0 | fails, as expected (the control case) |
| Haouz | 10002 / 3800 / 1498 | 6.7 | fails; splits a continuous lowland with Meseta and Abda arbitrarily |
| Saïss | 1072 / 209 / 56 | 19 | fails; cause unexplained. The GeoNames point (34.02 N, 5.04 W) is ~3 km from Fès (34.03 N, 5.00 W), on the plain's eastern rim (Meknès is at 5.55 W), so the point may sit on the edge. Not re-run with a moved point (that would be per-feature tuning) |
| Sersou | 418564 / 51901 / 16164 | 26 | fails; spreads across the whole High Plateaus |

Neighbours (not test cases): Triffa 7.0, Angad 198, Bel Abbès 11, Ghriss 5.0, Abda 107. All unstable.

Pattern: edges come out right where a plain meets mapped mountains (Mitidja, Hodna north/south, the
east side of Tadla). Where a plain opens onto other low ground (Gharb to the south, Haouz / Tadla /
Meseta / Abda, Sersou), the edge comes from the threshold or from the neighbouring seed.

Verdict: 1 pass (Mitidja), 3 half-right (Hodna, Tadla, Chelif), 5 fail out of 9. Not worth building as a general
method. It could give outlines for a handful of mountain-enclosed plains, each checked by eye.
