import { useEffect, useRef, useState } from "react";
import {
  addProtocol,
  Map as MapLibre,
  NavigationControl,
  Popup,
  setWorkerUrl,
  type FilterSpecification,
  type ExpressionSpecification,
  type GeoJSONSource,
  type MapLayerMouseEvent,
  type StyleSpecification,
  type SymbolLayerSpecification,
} from "maplibre-gl";
import type { Feature as GeoFeature, FeatureCollection, Point } from "geojson";
import "maplibre-gl/dist/maplibre-gl.css";
// MapLibre finds its worker next to its own module by default. That works in dev (vite.config.ts
// serves it unbundled) but not in the production bundle, so there Vite builds the worker and we
// pass its URL explicitly.
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import { Protocol } from "pmtiles";
import {
  crossesAntimeridian, displayName, mappedArea, peakHeight, peakName, terrainLabelClass, type Region, type Terrain,
} from "./data";

// Set once per page, not per map.
if (import.meta.env.PROD) setWorkerUrl(workerUrl);
addProtocol("pmtiles", new Protocol().tile);

const OUTLINE = "#1E5476";
const OCEAN = "#E8F0F2";
// Land outside the region's focus (CLAUDE.md, basemap recipe step 4): solid where the basemap has
// no tiles, and a pale wash over the basemap's relief inside its extent. The colour is the middle of
// the mockup's grey relief (228 + (L - 205) x 0.45 for typical L).
const NEIGHBOUR = "#E4E3DF";
const NEIGHBOUR_WASH = 0.82;
// Globe (vertical perspective) when zoomed out, Web Mercator from GLOBE_TO zoomed in (ADR 0002).
const GLOBE_FROM = 3;
const GLOBE_TO = 5;
const PADDING = 48; // px around a framed feature
// Subdivision fills: see-through so the relief shows; with a range selected, its siblings fade.
const FILL_OPACITY = 0.4;
const FILL_SELECTED = 0.55;
const FILL_FADED = 0.22;
// HydroSHEDS is credited only on a map with rivers traced from it (Asia has none yet).
const attribution = (region: Region) =>
  "Natural Earth II (public domain) · Mountain outlines: GMBA Mountain Inventory v2 (CC BY 4.0) · " +
  "Peaks: GeoNames (CC BY 4.0), Wikidata (CC0) · Rivers: Natural Earth, Wikidata" +
  (region.rivers.attribution.hydrosheds ? ", HydroSHEDS v1 (© World Wildlife Fund, Inc. 2006-2022)" : "") +
  " · Plains, plateaus, deserts: Natural Earth, Wikidata";
const PEAK_INK = "#4A3826";
const PEAK_HALO = "rgba(252,248,238,0.9)";
const RIVER = "#3F84B0";
const RIVER_SELECTED = "#173F5A";
const RIVER_CASING = "rgba(252,248,238,0.75)";
// Plains, plateaus and deserts have no agreed boundaries (CLAUDE.md): their Natural Earth outlines
// are drawn as a blurred edge, never a crisp line.
const TERRAIN_EDGE = "#7a5a36";
// Width from the scale rank (CLAUDE.md: max(0.45, 1.5 - 0.11 x rank)). That formula was drawn on
// the mockup's 2x image; on screen it gives half-pixel lines that vanish into the relief and the
// range fills, so it is scaled up (1.6x at zoom 4, 2.6x at zoom 8) with a floor of 1.2 / 1.8 px.
const riverWidth = (factor: number, extra = 0): ExpressionSpecification => {
  const base: ExpressionSpecification = ["max", 0.45, ["-", 1.5, ["*", 0.11, ["get", "rank"]]]];
  const at = (scale: number, floor: number): ExpressionSpecification =>
    ["+", extra, ["*", factor, ["max", floor, ["*", scale, base]]]];
  return ["interpolate", ["linear"], ["zoom"], 4, at(1.6, 1.2), 8, at(2.6, 1.8)];
};

