# 0007 — Named peaks: many of them, and "highest point" means the highest named peak

- Status: accepted (height display rule is a default, open to change)
- Date: 2026-09-26

## Context

The mockup shows a "highest point" per range (Toubkal 4,165 m, Lekst 2,359 m). The highest cell of an elevation model often has no name and differs from published heights, so the owner chose named peaks. The owner also wants many named peaks on the map, not just a few famous ones.

Quick check of what exists for Morocco (2026-09-26):

| Source | Named mountains/peaks | With a stated height |
|---|---|---|
| Natural Earth elevation points | a handful (overview only) | all |
| Wikidata (instance of mountain, country Morocco) | ~11,000 items | **55** |
| GeoNames (feature codes MT, PK, MTS, HLL) | ~24,000 | **~400** (mostly MT) |

GeoNames also has a model height (`dem` column) for every point, and we will have Copernicus DEM.

## Decision

- **Peak sources:** GeoNames and Wikidata, plus Natural Earth elevation points for zoomed-out views. De-duplicate by the GeoNames ID stored on Wikidata items (`P1566`), then by name plus distance.
- **Which features count as peaks:** GeoNames `PK` and `MT` points; Wikidata items that are a mountain or summit. Mountain *ranges* (`MTS`) are not peaks. Hills (`HLL`) are excluded at first.
- **"Highest point" of a range** = the highest named peak inside its GMBA outline that has a stated height. Never the raw elevation-model maximum.
- **Height shown (default rule):** Wikidata stated height, else GeoNames stated height, else Natural Earth. If a peak has no stated height, show the elevation-model value at the summit prefixed with "≈" and note that it comes from the model. All values are stored with provenance. When sources differ at all (1 m or more), the panel footnote says so (e.g. Toubkal: Natural Earth 4,165 m, others 4,167 m). *Changed 2026-09-27 from "more than 5 m": that threshold hid Toubkal's own 2 m difference, the example this rule was written for.*
- **Map density:** peaks get an importance score like other features (sitelinks, height, prominence when available). Only the top peaks show at each zoom level; the rest appear as you zoom in.

## Consequences

- Many peaks will have a name but no stated height. They show "≈" heights from the elevation model, or no height until the DEM is in the pipeline.
- GeoNames `MT` mixes true summits with broader mountain areas. The pipeline should snap each point to the local elevation high within a small radius, and flag points that don't sit near a high.
- Peaks are a new quiz set ("click the peak") once there are enough per region.

## Implementation notes (2026-09-27)

`pipeline/features/peaks.py` builds `data/out/<region>/peaks.json`.

- **Sources:** GeoNames country dumps (daily-changing, kept as dated snapshots), a Wikidata SPARQL snapshot (instance of mountain `Q8502` or summit `Q207326`, per country), and Natural Earth elevation points. A single Wikidata query over the region, or one over all subclasses of "mountain", times out on the public endpoint.
- **Merging:** Wikidata's GeoNames ID (`P1566`) and Natural Earth's Wikidata ID first. A record without a GeoNames ID then joins a nearby record with the same name (after dropping words like Jbel/Djebel/Adrar and accents; within 3 km), or a similar spelling (within 1 km). Duplicates the rules miss go in `pipeline/features/peak_overrides.yaml`, each with a reason, checked by eye.
- **Wikidata items that GeoNames types as hill, ridge or range are dropped.** Bots tagged them all "mountain"; GeoNames' codes are finer. About 8,000 across the four countries.
- **Stated heights below 10 m are rejected** and kept in the record's `rejected` list: GeoNames uses 0 for unknown, and one Wikidata item says 2.498 m.
- **"≈" model heights are not shown yet.** The GeoNames `dem` value is stored (`model_height_m`), but it is an average around an unsnapped point, not the summit. It waits for the Copernicus DEM and the snapping step.
- Only peaks inside the region's GMBA outlines are kept. A peak whose GMBA outline misses its summit is counted in the outline it falls in (see CLAUDE.md, known data issues).
- **IDs:** a peak known under several source IDs (GeoNames, Wikidata, Natural Earth) gets one internal ID, recorded under each key. The build stops if two peaks that already have IDs would merge, or one would split, because that moves quiz progress. The exception is a `same_peak` entry in `peak_overrides.yaml`: that merge keeps the lower ID. A new Wikidata snapshot that links two existing peaks therefore needs a reviewed override before it builds.
- **Footnotes:** every height shown in the panel (highest point and the list of highest peaks) is footnoted when its sources differ.
