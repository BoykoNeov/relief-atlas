# 0006 — Private single-user app; rivers from Natural Earth, HydroSHEDS v1 fills gaps

- Status: accepted
- Date: 2026-09-26

## Context

HydroSHEDS v1 (including HydroRIVERS) covers the whole world, Africa included. Its licence (Technical Documentation v1.4, Appendix A) restricts *distribution*: only inside a derivative product under an equally protective end-user licence, with protection against copying. That rules it out for a public web app. HydroSHEDS v2 is CC BY 4.0 but, as of 2026-09, covers only the Americas.

HydroRIVERS has no river names. Using it as the basis means matching every named river to its segments and checking the results.

Natural Earth rivers already carry names and Wikidata IDs, but they are coarse at deep zoom and lack some important rivers (in the Atlas region: the Drâa, Ziz and Chelif).

## Decision

- The app is private: used only by its owner, not published or distributed.
- **Natural Earth is the basis for rivers.** No name matching is needed. Which river flows into which comes from Wikidata (`P403` mouth, `P974` tributary).

### Rule: gap-filling rivers from HydroRIVERS

1. A river qualifies when we want to show or quiz it, it has a Wikidata item, and Natural Earth does not have it. One exception (owner's choice, ADR 0012, stage 10): the Paraguay's upper course, which no Natural Earth line draws, is traced and joined to the Paraguay's Natural Earth line (`joins` in the list).
2. Each qualifying river is one entry in a hand-maintained list (`pipeline/features/river_gapfill.yaml`): Wikidata ID, name, and the HydroRIVERS ID of its mouth segment (the point where it ends, picked once by hand). Where Wikidata has a source point, record that too.
3. The pipeline traces the main stem upstream from the mouth segment automatically. At each fork it follows the branch with the larger upstream area. If a source point is recorded, the trace must reach it.
4. Each traced river is checked by eye once against a reference map, and marked `checked: <date>` in the list. Unchecked entries do not appear in the app.
5. Gap-filled rivers carry `hyriv_id` and a provenance tag, so the credits screen can show the HydroSHEDS copyright statement (Exhibit B).
6. Nothing else from HydroRIVERS is used. Rivers are never added from it without a list entry.

Starting list: Drâa, Ziz, Chelif.

## Consequences

- Rivers look coarse when zoomed in far. Acceptable for the first milestone; revisit if deep zoom needs better rivers.
- Gap-filled rivers are drawn in more detail than Natural Earth ones. Simplify them to a similar level so the map doesn't look uneven.
- If the app ever becomes public, re-check `docs/licensing.md` first. Gap-filled rivers would then need written permission from the HydroSHEDS team, or replacement with HydroSHEDS v2 once it covers Africa.
- **Update, 2026-11-28 (owner's decision): the source repository is public, the app and its data are not.** The repository holds code and hand-made lists only; `data/` is gitignored, so it holds no HydroSHEDS data (`river_gapfill.yaml` has segment IDs and Wikidata points, not geometry). Anyone who wants the map builds it on their own machine (`pipeline/build_all.py`), downloading HydroRIVERS from WWF under WWF's own terms. This is not distribution of HydroSHEDS by us. It holds only while we never publish: the built `data/out` files (their `rivers.geojson` carries traced HydroRIVERS lines), a built `app/dist`, a hosted copy of the app, or a data release. Any of those is the "public web app" above and needs the permission or the HydroSHEDS v2 switch first. This is our reading of the licence text, not legal advice.

## Implementation notes (2026-09-27)

`pipeline/features/rivers.py` builds `data/out/<region>/rivers.json` (index) and `rivers.geojson` (lines).

- **Natural Earth has only 4 rivers in the Maghreb** (Moulouya, Sebou, Oum Er-Rbia, Sous), so the owner widened the starting list to 12: Drâa, Dadès, Medjerda, Chelif, Tensift, Ourika, Ziz, Loukkos, Seybouse, Massa, Rhumel, Ouergha (Wikidata items with about 20 or more Wikipedia articles, plus tributaries of rivers already drawn).
- **Rivers outside Africa are drawn too.** Every Natural Earth river touching the region extent is shown and clickable (Tagus, Guadalquivir, Ebro, Tiber and so on), whole, including the parts outside the extent. Owner's choice.
- **Tracing (rule 3), as built:** with a Wikidata source point, the river is the path *downstream* from the segment nearest that point (searched only within the mouth's basin, at most 5 km away) to the mouth. Every segment has one downstream neighbour, so that path is unique. Without a source point, the trace goes upstream from the mouth along the larger branch. Following the larger branch first and checking the source afterwards failed on three of the first twelve rivers: it turned up the Oued Mellègue instead of the Medjerda (45 km off), missed the Loukkos's source by 10 km, and would take the Ziz up another wadi. A river therefore ends at its recorded source point, not at the tip of the headwater stream above it.
- **Special cases, each written in `river_gapfill.yaml`:** the Drâa stops at its source point, where two branches of almost equal size meet; the other is the Dadès, and 910 + 186 km make Wikidata's 1,100 km. The Ziz stops where a large branch joins, taken as the start of the Oued Daoura (its Wikidata mouth); that is about 140 km north of Wikidata's mouth point. The Chelif does not use Wikidata's source point: traced from it, the river measures 538 km, while the larger branch measures 659 km, closer to Wikidata's 725 km. The Dadès is nested under the Drâa (`flows_into`), because Wikidata gives a reservoir as its mouth.
- **Who checks (rule 4):** the owner chose that Claude checks each trace against Wikidata's source and mouth points on the relief, and the owner then reviews an overview image. `python -m pipeline.features.rivers <region> --preview DIR` draws one image per river, plus the overview. Entries record `checked` and `checked_by`.
- **Simplification:** traced lines are simplified with a tolerance of 0.005°. That gives a mean point spacing of 3.4 km, the same as Natural Earth's Maghreb rivers (measured).
- **Lengths:** the displayed length is Wikidata's stated length. The drawn line's geodesic length is kept as "mapped length" and shown only when Wikidata has none. Natural Earth lines run 14–43 % short in this region, and traced rivers that stop at a named source can be much shorter than a stated length that counts a headwater stream (Seybouse: 107 km drawn, 225 km stated). The panel footnotes the difference.
- **Nesting:** a river's parent is the drawn river it flows into: `flows_into`, else its Wikidata mouth (P403), else a drawn river that lists it as a tributary (P974). The downstream end of a gap-filled tributary is joined to its parent's line when it stops within 10 km of it.
- **IDs:** keys are the Wikidata ID, every Natural Earth `ne_id` of the river, and the HydroRIVERS mouth segment of a gap-filled river.
- **Map:** rivers are drawn at every zoom. Natural Earth's own `min_zoom` for these rivers is 7 or more, beyond the basemap's zooms. Widths follow the scale-rank formula, scaled up for the screen and with a light edge underneath. Gap-filled rivers get rank 9, like Natural Earth's Maghreb rivers.
- **Attribution:** the HydroSHEDS Exhibit B statement (Technical Documentation v1.4, p. 29) and the HydroRIVERS citation travel in `rivers.json`. The panel shows them for every gap-filled river, and the map's attribution line names HydroSHEDS.