// Map labels are drawn by MapLibre from EB Garamond files the pipeline copies into data/out/fonts
// (pipeline/build/fonts.py; ADR 0013). One static file per weight and style: MapLibre gives a font
// file no weight of its own, so a variable font would draw at its default weight only. Characters
// the files lack (Chinese, Arabic) are drawn with the browser's fonts.
const FONT_MEDIUM = "EB Garamond Medium";
const FONT_SEMIBOLD = "EB Garamond SemiBold";
const FONT_ITALIC = "EB Garamond Medium Italic";
const fontFaces = () => ({
  [FONT_MEDIUM]: `${location.origin}/fonts/EBGaramond-Medium.ttf`,
  [FONT_SEMIBOLD]: `${location.origin}/fonts/EBGaramond-SemiBold.ttf`,
  [FONT_ITALIC]: `${location.origin}/fonts/EBGaramond-MediumItalic.ttf`,
});
// Label classes (CLAUDE.md, cartographic label style). The CSS halo was a blurred text-shadow; a
// slightly blurred halo of about the same reach stands in for it.
const LABEL_INK = "#4A3826";
const WATER_INK = "#2F6D96";
const SELECTED_INK = "#173F5A";
const HALO = "rgba(252,248,238,0.85)";
const HALO_WIDTH = 1.6;
const HALO_BLUR = 1;
// A label that meets one already placed moves one line down, else one line up, else is hidden
// (MapLibre's collision handling). The offset is in ems from the edge of the text, so with no
// padding a name moved down clears one on the line above (Cyprus below Western Asia, ADR 0010
// stage 5; 0.8 em does not).
const ANCHORS: SymbolLayerSpecification["layout"] = {
  "text-variable-anchor-offset": ["center", [0, 0], "top", [0, 1], "bottom", [0, -1]],
  "text-padding": 0,
};
const EMPTY: FeatureCollection = { type: "FeatureCollection", features: [] };
const RIVER_LABEL_TOLERANCE = 10;

interface Props {
  region: Region;
  current: string; // feature whose children are drawn and clickable
  selected: string; // feature shown in the panel
  colour: boolean; // colour and label the drawn sub-ranges
  zoom: boolean; // frame each newly picked feature; off leaves the view where the user put it
  onPick: (id: string) => void;
}

const idIn = (ids: string[]): FilterSpecification => ["in", ["get", "id"], ["literal", ids]];

