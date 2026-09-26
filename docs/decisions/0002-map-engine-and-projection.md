# 0002 — Map engine and projection: MapLibre, globe when zoomed out, Web Mercator when zoomed in

- Status: accepted
- Date: 2026-09-26

## Context

The design mockup rendered each view as one picture in Lambert Azimuthal Equal-Area centred on the region, with neighbouring land baked in as grey relief.

MapLibre GL JS supports exactly two projections: `mercator` (Web Mercator) and `vertical-perspective` (a globe seen from space). Its `globe` preset interpolates from vertical-perspective to Mercator between zoom 10 and 12; the interpolation zooms are configurable. No custom projections (source: MapLibre style spec, `ProjectionDefinition`, checked 2026-09-26).

Options considered:

| Option | Gain | Cost |
|---|---|---|
| (a) Web Mercator only | Simplest | Africa visibly distorted at continent scale; scale bar varies with latitude |
| **(b) MapLibre globe → Mercator** | True shapes at continent zoom; best-in-class label placement (curved labels along lines, collision handling) | Neighbour greying becomes an approximation |
| (c) OpenLayers with a custom projection | Keeps the exact Lambert look and allows true grey relief via layer clipping | Weaker label placement on a label-heavy map; heavier |
| (d) Pre-rendered picture per view | Fastest demo, matches mockup exactly | No free pan/zoom; drill-down needs zooming |

## Decision

Option (b). MapLibre with vertical-perspective at continent zooms, switching to Web Mercator for regional zooms. The switch zoom is a tuning parameter (start around zoom 4–6, not the preset's 10–12).

## Consequences

- Raster basemap tiles are produced in Web Mercator. The Lambert parameters from the mockup are kept for static preview renders only.
- "Neighbouring land in grey relief" is no longer baked into the raster. It becomes a runtime fill layer over "land minus focus region", pale and semi-opaque. It approximates the mockup's look but is not identical.
- Curved labels for large ranges come from MapLibre's line placement along a centreline we compute in the pipeline.
- EB Garamond must be converted to MapLibre glyph files (SDF `.pbf`) in the pipeline.
- Revisit only if the grey-relief look proves essential; then OpenLayers (c) is the fallback.
