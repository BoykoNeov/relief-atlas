# 0003 — GMBA is the only source of mountain outlines, at every level

- Status: accepted
- Date: 2026-09-26

## Context

Natural Earth's Atlas Mountains polygon includes the Rif. GMBA draws range borders along rivers and valleys. Taking the parent outline from one source and the children from the other makes the outline jump on drill-down and lets children spill outside their parent. The mockup already shows the mismatch: its six sub-ranges sum to about 330,000 km², while its Natural Earth parent reads 680,300 km².

GMBA Mountain Inventory v2.0 is CC BY 4.0 (see `docs/licensing.md`), has 8,327 ranges (one polygon each, counted in the downloaded file) in a hierarchy of up to 10 levels, a stable `GMBA_V2_ID`, and a Wikidata ID where one exists.

## Decision

Every mountain outline at every hierarchy level comes from GMBA v2. Natural Earth is not used for mountain geometry.

## Resolved 2026-09-26: parents have their own polygons, and they equal the union of their children

Checked against the downloaded file `GMBA_Inventory_v2.0_standard.shp` (the "all layers" file, sha256 in `pipeline/sources/manifest.yaml`). The smaller "Basic" and "300 selection" files are non-overlapping subsets and cannot answer this.

- 8,327 polygons, one per `GMBA_V2_ID` (all unique), levels 1–10: 9 / 46 / 178 / 875 / 1,855 / 2,875 / 1,862 / 501 / 119 / 7.
- Every parent range is its own polygon (e.g. Atlas Mountains `10076`, level 4). `MapUnit` = `Aggregated` marks parents (1,610), `Basic` marks leaves (6,717). Together with one mislabelled record (below) that makes 1,611 parents.
- Children tile their parent. Worldwide, the children's areas sum to the parent's area for 1,610 of 1,611 parents. In Africa (137 parents, 692 children), checked exactly: parent minus union of children, union minus parent, and overlap between siblings are all below 1e-12 of the parent's area, i.e. zero up to rounding.
- **Unnamed support polygons** (`Feature` = "Support polygon - unnamed", 539, all leaves; 537 have names ending in "(nn)", e.g. "Anti-Atlas Range (nn)") fill the part of a parent that no named child covers, so the children cover the parent.
- **Named support polygons** (`Feature` = "Support polygon - named", 483) are a different thing: GMBA's own groupings with descriptive names, e.g. "Horn of Africa Highlands" (`14260`, has a Wikidata ID), "Southern Rift Mountains" (`18512`), "Northern Highlands" (`19273`, Cameroon). 204 of them are parents, 279 are leaves, 27 have a Wikidata ID. None ends in "(nn)". They are real drill-down levels, but their names are often GMBA's, not established ones.
- The Rif (`11775`) is a sibling of the Atlas Mountains under Maghreb Mountains (`19041`), not part of it.
- One anomaly, outside our regions: "De Long Mountains (nn)" (`15806`, Alaska) is marked `Basic` but has a child covering 5% of it. The pipeline check (below) will report it; we leave it as is.
- 22 polygons are invalid as shipped; `shapely.make_valid` repairs them before any geometry operation.
- The `Area` field (km²) agrees with our own equal-area computation (EPSG:6933) to within about 1% for 98% of features. We still compute "mapped area" ourselves.
- The attribute table is UTF-8 (the `.CPG` file says so and the bytes confirm it). Read it with `encoding="utf-8"`.

**Rule applied:** use GMBA's own parent polygons. Both branches of the original rule give the same outline here, so drill-down never jumps.

**Pipeline check (`pipeline/features/gmba_check.py`, written 2026-09-27; tests in `tests/test_gmba.py`):** after `make_valid`, flag any child with more than 1e-6 of its area outside its parent, and any `Basic` feature that has children. It also checks that each ancestor path is consistent (ends with the feature's own ID, parent exists one level up). The region build (`pipeline/features/gmba.py`) runs it and stops on any problem. First run, 2026-09-27: attribute rules worldwide, 0 problems apart from the known De Long Mountains record; geometry rule worldwide (8,318 children, about 6 minutes), 0 problems, largest outside share 4.7e-12; Atlas region 5.3e-13.

### Attribute fields (as shipped; shapefile names are cut at 10 characters)

| Field | Meaning |
|---|---|
| `GMBA_V2_ID` | Stable integer ID → our `gmba_id` |
| `GMBA_V1_ID` | ID in inventory v1 (text, often empty) |
| `MapName`, `DBaseName`, `AsciiName` | Display name, database name, ASCII name |
| `Name_EN`, `Name_FR`, `Name_DE`, `Name_ES`, `Name_PT`, `Name_RU`, `Name_ZH`, `Name_AR` | Names in eight languages |
| `LocalNames` | Free text, "name (language); …" |
| `WikiDataUR` | Full Wikidata URL (`https://www.wikidata.org/wiki/Q…`); 5,924 of 8,327 have one. Strip to the QID for our `wikidata` field |
| `Hier_Lvl` | Hierarchy level, 1 (continent) to 10 |
| `Path`, `Path_ID` | Ancestor chain as names / IDs, joined by " > ". The parent is the second-to-last entry of `Path_ID` |
| `Level_01` … `Level_10` | The same chain as separate columns |
| `MapUnit` | `Aggregated` (has children) or `Basic` (leaf) |
| `Feature` | Kind: mountain range, sub-range, support polygon, highland/plateau, island, (sub)continent, … |
| `Area`, `Perimeter` | GMBA's own values. `Area` is km² (matches our computation). `Perimeter` looks like km from its values, but the file does not say |
| `Elev_Low`, `Elev_High` | Elevation range in metres. High Atlas reads 4,090 m against Toubkal's 4,167 m, so this is a gridded elevation value, not a summit height. Not our "highest point" (ADR 0007) |
| `Select_300` | "x" if in the 300-range selection |
| `Countries`, `CountryISO` | Countries touched |
| `ColorAll`, `ColorBasic`, `Color300` | GMBA's own map colour indices (not used) |

## Consequences

- Natural Earth's "Atlas includes the Rif" grouping appears only as a footnote.
- GMBA's river-following borders are a method choice and will sometimes differ from textbook maps. The UI says outlines are from GMBA.
- Areas are "mapped area" computed from GMBA polygons in an equal-area projection.
- Unnamed support polygons ("… (nn)") are not real ranges but must stay in the data, or the children would no longer cover the parent. How the UI and quizzes treat them, and the named groupings, is **not decided yet**.