function style(region: Region): StyleSpecification {
  const id = region.index.region;
  const focus = region.land && region.neighbours;
  return {
    version: 8,
    ...(focus && {
      projection: { type: ["interpolate", ["linear"], ["zoom"], GLOBE_FROM, "vertical-perspective", GLOBE_TO, "mercator"] },
    }),
    "font-faces": fontFaces(),
    sources: {
      "terrain-labels": { type: "geojson", data: terrainLabels(region) },
      "range-labels": { type: "geojson", data: EMPTY },
      "selected-label": { type: "geojson", data: EMPTY },
      "peak-label": { type: "geojson", data: EMPTY },
      // The selected river's line, for its name only. Natural Earth's lines bend too often over the
      // length of a name for MapLibre to lay one along them; simplified more strongly than the
      // drawn line (tolerance in px at each zoom), the name follows the river's general course.
      "river-label": { type: "geojson", data: EMPTY, tolerance: RIVER_LABEL_TOLERANCE },
      // 512 px images on the 256 px grid (pipeline/raster/basemap.yaml): tileSize must be 256.
      basemap: { type: "raster", url: `pmtiles://${location.origin}/${id}/basemap.pmtiles`, tileSize: 256 },
      ranges: { type: "geojson", data: region.outlines },
      peaks: { type: "geojson", data: region.peakPoints },
      rivers: { type: "geojson", data: region.riverLines },
      terrain: { type: "geojson", data: region.terrainOutlines },
      ...(focus && {
        land: { type: "geojson" as const, data: region.land! },
        neighbours: { type: "geojson" as const, data: region.neighbours! },
      }),
    },
    layers: [
      { id: "ocean", type: "background", paint: { "background-color": OCEAN } },
      ...(focus ? [{ id: "land", type: "fill" as const, source: "land", paint: { "fill-color": NEIGHBOUR } }] : []),
      { id: "basemap", type: "raster", source: "basemap" },
      ...(focus
        ? [{ id: "neighbours", type: "fill" as const, source: "neighbours",
            paint: { "fill-color": NEIGHBOUR, "fill-opacity": NEIGHBOUR_WASH, "fill-antialias": false } }]
        : []),
      // Background regions (the Sahara) get neither an edge nor a click area.
      {
        id: "terrain-edge",
        type: "line",
        source: "terrain",
        filter: ["!", ["get", "background"]],
        paint: { "line-color": TERRAIN_EDGE, "line-width": 5, "line-blur": 5, "line-opacity": 0.35 },
      },
      { id: "terrain-hit", type: "fill", source: "terrain", filter: ["!", ["get", "background"]], paint: { "fill-color": OUTLINE, "fill-opacity": 0 } },
      { id: "terrain-selected-fill", type: "fill", source: "terrain", filter: idIn([]), paint: { "fill-color": "rgba(30,84,118,0.12)" } },
      {
        id: "terrain-selected-edge",
        type: "line",
        source: "terrain",
        filter: idIn([]),
        paint: { "line-color": OUTLINE, "line-width": 6, "line-blur": 5, "line-opacity": 0.6 },
      },
      // Parents equal the union of their children, so only the current level is drawn and hit-tested.
      // Colours are chosen by the pipeline (pipeline/features/display.py).
      { id: "ranges-fill", type: "fill", source: "ranges", filter: idIn([]), paint: { "fill-color": ["get", "fill"], "fill-opacity": FILL_OPACITY } },
      { id: "ranges-hit", type: "fill", source: "ranges", filter: idIn([]), paint: { "fill-color": OUTLINE, "fill-opacity": 0 } },
      { id: "selected-fill", type: "fill", source: "ranges", filter: idIn([]), paint: { "fill-color": "rgba(30,84,118,0.20)" } },
      { id: "ranges-line", type: "line", source: "ranges", filter: idIn([]), paint: { "line-color": OUTLINE, "line-width": 1.1 } },
      { id: "selected-line", type: "line", source: "ranges", filter: idIn([]), paint: { "line-color": OUTLINE, "line-width": 2.2 } },
      // Rivers from the zoom the pipeline gives them (min_zoom; 0 for every river in a region without
      // `zoom_shift`). The hit layer is a wide invisible line, so rivers are easy to click.
      // A light edge under each river keeps it apart from blue range fills and outlines.
      {
        id: "rivers-casing",
        type: "line",
        source: "rivers",
        filter: riversAt(0),
        layout: { "line-cap": "round", "line-join": "round" },
        paint: { "line-color": RIVER_CASING, "line-width": riverWidth(1, 1.6) },
      },
      {
        id: "rivers",
        type: "line",
        source: "rivers",
        filter: riversAt(0),
        layout: { "line-cap": "round", "line-join": "round" },
        paint: { "line-color": RIVER, "line-width": riverWidth(1) },
      },
      {
        id: "river-selected",
        type: "line",
        source: "rivers",
        filter: idIn([]),
        layout: { "line-cap": "round", "line-join": "round" },
        paint: { "line-color": RIVER_SELECTED, "line-width": riverWidth(2) },
      },
      { id: "rivers-hit", type: "line", source: "rivers", filter: riversAt(0), paint: { "line-color": RIVER, "line-width": 12, "line-opacity": 0 } },
      // Icons only; a peak's name shows on hover, and the selected range's highest point is named
      // (peak-label). Density comes from the pipeline's min_zoom (pipeline/features/peaks.py), so
      // icons may overlap and never flicker, and they block no names.
      {
        id: "peaks",
        type: "symbol",
        source: "peaks",
        filter: peaksAt(0),
        layout: { "icon-image": "peak", "icon-allow-overlap": true, "icon-ignore-placement": true },
      },
      // Labels. MapLibre places the topmost layer first, so the order below is the priority: the
      // selected river, the selected range's highest point and the selected feature's own name, then
      // range names (largest range first), then names of plains, plateaus and deserts (in the order
      // the pipeline shows them). Background regions (the Sahara) lie under all of them and block none.
      {
        id: "terrain-background-labels",
        type: "symbol",
        source: "terrain-labels",
        filter: ["get", "background"],
        layout: {
          "text-field": ["get", "name"],
          "text-font": [FONT_MEDIUM],
          "text-size": 26,
          "text-transform": "uppercase",
          "text-letter-spacing": 0.95,
          "text-max-width": 100,
          "text-allow-overlap": true,
          "text-ignore-placement": true,
        },
        paint: { "text-color": "#6E5439", "text-opacity": 0.85, "text-halo-color": HALO, "text-halo-width": HALO_WIDTH, "text-halo-blur": HALO_BLUR },
      },
      {
        id: "terrain-labels",
        type: "symbol",
        source: "terrain-labels",
        filter: terrainLabelsAt(0, ""),
        layout: {
          "text-field": ["get", "name"],
          "text-font": ["match", ["get", "class"], "r2", ["literal", [FONT_SEMIBOLD]], ["literal", [FONT_ITALIC]]],
          "text-size": ["match", ["get", "class"], "w3", 11, 12],
          "text-transform": ["match", ["get", "class"], "r2", "uppercase", "none"],
          "text-letter-spacing": ["match", ["get", "class"], "r2", 0.3, 0],
          "text-max-width": 15,
          "text-line-height": 1.25,
          "symbol-sort-key": ["get", "sort"],
          ...ANCHORS,
        },
        paint: {
          "text-color": ["match", ["get", "class"], "w3", WATER_INK, LABEL_INK],
          "text-halo-color": HALO, "text-halo-width": HALO_WIDTH, "text-halo-blur": HALO_BLUR,
        },
      },
      {
        id: "range-labels",
        type: "symbol",
        source: "range-labels",
        layout: {
          "text-field": ["get", "name"],
          "text-font": [FONT_SEMIBOLD],
          "text-size": 12,
          "text-transform": "uppercase",
          "text-letter-spacing": 0.3,
          "text-max-width": 14,
          "text-line-height": 1.25,
          "symbol-sort-key": ["get", "sort"],
          ...ANCHORS,
        },
        paint: { "text-color": LABEL_INK, "text-halo-color": HALO, "text-halo-width": HALO_WIDTH, "text-halo-blur": HALO_BLUR },
      },
      // The selected range, plain, plateau or desert: always shown, and kept clear of other names.
      {
        id: "selected-label",
        type: "symbol",
        source: "selected-label",
        layout: {
          "text-field": ["get", "name"],
          "text-font": [FONT_SEMIBOLD],
          "text-size": 13,
          "text-transform": "uppercase",
          "text-letter-spacing": 0.3,
          "text-max-width": 14,
          "text-line-height": 1.25,
          "text-allow-overlap": true,
        },
        paint: { "text-color": SELECTED_INK, "text-halo-color": "#fff", "text-halo-width": 2, "text-halo-blur": HALO_BLUR },
      },
      // The selected range's highest point, beside its triangle (class r3, a little larger).
      {
        id: "peak-label",
        type: "symbol",
        source: "peak-label",
        layout: {
          "text-field": ["get", "name"],
          "text-font": [FONT_ITALIC],
          "text-size": 14,
          "text-variable-anchor": ["left", "right"],
          "text-radial-offset": 0.6,
          "text-allow-overlap": true,
        },
        paint: { "text-color": "#3A2A1A", "text-halo-color": "rgba(252,248,238,0.95)", "text-halo-width": 2.2, "text-halo-blur": HALO_BLUR },
      },
      // The selected river's name, along its line (class w3, a little larger as the only river name).
      {
        id: "river-label",
        type: "symbol",
        source: "river-label",
        layout: {
          "text-field": ["get", "name"],
          "text-font": [FONT_ITALIC],
          "text-size": 14,
          "symbol-placement": "line",
          "symbol-spacing": 250,
          "text-offset": [0, -0.8],
        },
        paint: { "text-color": WATER_INK, "text-halo-color": HALO, "text-halo-width": HALO_WIDTH, "text-halo-blur": HALO_BLUR },
      },
    ],
  };
}

