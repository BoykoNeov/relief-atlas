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

1. A river qualifies when we want to show or quiz it, it has a Wikidata item, and Natural Earth does not have it.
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
