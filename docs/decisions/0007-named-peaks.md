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
- **Height shown (default rule):** Wikidata stated height, else GeoNames stated height, else Natural Earth. If a peak has no stated height, show the elevation-model value at the summit prefixed with "≈" and note that it comes from the model. All values are stored with provenance. When sources differ by more than 5 m, the panel footnote says so (e.g. Toubkal: Natural Earth 4,165 m, others 4,167 m).
- **Map density:** peaks get an importance score like other features (sitelinks, height, prominence when available). Only the top peaks show at each zoom level; the rest appear as you zoom in.

## Consequences

- Many peaks will have a name but no stated height. They show "≈" heights from the elevation model, or no height until the DEM is in the pipeline.
- GeoNames `MT` mixes true summits with broader mountain areas. The pipeline should snap each point to the local elevation high within a small radius, and flag points that don't sit near a high.
- Peaks are a new quiz set ("click the peak") once there are enough per region.