/** One point per plain, plateau or desert, where its name goes; `sort` orders the names when they
 * meet (MapLibre places the lowest first): the pipeline's order, earliest zoom, then sitelinks. */
function terrainLabels(region: Region): FeatureCollection<Point> {
  return {
    type: "FeatureCollection",
    features: region.terrain.features.map((t) => ({
      type: "Feature",
      geometry: { type: "Point", coordinates: t.label },
      properties: {
        id: t.id, name: t.name, class: terrainLabelClass(t), background: t.background,
        min_zoom: t.min_zoom ?? 0, sort: -terrainRank(t),
      },
    })),
  };
}

/** Names of plains, plateaus and deserts the pipeline allows at this zoom (min_zoom), except the
 * selected one, which the selected-label layer draws. */
function terrainLabelsAt(zoomStep: number, selected: string): FilterSpecification {
  return ["all", ["!", ["get", "background"]], ["!=", ["get", "id"], selected], ["<=", ["get", "min_zoom"], zoomStep]];
}

const point = (coordinates: [number, number], properties: Record<string, unknown>): GeoFeature<Point> =>
  ({ type: "Feature", geometry: { type: "Point", coordinates }, properties });
const collection = (features: GeoFeature<Point>[]): FeatureCollection<Point> => ({ type: "FeatureCollection", features });
// Name layers a click picks before anything under them, with a padded box so small names stay easy to hit.
const LABEL_LAYERS = ["selected-label", "range-labels", "terrain-labels"];
const LABEL_HIT = 8; // px

/** Peaks the pipeline allows at this zoom (steps of 0.5, as min_zoom is computed). */
function peaksAt(zoom: number): FilterSpecification {
  return ["<=", ["get", "min_zoom"], Math.floor(zoom * 2) / 2];
}

/** Rivers the pipeline allows at this zoom. */
function riversAt(zoom: number): FilterSpecification {
  return ["<=", ["get", "min_zoom"], zoom];
}
const RIVER_LAYERS = ["rivers-casing", "rivers", "rivers-hit"];

/** Whether a plain, plateau or desert has its name on the map: always when selected or a background
 * region, else from the zoom the pipeline chose (min_zoom). */
function terrainLabelShown(t: Terrain, selected: string, zoomStep: number): boolean {
  return t.id === selected || t.background || (t.min_zoom !== null && t.min_zoom <= zoomStep);
}

// Importance of a plain, plateau or desert's name: earliest zoom first, then sitelinks.
const terrainRank = (t: Terrain) => (20 - (t.min_zoom ?? 20)) * 1e4 + t.sitelinks;

/** A small triangle with a light halo, drawn at 2x for sharp edges. */
function peakIcon(): ImageData {
  const size = 22;
  const c = document.createElement("canvas");
  c.width = c.height = size;
  const g = c.getContext("2d")!;
  g.beginPath();
  g.moveTo(size / 2, 3);
  g.lineTo(size - 4, size - 5);
  g.lineTo(4, size - 5);
  g.closePath();
  g.lineJoin = "round";
  g.lineWidth = 3;
  g.strokeStyle = PEAK_HALO;
  g.stroke();
  g.fillStyle = PEAK_INK;
  g.fill();
  return g.getImageData(0, 0, size, size);
}

export function MapView({ region, current, selected, colour, zoom, onPick }: Props) {
  const container = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibre | null>(null);
  const pick = useRef(onPick);
  pick.current = onPick;
  // Read by the framing effects below, not a dependency of them: flipping the switch alone does
  // not move the map, only the next pick does.
  const framing = useRef(zoom);
  framing.current = zoom;
  const [ready, setReady] = useState(false);
  const [zoomStep, setZoomStep] = useState(0); // zoom rounded down to 0.5, for label density

  useEffect(() => {
    const map = new MapLibre({
      container: container.current!,
      style: style(region),
      // Open framed on the top group, as drill-down frames each level (see below).
      bounds: region.bounds.get(region.index.root),
      fitBoundsOptions: { padding: PADDING },
      // Outside the region extent there is no basemap. This also limits zooming out. A region with
      // focus land draws the land around it, so it can be seen whole on the globe.
      ...(!region.land && { maxBounds: region.index.bbox }),
      // One copy of the world, except for a region across the 180th meridian (Asia): zoomed in on
      // Chukotka, the land east of 180 is drawn by the next copy, so both sides show side by side.
      renderWorldCopies: crossesAntimeridian(region.index.bbox),
      attributionControl: { customAttribution: attribution(region), compact: false },
    });
    mapRef.current = map;
    if (import.meta.env.DEV) Object.assign(window, { __map: map }); // for debugging in the console
    map.addControl(new NavigationControl({ showCompass: false }), "top-right");
    map.on("load", () => setReady(true));
    map.on("styleimagemissing", (e) => {
      if (e.id === "peak") map.addImage("peak", peakIcon(), { pixelRatio: 2 });
    });
    let step = -1;
    const thin = () => {
      const z = Math.floor(map.getZoom() * 2) / 2;
      if (z === step || !map.getLayer("peaks")) return;
      map.setFilter("peaks", peaksAt((step = z)));
      for (const layer of RIVER_LAYERS) map.setFilter(layer, riversAt(z));
    };
    map.on("load", thin);
    map.on("zoom", thin);
    const step2 = () => setZoomStep(Math.floor(map.getZoom() * 2) / 2);
    map.on("load", step2);
    map.on("zoom", step2);
    // What a click at a point picks: a name drawn on the map first (padded, so small names stay easy
    // to hit; a feature without an outline is clicked by its name), then a river, not the range or
    // plain under it, then a range, which beats a terrain outline, as ranges are what the drill-down
    // draws.
    const riverAt = (e: MapLayerMouseEvent) => map.queryRenderedFeatures(e.point, { layers: ["rivers-hit"] })[0];
    const labelAt = (e: MapLayerMouseEvent) => {
      const { x, y } = e.point;
      const box: [[number, number], [number, number]] = [[x - LABEL_HIT, y - LABEL_HIT], [x + LABEL_HIT, y + LABEL_HIT]];
      return map.queryRenderedFeatures(box, { layers: LABEL_LAYERS })[0];
    };
    const pickAt = (e: MapLayerMouseEvent) => {
      const hit = labelAt(e) ?? map.queryRenderedFeatures(e.point, { layers: ["rivers-hit", "ranges-hit", "terrain-hit"] })[0];
      return hit?.properties?.id as string | undefined;
    };
    const tip = new Popup({ closeButton: false, closeOnClick: false, offset: 8, className: "peak-tip" });
    map.on("mousemove", "peaks", (e: MapLayerMouseEvent) => {
      const f = e.features?.[0];
      if (!f || f.geometry.type !== "Point") return;
      tip.setLngLat(f.geometry.coordinates as [number, number]).setText(String(f.properties?.tip)).addTo(map);
    });
    map.on("mouseleave", "peaks", () => tip.remove());
    // A name on the map says what it is: no river or outline tooltip over it.
    map.on("mousemove", "rivers-hit", (e: MapLayerMouseEvent) => {
      const r = region.riverById.get(String(e.features?.[0]?.properties?.id));
      if (r && !labelAt(e)) tip.setLngLat(e.lngLat).setText(r.name).addTo(map);
      else tip.remove();
    });
    map.on("mouseleave", "rivers-hit", () => tip.remove());
    map.on("mousemove", "terrain-hit", (e: MapLayerMouseEvent) => {
      const t = region.terrainById.get(String(e.features?.[0]?.properties?.id));
      if (t && !riverAt(e) && !labelAt(e)) tip.setLngLat(e.lngLat).setText(t.name).addTo(map);
      else if (!riverAt(e)) tip.remove();
    });
    map.on("mouseleave", "terrain-hit", () => tip.remove());
    map.on("click", (e: MapLayerMouseEvent) => {
      const id = pickAt(e);
      if (id) pick.current(String(id));
    });
    map.on("mousemove", (e: MapLayerMouseEvent) => {
      map.getCanvas().style.cursor = pickAt(e) ? "pointer" : "";
    });
    return () => {
      setReady(false);
      map.remove();
      mapRef.current = null;
    };
  }, [region]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    const shown = region.byId.get(current)?.children ?? [];
    const leaf = selected !== current && region.byId.has(selected) ? [selected] : [];
    map.setFilter("river-selected", idIn(region.riverById.has(selected) ? [selected] : []));
    const terrain = region.terrainById.get(selected);
    const outlined = terrain?.outline && !terrain.background ? [selected] : [];
    map.setFilter("terrain-selected-fill", idIn(outlined));
    map.setFilter("terrain-selected-edge", idIn(outlined));
    map.setFilter("ranges-hit", idIn(shown));
    map.setFilter("ranges-line", idIn(shown));
    map.setFilter("selected-fill", idIn(colour ? [] : leaf));
    map.setFilter("selected-line", idIn(leaf));
    map.setFilter("ranges-fill", idIn(colour ? shown : []));
    const opacity: ExpressionSpecification | number = leaf.length
      ? ["case", ["==", ["get", "id"], selected], FILL_SELECTED, FILL_FADED]
      : FILL_OPACITY;
    map.setPaintProperty("ranges-fill", "fill-opacity", opacity);
  }, [ready, region, current, selected, colour]);

  // Names on the map (ADR 0013). The coloured sub-ranges are named at the pipeline's label point; a
  // range that is also a plateau (Terrain.range) is left unnamed while the plateau's own name is
  // shown. The selected range, plain, plateau or desert is named by its own layer, in the selected
  // style. Names of plains, plateaus and deserts are thinned by zoom as the pipeline decided
  // (min_zoom).
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    const ranges = (colour ? region.byId.get(current)?.children ?? [] : []).flatMap((id) => {
      const f = region.byId.get(id);
      const at = f?.display?.label;
      if (!f || !at) return [];
      if ((region.terrainByRange.get(id) ?? []).some((t) => terrainLabelShown(t, selected, zoomStep))) return [];
      return [point(at, { id, name: displayName(f), sort: -(mappedArea(f)?.value ?? 0) })];
    });
    const terrain = region.terrainById.get(selected);
    const chosen = [
      ...ranges.filter((f) => f.properties?.id === selected),
      ...(terrain && !terrain.background ? [point(terrain.label, { id: terrain.id, name: terrain.name })] : []),
    ];
    (map.getSource("range-labels") as GeoJSONSource).setData(collection(ranges.filter((f) => f.properties?.id !== selected)));
    (map.getSource("selected-label") as GeoJSONSource).setData(collection(chosen));
    map.setFilter("terrain-labels", terrainLabelsAt(zoomStep, selected));
  }, [ready, region, current, selected, colour, zoomStep]);

  // The selected range's highest point, named beside its triangle.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    const id = region.peaks.ranges[selected]?.highest_point;
    const p = id ? region.peakById.get(id) : undefined;
    const h = p && peakHeight(p);
    const name = p && (h ? `${peakName(p)} ${h.value.toLocaleString("en-GB")} m` : peakName(p));
    (map.getSource("peak-label") as GeoJSONSource).setData(collection(p ? [point(p.coord, { id: p.id, name })] : []));
  }, [ready, region, selected]);

  // The selected river's name, along its line.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    const r = region.riverById.get(selected);
    const lines = r ? region.riverLines.features.filter((f) => f.properties?.id === r.id) : [];
    (map.getSource("river-label") as GeoJSONSource).setData({
      type: "FeatureCollection",
      features: lines.map((f) => ({ ...f, properties: { id: r!.id, name: r!.name } })),
    });
  }, [ready, region, selected]);

  // Frame a plain, plateau or desert when it is selected: its outline, or its point at a zoom
  // where its name is shown.
  useEffect(() => {
    const map = mapRef.current;
    const t = region.terrainById.get(selected);
    if (!map || !ready || !t || !framing.current) return;
    const b = t.outline ? region.bounds.get(t.id) : undefined;
    if (b) map.fitBounds(b, { padding: PADDING, maxDuration: 1200 });
    else map.easeTo({ center: t.label, zoom: Math.max(map.getZoom(), t.min_zoom ?? 0), duration: 1200 });
  }, [ready, region, selected]);

  // Frame a river when it is selected.
  useEffect(() => {
    const map = mapRef.current;
    const b = region.riverById.has(selected) ? region.bounds.get(selected) : undefined;
    if (!map || !ready || !b || !framing.current) return;
    map.fitBounds(b, { padding: PADDING, maxDuration: 1200 });
  }, [ready, region, selected]);

  // Frame a range when it is selected: one with sub-ranges is also the one drilled into, and one
  // without is framed on its own while its siblings stay drawn.
  useEffect(() => {
    const map = mapRef.current;
    const b = region.byId.has(selected) ? region.bounds.get(selected) : undefined;
    if (!map || !ready || !b || !framing.current) return;
    map.fitBounds(b, { padding: PADDING, maxDuration: 1200 });
  }, [ready, region, selected]);

  return <div ref={container} className="map" />;
}
