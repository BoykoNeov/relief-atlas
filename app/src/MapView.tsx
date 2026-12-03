import { useEffect, useRef, useState } from "react";
import {
  addProtocol,
  LngLat,
  Map as MapLibre,
  NavigationControl,
  Popup,
  setWorkerUrl,
  type CameraOptions,
  type FilterSpecification,
  type ExpressionSpecification,
  type GeoJSONSource,
  type MapLayerMouseEvent,
  type StyleSpecification,
  type SymbolLayerSpecification,
} from "maplibre-gl";
import type { Feature as GeoFeature, FeatureCollection, Geometry, LineString, Point } from "geojson";
import "maplibre-gl/dist/maplibre-gl.css";
// MapLibre finds its worker next to its own module by default. That works in dev (vite.config.ts
// serves it unbundled) but not in the production bundle, so there Vite builds the worker and we
// pass its URL explicitly.
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import { Protocol } from "pmtiles";
import {
  ancestry, arc, capPoints, crossesAntimeridian, displayName, frameBounds, hasSoiusaChildren, mappedArea, mergeCaps, terrainLabelClass, type Bbox, type Cap,
  type Feature, type PeakPoint, type Region, type Terrain,
} from "./data";
import { gapsOf, partlyCovered } from "./shown";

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
  "Natural Earth II (public domain) · Mountain outlines: GMBA Mountain Inventory v2 (CC BY 4.0)" +
  (region.caps ? ", Natural Earth" : "") + " · " +
  "Peaks: GeoNames (CC BY 4.0), Wikidata (CC0) · Rivers: Natural Earth, Wikidata" +
  (region.rivers.attribution.hydrosheds ? ", HydroSHEDS v1 (© World Wildlife Fund, Inc. 2006-2022)" : "") +
  " · Plains, plateaus, deserts: Natural Earth, Wikidata" +
  (region.index.features.some((f) => f.source_ids.soiusa)
    ? " · Alpine groups: SOIUSA (S. Marazzi et al.), outlines Arpa Piemonte (CC BY 4.0)"
    : "");
const PEAK_INK = "#4A3826";
const PEAK_HALO = "rgba(252,248,238,0.9)";
const RIVER = "#3F84B0";
const RIVER_SELECTED = "#173F5A";
const RIVER_CASING = "rgba(252,248,238,0.75)";
// Quiz feedback (ADR 0017): blue for the range asked for, orange for one clicked by mistake; never
// red and green, and always with an icon and text in the panel (CLAUDE.md).
const QUIZ_RIGHT = "#1E5476";
const QUIZ_WRONG = "#C8641E";
// In quiz mode every range of the set gets the same tint: it shows where the ranges are without the
// colours that tell them apart. A click this near one range, and no other, counts as on it (GMBA's
// groups are many small pieces).
const QUIZ_TINT = "#5A4632";
const QUIZ_FILL = 0.45;
const QUIZ_HIT = 6; // px
// "Name the highlighted range" (ADR 0017, stage 2): the range is outlined in blue on a light edge, and
// brought into view unless it is in view already and its mapped area is at least that of a square this
// many px across (an archipelago's extent can be large while its islands are specks). It is then
// framed with room round it, its extent about a third of the view across, so its place among its
// neighbours shows.
const QUIZ_SEEN = 24; // px
const QUIZ_ROOM = 3;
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
// Range names (r2) and the selected feature's name (selected), flat or along a line.
const RANGE_TEXT: SymbolLayerSpecification["layout"] = {
  "text-field": ["get", "name"],
  "text-font": [FONT_SEMIBOLD],
  "text-size": 12,
  "text-transform": "uppercase",
  "text-letter-spacing": 0.3,
  "text-max-width": 14,
  "text-line-height": 1.25,
  "symbol-sort-key": ["get", "sort"],
};
const RANGE_PAINT: SymbolLayerSpecification["paint"] = {
  "text-color": LABEL_INK, "text-halo-color": HALO, "text-halo-width": HALO_WIDTH, "text-halo-blur": HALO_BLUR,
};
const SELECTED_TEXT: SymbolLayerSpecification["layout"] = { ...RANGE_TEXT, "text-size": 13, "text-allow-overlap": true };
const SELECTED_PAINT: SymbolLayerSpecification["paint"] = {
  "text-color": SELECTED_INK, "text-halo-color": "#fff", "text-halo-width": 2, "text-halo-blur": HALO_BLUR,
};
const EMPTY: FeatureCollection = { type: "FeatureCollection", features: [] };
const RIVER_LABEL_TOLERANCE = 10;
// Range names along their range (ADR 0013, stage 2). The pipeline gives an elongated range a middle
// line (pipeline/features/display.py); its name follows the middle stretch of it, a little longer
// than the name, when the line is that long at the map tiles' zoom (MapLibre lays names out on whole
// zoom tiles: at zoom 5.5 on tiles of zoom 5). Only that stretch is sent: each tile places a name at
// the middle of its own piece of a line, so a whole line would be named once per tile. The stretch
// lies whole in every tile it touches (a tile holds its neighbours' edges up to one tile wide,
// `buffer`), so all tiles find the same middle, and the one it falls in names it.
const LINE_ROOM = 1.15; // stretch length over the name's width
const LINE_BUFFER = 512; // tile units: one 512 px tile
// Rivers and peaks are named from this many zoom levels after they are drawn.
const RIVER_NAME_LAG = 1;
const PEAK_NAME_LAG = 1;

interface Props {
  region: Region;
  current: string; // feature whose children are drawn and clickable
  selected: string; // feature shown in the panel
  colour: boolean; // colour and label the drawn sub-ranges
  /** Ranges ticked to stay on the map, coloured and named, beside the current level (app/src/shown.ts). */
  shown: ReadonlySet<string>;
  zoom: boolean; // frame each newly picked feature; off leaves the view where the user put it
  /** A feature to frame and centre now, whatever `zoom` says (a row of the list double-clicked); a
   * new object for each request, so the same feature can be asked for again. */
  focus?: FocusRequest | null;
  onPick: (id: string) => void;
  /** Quiz mode (ADR 0017): no names or tooltips, a click picks a drawn range only, and the answered
   * question's ranges are outlined. Null when exploring. */
  quiz: QuizMarks | null;
}

export interface FocusRequest {
  id: string;
}

export interface QuizMarks {
  /** The range asked for, once the question is answered. */
  right: string | null;
  /** The range clicked or named by mistake. */
  wrong: string | null;
  /** "Name the highlighted range" (stage 2): the range to name, outlined and brought into view. A
   * click on the map then answers nothing. */
  ask: string | null;
}

const idIn = (ids: string[]): FilterSpecification => ["in", ["get", "id"], ["literal", ids]];
/** Features among `ids`, for long lists (every range on a map can be ticked, 3,081 in Europe): MapLibre
 * looks a `match` label up by key, where `in` scans the list for each feature. */
const idMatch = (ids: string[]): ExpressionSpecification =>
  ids.length ? ["match", ["get", "id"], ids, true, false] : ["in", ["get", "id"], ["literal", []]];
/** Outlines among `ids` not cut at the 180th meridian (Region.rangeEdges strokes those). */
const uncut = (ids: string[]): FilterSpecification =>
  ["all", ["in", ["get", "id"], ["literal", ids]], ["!=", ["get", "cut"], true]];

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
      "range-line-labels": { type: "geojson", data: EMPTY, buffer: LINE_BUFFER },
      "selected-label": { type: "geojson", data: EMPTY },
      "selected-line-label": { type: "geojson", data: EMPTY, buffer: LINE_BUFFER },
      "peak-label": { type: "geojson", data: EMPTY },
      // The selected river's line, for its name only. Natural Earth's lines bend too often over the
      // length of a name for MapLibre to lay one along them; simplified more strongly than the
      // drawn line (tolerance in px at each zoom), the name follows the river's general course.
      "river-label": { type: "geojson", data: EMPTY, tolerance: RIVER_LABEL_TOLERANCE },
      // Every river's name, along its line simplified the same way.
      "river-names": { type: "geojson", data: region.riverLines, tolerance: RIVER_LABEL_TOLERANCE },
      // 512 px images on the 256 px grid (pipeline/raster/basemap.yaml): tileSize must be 256.
      basemap: { type: "raster", url: `pmtiles://${location.origin}/${id}/basemap.pmtiles`, tileSize: 256 },
      ranges: { type: "geojson", data: region.outlines },
      "range-edges": { type: "geojson", data: region.rangeEdges },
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
      // Fills are not antialiased: at the 180th meridian the antialiased edges of a range's two pieces
      // overlapped in a thin line of double colour. The outline drawn over every edge hides the steps.
      {
        id: "ranges-fill",
        type: "fill",
        source: "ranges",
        filter: idIn([]),
        paint: { "fill-color": ["get", "fill"], "fill-opacity": FILL_OPACITY, "fill-antialias": false },
      },
      { id: "ranges-hit", type: "fill", source: "ranges", filter: idIn([]), paint: { "fill-color": OUTLINE, "fill-opacity": 0 } },
      { id: "selected-fill", type: "fill", source: "ranges", filter: idIn([]), paint: { "fill-color": "rgba(30,84,118,0.20)", "fill-antialias": false } },
      // An outline cut at the 180th meridian is stroked from its edges without the cut (Region.rangeEdges),
      // else a line is drawn where its two pieces meet.
      { id: "ranges-line", type: "line", source: "ranges", filter: idIn([]), paint: { "line-color": OUTLINE, "line-width": 1.1 } },
      { id: "ranges-cut-line", type: "line", source: "range-edges", filter: idIn([]), paint: { "line-color": OUTLINE, "line-width": 1.1 } },
      // A range whose SOIUSA groups are drawn (ADR 0018): its own edge, thin and dashed over them, as the
      // groups can reach beyond it and need not fill it.
      { id: "parent-edge", type: "line", source: "ranges", filter: idIn([]), paint: { "line-color": OUTLINE, "line-width": 1.2, "line-dasharray": [3, 2] } },
      // Ranges ticked to stay on the map (app/src/shown.ts), other than the current level's, which the
      // layers above draw: deeper ranges over their parents where both are ticked.
      {
        id: "shown-fill",
        type: "fill",
        source: "ranges",
        filter: idIn([]),
        layout: { "fill-sort-key": ["get", "level"] },
        paint: { "fill-color": ["get", "fill"], "fill-opacity": FILL_OPACITY, "fill-antialias": false },
      },
      { id: "shown-hit", type: "fill", source: "ranges", filter: idIn([]), paint: { "fill-color": OUTLINE, "fill-opacity": 0 } },
      {
        id: "shown-line",
        type: "line",
        source: "ranges",
        filter: idIn([]),
        layout: { "line-sort-key": ["get", "level"] },
        paint: { "line-color": OUTLINE, "line-width": 1.1 },
      },
      { id: "shown-cut-line", type: "line", source: "range-edges", filter: idIn([]), paint: { "line-color": OUTLINE, "line-width": 1.1 } },
      { id: "selected-line", type: "line", source: "ranges", filter: idIn([]), paint: { "line-color": OUTLINE, "line-width": 2.2 } },
      { id: "selected-cut-line", type: "line", source: "range-edges", filter: idIn([]), paint: { "line-color": OUTLINE, "line-width": 2.2 } },
      { id: "quiz-wrong-fill", type: "fill", source: "ranges", filter: idIn([]), paint: { "fill-color": QUIZ_WRONG, "fill-opacity": 0.3, "fill-antialias": false } },
      { id: "quiz-right-fill", type: "fill", source: "ranges", filter: idIn([]), paint: { "fill-color": QUIZ_RIGHT, "fill-opacity": 0.3, "fill-antialias": false } },
      { id: "quiz-wrong-line", type: "line", source: "ranges", filter: idIn([]), paint: { "line-color": QUIZ_WRONG, "line-width": 2.6 } },
      { id: "quiz-wrong-cut-line", type: "line", source: "range-edges", filter: idIn([]), paint: { "line-color": QUIZ_WRONG, "line-width": 2.6 } },
      { id: "quiz-right-line", type: "line", source: "ranges", filter: idIn([]), paint: { "line-color": QUIZ_RIGHT, "line-width": 2.6 } },
      { id: "quiz-right-cut-line", type: "line", source: "range-edges", filter: idIn([]), paint: { "line-color": QUIZ_RIGHT, "line-width": 2.6 } },
      { id: "quiz-ask-fill", type: "fill", source: "ranges", filter: idIn([]), paint: { "fill-color": QUIZ_RIGHT, "fill-opacity": 0.35, "fill-antialias": false } },
      { id: "quiz-ask-edge", type: "line", source: "ranges", filter: idIn([]), paint: { "line-color": "#fff", "line-width": 5, "line-opacity": 0.8 } },
      { id: "quiz-ask-cut-edge", type: "line", source: "range-edges", filter: idIn([]), paint: { "line-color": "#fff", "line-width": 5, "line-opacity": 0.8 } },
      { id: "quiz-ask-line", type: "line", source: "ranges", filter: idIn([]), paint: { "line-color": QUIZ_RIGHT, "line-width": 2.6 } },
      { id: "quiz-ask-cut-line", type: "line", source: "range-edges", filter: idIn([]), paint: { "line-color": QUIZ_RIGHT, "line-width": 2.6 } },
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
      // Icons only; a peak's name shows on hover, and the selected peak or the selected range's highest
      // point is named (peak-label). Density comes from the pipeline's min_zoom (pipeline/features/peaks.py),
      // so icons may overlap and never flicker, and they block no names. A selected peak is ringed, drawn
      // even where its zoom has not come yet.
      {
        id: "peak-selected",
        type: "circle",
        source: "peaks",
        filter: idIn([]),
        paint: { "circle-radius": 9, "circle-color": "rgba(30,84,118,0.15)", "circle-stroke-color": OUTLINE, "circle-stroke-width": 2 },
      },
      {
        id: "peaks",
        type: "symbol",
        source: "peaks",
        filter: peaksAt(0),
        layout: { "icon-image": "peak", "icon-allow-overlap": true, "icon-ignore-placement": true },
      },
      // Labels. MapLibre places the topmost layer first, so the order below is the priority: the
      // selected river, the selected range's highest point and the selected feature's own name, then
      // range names (those along their range, then flat ones; largest range first), then names of
      // plains, plateaus and deserts (in the order the pipeline shows them), then rivers' names (most
      // important first), then peaks' names. Background regions (the Sahara) lie under all of them and
      // block none.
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
      // Every named peak beside its triangle, with its height (class r3), from PEAK_NAME_LAG zooms after
      // the triangle is drawn; the most important first (earliest zoom, then highest). Hidden wherever
      // another name is.
      {
        id: "peak-names",
        type: "symbol",
        source: "peaks",
        filter: peakNamesAt(0, ""),
        layout: {
          "text-field": ["case", ["==", ["get", "height"], ""], ["get", "name"],
            ["format", ["get", "name"], {}, "\n", {}, ["get", "height"], { "font-scale": 0.85 }]],
          "text-font": [FONT_ITALIC],
          "text-size": 11,
          "text-line-height": 1.1,
          "text-max-width": 10,
          "text-variable-anchor": ["left", "right"],
          "text-radial-offset": 0.7,
          "text-justify": "auto",
          "symbol-sort-key": ["get", "sort"],
        },
        paint: { "text-color": PEAK_INK, "text-halo-color": HALO, "text-halo-width": HALO_WIDTH, "text-halo-blur": HALO_BLUR },
      },
      // Every river's name along its line (class w3), from RIVER_NAME_LAG zooms after the river is
      // drawn, most important (lowest scale rank) first; the selected river is named by river-label.
      {
        id: "river-names",
        type: "symbol",
        source: "river-names",
        filter: riverNamesAt(0, ""),
        layout: {
          "text-field": ["get", "name"],
          "text-font": [FONT_ITALIC],
          "text-size": 11,
          "symbol-placement": "line",
          "symbol-spacing": 350,
          "text-offset": [0, -0.75],
          "text-max-angle": 30,
          "symbol-sort-key": ["get", "rank"],
        },
        paint: { "text-color": WATER_INK, "text-halo-color": HALO, "text-halo-width": HALO_WIDTH, "text-halo-blur": HALO_BLUR },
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
      { id: "range-labels", type: "symbol", source: "range-labels", layout: { ...RANGE_TEXT, ...ANCHORS }, paint: RANGE_PAINT },
      {
        id: "range-line-labels",
        type: "symbol",
        source: "range-line-labels",
        layout: { ...RANGE_TEXT, "symbol-placement": "line-center" },
        paint: RANGE_PAINT,
      },
      // The selected range, plain, plateau or desert: always shown, and kept clear of other names.
      { id: "selected-label", type: "symbol", source: "selected-label", layout: SELECTED_TEXT, paint: SELECTED_PAINT },
      {
        id: "selected-line-label",
        type: "symbol",
        source: "selected-line-label",
        layout: { ...SELECTED_TEXT, "symbol-placement": "line-center" },
        paint: SELECTED_PAINT,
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
const collection = <G extends Geometry>(features: GeoFeature<G>[]): FeatureCollection<G> => ({ type: "FeatureCollection", features });
const line = (coordinates: [number, number][], properties: Record<string, unknown>): GeoFeature<LineString> =>
  ({ type: "Feature", geometry: { type: "LineString", coordinates }, properties });
// Name layers a click picks before anything under them, with a padded box so small names stay easy to
// hit (a peak's name picks the peak).
const LABEL_LAYERS = [
  "selected-label", "selected-line-label", "range-labels", "range-line-labels", "terrain-labels", "river-names",
];
const PICKED_NAMES = [...LABEL_LAYERS, "peak-names", "peak-label"];
const LABEL_HIT = 8; // px
// A peak's triangle is about 11 px across: a click within this of its point picks it, before any name.
const PEAK_HIT = 6; // px

/** The peak named on its own (peak-label): the selected peak, else the selected range's highest point. */
function labelledPeak(region: Region, selected: string): PeakPoint | undefined {
  const highest = region.peaks.ranges[selected]?.highest_point;
  return region.peakPointById.get(selected) ?? (highest ? region.peakPointById.get(highest) : undefined);
}

/** Peaks the pipeline allows at this zoom (steps of 0.5, as min_zoom is computed). */
function peaksAt(zoom: number): FilterSpecification {
  return ["<=", ["get", "min_zoom"], Math.floor(zoom * 2) / 2];
}

/** Rivers the pipeline allows at this zoom. */
function riversAt(zoom: number): FilterSpecification {
  return ["<=", ["get", "min_zoom"], zoom];
}

/** Rivers named at this zoom step, except the selected one (river-label names it). */
function riverNamesAt(zoomStep: number, selected: string): FilterSpecification {
  return ["all", ["<=", ["get", "min_zoom"], zoomStep - RIVER_NAME_LAG], ["!=", ["get", "id"], selected], ["!=", ["get", "name"], ""]];
}

/** Named peaks at this zoom step, except the selected range's highest point (peak-label names it). */
function peakNamesAt(zoomStep: number, highest: string): FilterSpecification {
  return ["all", ["<=", ["get", "min_zoom"], zoomStep - PEAK_NAME_LAG], ["!=", ["get", "id"], highest], ["!=", ["get", "name"], ""]];
}

// Names are measured in the font MapLibre draws them with, loaded once more for the page's own
// canvas (MapLibre's copy is its own).
const MEASURE_FONT = "Relief Atlas measure";
let measureFont: Promise<unknown> | null = null;
const loadMeasureFont = () =>
  (measureFont ??= new FontFace(MEASURE_FONT, `url(${location.origin}/fonts/EBGaramond-SemiBold.ttf)`)
    .load().then((f) => document.fonts.add(f)));
let measureCanvas: CanvasRenderingContext2D | null = null;

const widths = new Map<string, number>(); // by size and name: thousands of ranges can be named at once

/** Width in px of a range name as drawn: capitals, `size` px, letter spacing 0.3 em (RANGE_TEXT). */
function nameWidth(name: string, size: number): number {
  const key = `${size} ${name}`;
  const known = widths.get(key);
  if (known !== undefined) return known;
  const g = (measureCanvas ??= document.createElement("canvas").getContext("2d")!);
  g.font = `${size}px "${MEASURE_FONT}"`;
  const text = name.toUpperCase();
  const width = g.measureText(text).width + 0.3 * size * text.length;
  widths.set(key, width);
  return width;
}

/** Web Mercator position of a point, the world being 1 wide; x goes on past 1 east of 180 (Asia). */
const mercator = ([lon, lat]: [number, number]): [number, number] =>
  [(lon + 180) / 360, (1 - Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 360)) / Math.PI) / 2];

/** The middle stretch of a line, `length` px long on tiles of zoom `tileZoom` (512 px), or null if the
 * line is shorter. */
function middleStretch(coords: [number, number][], length: number, tileZoom: number): [number, number][] | null {
  const scale = 512 * 2 ** tileZoom;
  const at = coords.map(mercator);
  const dist = [0];
  for (let i = 1; i < at.length; i++) {
    dist.push(dist[i - 1] + scale * Math.hypot(at[i][0] - at[i - 1][0], at[i][1] - at[i - 1][1]));
  }
  const total = dist[dist.length - 1];
  if (total < length) return null;
  const [from, to] = [(total - length) / 2, (total + length) / 2];
  const pointAt = (d: number): [number, number] => {
    let i = 1;
    while (i < dist.length - 1 && dist[i] < d) i++;
    const t = (d - dist[i - 1]) / (dist[i] - dist[i - 1] || 1);
    return [coords[i - 1][0] + t * (coords[i][0] - coords[i - 1][0]), coords[i - 1][1] + t * (coords[i][1] - coords[i - 1][1])];
  };
  return [pointAt(from), ...coords.filter((_, i) => dist[i] > from && dist[i] < to), pointAt(to)];
}

/** Where a range's name goes at this zoom: along the middle of its line if the name fits there,
 * else at its label point (horizontal). */
function rangeName(f: Feature, at: [number, number], size: number, zoomStep: number, measured: boolean,
  properties: Record<string, unknown>): GeoFeature<Point | LineString> {
  const stretch = measured && f.display?.line
    ? middleStretch(f.display.line, nameWidth(displayName(f), size) * LINE_ROOM, Math.floor(zoomStep))
    : null;
  return stretch ? line(stretch, properties) : point(at, properties);
}
const RIVER_LAYERS = ["rivers-casing", "rivers", "rivers-hit"];
// Every name on the map, hidden in quiz mode: any of them could give an answer away (a peak's name
// inside a range, a desert's beside it).
const NAME_LAYERS = [
  ...LABEL_LAYERS, "terrain-background-labels", "peak-names", "peak-label", "river-label",
];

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

/** Where to frame a feature, if it has an extent (see frameBounds). */
function frameOf(region: Region, id: string): Bbox | undefined {
  const b = region.bounds.get(id);
  return b && frameBounds(b);
}

/** An extent grown about its middle by `factor` each way, within the map's latitudes. */
function withRoom(b: Bbox, factor: number): Bbox {
  const [dx, dy] = [((b[2] - b[0]) * (factor - 1)) / 2, ((b[3] - b[1]) * (factor - 1)) / 2];
  return frameBounds([b[0] - dx, Math.max(-85, b[1] - dy), b[2] + dx, Math.min(85, b[3] + dy)]);
}

/** Whether a range is seen in the current view: its extent inside the map's window, and its mapped
 * area that of a square at least QUIZ_SEEN px across (measured at its label point, so on the globe as
 * on the flat map), or its extent that wide where it has no area or label point. On a map round the
 * pole the extent is the range's cap, by points round its edge: the corners of a box of longitudes and
 * latitudes round the pole are meaningless (the Transantarctic Mountains' runs from -180° to 180°).
 * Elsewhere it is the box's corners, on the copy of the world nearest the view's centre: past the 180th
 * meridian an extent's longitudes run beyond 180°, while the centre's are within ±180°, so on the flat
 * map Hawaii's or Chukotka's box was projected a world away, never seen, and the map was framed again
 * on every question (ADR 0017, stage 3). */
function inView(map: MapLibre, region: Region, id: string): boolean {
  const b = region.bounds.get(id);
  const f = region.byId.get(id);
  const cap = region.caps?.get(id);
  if (!b || !f) return true; // nothing to frame on
  const { clientWidth: w, clientHeight: h } = map.getContainer();
  const centre = map.getCenter();
  const shift = Math.round((centre.lng - (b[0] + b[2]) / 2) / 360) * 360;
  const points = cap ? capPoints(cap) : [[b[0], b[1]], [b[0], b[3]], [b[2], b[1]], [b[2], b[3]]].map(([x, y]) => [x + shift, y]);
  // On the globe a point on its far side is projected too, as if the globe were glass.
  if (points.some((c) => arc(c, [centre.lng, centre.lat]) > 85)) return false;
  const corners = points.map((c) => map.project(c as [number, number]));
  const xs = corners.map((p) => p.x);
  const ys = corners.map((p) => p.y);
  if (Math.min(...xs) < 0 || Math.max(...xs) > w || Math.min(...ys) < 0 || Math.max(...ys) > h) return false;
  const area = mappedArea(f)?.value;
  const at = f.display?.label;
  if (!area || !at) return Math.max(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys)) >= QUIZ_SEEN;
  const side = Math.sqrt(area) / 111.2; // degrees of latitude
  const [p, q] = [map.project(at), map.project([at[0], at[1] + (at[1] > 0 ? -side : side)])];
  return Math.hypot(p.x - q.x, p.y - q.y) >= QUIZ_SEEN;
}

/** A camera framing a feature on the globe (globeCamera), and how much its zoom was raised over
 * MapLibre's fit to keep the globe's size. */
interface GlobeFit {
  camera: CameraOptions;
  shift: number;
}

/** Frame a feature: on the camera stored for it while the map was a globe, if any, else by MapLibre's
 * fit now. Once zoomed in to the flat map (GLOBE_TO), MapLibre fits with flat-map maths even where the
 * view it flies to is a globe, so a large range picked from a close-up was framed too tightly in the
 * far north (North America at zoom 2.56, not 2.32, Central America off the screen) and too loosely
 * near the equator. On the globe its fit does not depend on where the camera starts (ADR 0014,
 * stage 3). `shift` is set to the framing's zoom shift (detailZoom). */
function frame(map: MapLibre, region: Region, fits: Map<string, GlobeFit>, id: string, shift: { current: number }): void {
  const fit = fits.get(id) ?? (region.caps?.has(id) ? polarCamera(map, region.caps.get(id)!) : undefined);
  if (fit) {
    shift.current = fit.shift;
    map.flyTo({ ...fit.camera, maxDuration: 1200 });
  } else {
    const b = frameOf(region, id);
    if (!b) return;
    shift.current = 0;
    map.fitBounds(b, { padding: PADDING, maxDuration: 1200 });
  }
}

/** The camera that frames an extent on the globe, centred halfway between its south and north edges.
 * MapLibre's fit centres on the flat map's middle, far north for a northern continent (64.6° N for
 * North America, 68° N for Europe), so the continent sat low on the globe with the sky above it.
 * At a given zoom the globe is drawn larger the farther from the equator its centre is (by 1/cos of
 * the centre's latitude, measured), so the zoom is raised to keep the size MapLibre's fit gives
 * (ADR 0014, stage 4). */
function globeCamera(map: MapLibre, b: Bbox): GlobeFit | undefined {
  const cam = map.cameraForBounds(b, { padding: PADDING });
  if (!cam?.center || cam.zoom === undefined) return undefined;
  const from = LngLat.convert(cam.center);
  const lat = (b[1] + b[3]) / 2;
  const rad = Math.PI / 180;
  const shift = Math.log2(Math.cos(lat * rad) / Math.cos(from.lat * rad));
  return { camera: { ...cam, center: [from.lng, lat], zoom: cam.zoom + shift }, shift };
}

/** The zoom that decides how much the map draws (peaks, rivers, names): MapLibre's, less the shift of
 * the last globe framing (globeCamera), so a feature framed on the globe draws what it drew before
 * stage 4 (ADR 0014), when MapLibre's own fit framed it. Zooming by hand moves it as before. As the
 * globe turns into the flat map (GLOBE_FROM to GLOBE_TO), the shift fades out; closer in it is
 * MapLibre's zoom, as before. */
function detailZoom(map: MapLibre, shift: number): number {
  const z = map.getZoom();
  return z - shift * Math.min(1, Math.max(0, (GLOBE_TO - z) / (GLOBE_TO - GLOBE_FROM)));
}

// Antarctica (ADR 0016): MapLibre keeps the view's centre within 85.05° of the equator, as Web Mercator ends
// there. Names and peaks are thinned by zoom on Web Mercator's scale, which grows toward the pole, so on the
// globe the zoom they read is that of a typical latitude of the continent's coasts and ranges.
const POLAR_REF_LAT = 75;
const MAX_CENTRE_LAT = 85;

/** The camera that frames a cap of the globe (a map round the pole, Region.caps): centred on the cap, or as
 * near it as MapLibre allows, at the zoom where the cap's edge reaches the padded window's shorter side
 * (the globe's radius in pixels is MapLibre's getGlobeRadiusPixels). `shift`, as in globeCamera, makes the
 * zoom names and peaks read that of POLAR_REF_LAT (detailZoom). */
function polarCamera(map: MapLibre, cap: Cap): GlobeFit {
  const [lng, lat] = cap.center;
  const at: [number, number] = [lng, Math.max(-MAX_CENTRE_LAT, Math.min(MAX_CENTRE_LAT, lat))];
  const radius = Math.min(80, Math.max(0.5, cap.radius + arc(at, cap.center)));
  const { clientWidth: w, clientHeight: h } = map.getContainer();
  const room = Math.max(50, Math.min(w, h) / 2 - PADDING);
  const rad = Math.PI / 180;
  const worldSize = (room / Math.sin(radius * rad)) * 2 * Math.PI * Math.cos(at[1] * rad);
  const shift = Math.log2(Math.cos(at[1] * rad) / Math.cos(POLAR_REF_LAT * rad));
  return { camera: { center: at, zoom: Math.log2(worldSize / 512), bearing: 0, pitch: 0 }, shift };
}

/** Bring a range to name into view (see the quiz effect in MapView): with room round it, but never
 * farther out than the set's view (`setId`). A range within the set's view whose room would fill it is
 * shown in the set's view; one outside it (an island group the map's opening view leaves out, as
 * Oceania's Hawaii or Antarctica's sub-Antarctic islands) is centred. */
function showRange(map: MapLibre, region: Region, fits: Map<string, GlobeFit>, setId: string, id: string,
  shift: { current: number }): void {
  const cap = region.caps?.get(id);
  const setCap = region.caps?.get(setId);
  if (cap) {
    // A map round the pole (Antarctica) frames by caps (polarCamera).
    const factor = setCap ? Math.max(1, Math.min(QUIZ_ROOM, setCap.radius / cap.radius)) : QUIZ_ROOM;
    const within = !!setCap && arc(cap.center, setCap.center) + cap.radius <= setCap.radius;
    if (within && factor < QUIZ_ROOM) return frame(map, region, fits, setId, shift);
    const fit = polarCamera(map, { ...cap, radius: cap.radius * factor });
    shift.current = fit.shift;
    return void map.flyTo({ ...fit.camera, maxDuration: 1200 });
  }
  const b = frameOf(region, id);
  const set = frameOf(region, setId);
  if (!b) return;
  const factor = set
    ? Math.max(1, Math.min(QUIZ_ROOM, (set[2] - set[0]) / (b[2] - b[0]), (set[3] - set[1]) / (b[3] - b[1])))
    : QUIZ_ROOM;
  const within = !!set && b[0] >= set[0] && b[1] >= set[1] && b[2] <= set[2] && b[3] <= set[3];
  if (within && factor < QUIZ_ROOM) return frame(map, region, fits, setId, shift);
  showExtent(map, withRoom(b, factor), shift);
}

/** Frame an extent: on the globe's camera (globeCamera) where it is framed at a globe's zoom, else by
 * MapLibre's fit. */
function showExtent(map: MapLibre, b: Bbox, shift: { current: number }): void {
  const cam = map.cameraForBounds(b, { padding: PADDING });
  const fit = cam?.zoom !== undefined && cam.zoom < GLOBE_TO ? globeCamera(map, b) : undefined;
  if (fit) {
    shift.current = fit.shift;
    map.flyTo({ ...fit.camera, maxDuration: 1200 });
  } else {
    shift.current = 0;
    map.fitBounds(b, { padding: PADDING, maxDuration: 1200 });
  }
}

/** After a wrong answer, frame the range asked for and the one clicked or named by mistake together
 * (stage 3): by their caps on a map round the pole, else by their extents, which are in the same
 * longitudes (Region.bounds). */
function showBoth(map: MapLibre, region: Region, a: string, b: string, shift: { current: number }): void {
  const [ca, cb] = [region.caps?.get(a), region.caps?.get(b)];
  if (ca && cb) {
    const fit = polarCamera(map, mergeCaps([ca, cb]));
    shift.current = fit.shift;
    return void map.flyTo({ ...fit.camera, maxDuration: 1200 });
  }
  const [ba, bb] = [region.bounds.get(a), region.bounds.get(b)];
  if (!ba || !bb) return;
  showExtent(map, frameBounds([Math.min(ba[0], bb[0]), Math.min(ba[1], bb[1]), Math.max(ba[2], bb[2]), Math.max(ba[3], bb[3])]), shift);
}

/** Store, while the map is a globe, the camera that frames each feature MapLibre would show on it. */
function storeGlobeFits(map: MapLibre, region: Region, fits: Map<string, GlobeFit>): void {
  if (region.caps || fits.size || map.getZoom() >= GLOBE_TO) return; // a polar map frames by caps (polarCamera)
  for (const id of region.bounds.keys()) {
    const b = frameOf(region, id)!;
    if (b[2] - b[0] < 3 && b[3] - b[1] < 3) continue; // framed closer than GLOBE_TO on any window
    const fit = globeCamera(map, b);
    if (fit && fit.camera.zoom! < GLOBE_TO) fits.set(id, fit);
  }
}

/** Frame a feature: a range or river by its extent (frame), a plain, plateau or desert by its outline or,
 * with none, centred on its name at a zoom it is drawn at, and a peak centred at a zoom it is drawn at.
 * Unless `centre` is set, a peak already in view at such a zoom is left where it is. */
function frameFeature(map: MapLibre, region: Region, fits: Map<string, GlobeFit>, id: string,
  shift: { current: number }, centre: boolean): void {
  const p = region.peakPointById.get(id);
  if (p) {
    const at: [number, number] = [p[1], p[2]];
    const zoom = Math.max(map.getZoom(), p[3]);
    if (!centre && map.getBounds().contains(at) && zoom === map.getZoom()) return;
    return void map.easeTo({ center: at, zoom, duration: 1200 });
  }
  const t = region.terrainById.get(id);
  if (t) {
    if (t.outline && region.bounds.has(t.id)) return frame(map, region, fits, t.id, shift);
    return void map.easeTo({ center: t.label, zoom: Math.max(map.getZoom(), t.min_zoom ?? 0), duration: 1200 });
  }
  if (region.riverById.has(id) || region.byId.has(id)) frame(map, region, fits, id, shift);
}

export function MapView({ region, current, selected, colour, shown, zoom, focus = null, onPick, quiz }: Props) {
  const container = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibre | null>(null);
  const pick = useRef(onPick);
  pick.current = onPick;
  const quizOn = !!quiz;
  const quizzing = useRef(quizOn); // read by the map's event handlers
  quizzing.current = quizOn;
  const naming = useRef(false); // a range to name is shown: map clicks answer nothing
  naming.current = !!quiz?.ask;
  // Read by the framing effects below, not a dependency of them: flipping the switch alone does
  // not move the map, only the next pick does.
  const framing = useRef(zoom);
  framing.current = zoom;
  const [ready, setReady] = useState(false);
  const globeFits = useRef(new Map<string, GlobeFit>()); // see frame()
  const detailShift = useRef(0); // see detailZoom()
  const [zoomStep, setZoomStep] = useState(0); // zoom rounded down to 0.5, for label density
  const [measured, setMeasured] = useState(false); // the font names are measured in has loaded
  // Ranges whose name along its line another name crowded out, so it is drawn flat instead (where it
  // may move a line down or up), until the map's tile zoom changes.
  const [crowded, setCrowded] = useState<{ tileZoom: number; ids: Set<string> }>({ tileZoom: -1, ids: new Set() });
  // Ranges on two maps (the Urals, the Caucasus) keep their IDs: start afresh on another map.
  useEffect(() => setCrowded({ tileZoom: -1, ids: new Set() }), [region]);

  useEffect(() => {
    loadMeasureFont().then(() => setMeasured(true), () => {}); // without it, every range name stays flat
  }, []);

  useEffect(() => {
    const map = new MapLibre({
      container: container.current!,
      style: style(region),
      // Open framed on the top group, as drill-down frames each level (see below).
      bounds: frameOf(region, region.index.root),
      fitBoundsOptions: { padding: PADDING },
      // Outside the region extent there is no basemap. This also limits zooming out. A region with
      // focus land draws the land around it, so it can be seen whole on the globe.
      ...(!region.land && { maxBounds: region.index.bbox }),
      // One copy of the world, except for a region across the 180th meridian (Asia): zoomed in on
      // Chukotka, the land east of 180 is drawn by the next copy, so both sides show side by side. So does
      // a map round the pole (Antarctica: the Ross Ice Shelf lies across it).
      renderWorldCopies: crossesAntimeridian(region.index.bbox) || !!region.caps,
      // Seen from above the pole, the whole continent fits only below zoom 0 on small windows.
      ...(region.caps && { minZoom: -2 }),
      attributionControl: { customAttribution: attribution(region), compact: false },
    });
    mapRef.current = map;
    // Before the first frame: the opening view is the top group's globe fit, as a pick of it frames.
    const top = frameOf(region, region.index.root);
    const topCap = region.caps?.get(region.index.root);
    const opening = topCap ? polarCamera(map, topCap) : top && globeCamera(map, top);
    detailShift.current = 0;
    if (opening && opening.camera.zoom! < GLOBE_TO) {
      map.jumpTo(opening.camera);
      // Again once the style has loaded: until then MapLibre holds the camera to the flat map, where at a
      // globe's zoom no centre but the equator fits, and Antarctica opened on the equator (ADR 0016).
      map.once("style.load", () => map.jumpTo(opening.camera));
      detailShift.current = opening.shift;
    }
    const detail = () => detailZoom(map, detailShift.current);
    if (import.meta.env.DEV) Object.assign(window, { __map: map }); // for debugging in the console
    map.addControl(new NavigationControl({ showCompass: false }), "top-right");
    map.on("load", () => setReady(true));
    // Stored on the opening globe view; again once a resize has stopped, or once back on the globe.
    const fits = globeFits.current;
    fits.clear();
    const storeFits = () => storeGlobeFits(map, region, fits);
    let resized: ReturnType<typeof setTimeout> | undefined;
    map.on("load", storeFits);
    map.on("moveend", storeFits);
    map.on("resize", () => {
      fits.clear();
      clearTimeout(resized);
      resized = setTimeout(storeFits, 300);
    });
    // The peak triangle is added before any tile asks for it. Added only when MapLibre found it missing
    // (styleimagemissing), it came too late for the tiles that asked, and MapLibre warned on every map.
    map.addImage("peak", peakIcon(), { pixelRatio: 2 });
    let step = -1;
    const thin = () => {
      const z = Math.floor(detail() * 2) / 2;
      if (z === step || !map.getLayer("peaks")) return;
      map.setFilter("peaks", peaksAt((step = z)));
      for (const layer of RIVER_LAYERS) map.setFilter(layer, riversAt(z));
    };
    map.on("load", thin);
    map.on("move", thin); // a framing can change the shift without changing the zoom
    const step2 = () => setZoomStep(Math.floor(detail() * 2) / 2);
    map.on("load", step2);
    map.on("move", step2);
    // What the pointer is on, for a click and for the tooltip alike: a peak's triangle first (it is
    // small, and drawn under names), then a name drawn on the map (padded, so small names stay easy to
    // hit; a feature without an outline is clicked by its name), then a river, not the range or plain
    // under it, then a range, which beats a terrain outline, as ranges are what the drill-down draws.
    const around = (e: MapLayerMouseEvent, r: number): [[number, number], [number, number]] =>
      [[e.point.x - r, e.point.y - r], [e.point.x + r, e.point.y + r]];
    const peakAt = (e: MapLayerMouseEvent) => {
      const near = map.queryRenderedFeatures(around(e, PEAK_HIT), { layers: ["peaks"] });
      const off = (f: (typeof near)[number]) => {
        const p = map.project((f.geometry as Point).coordinates as [number, number]);
        return Math.hypot(p.x - e.point.x, p.y - e.point.y);
      };
      return near.reduce<(typeof near)[number] | undefined>((best, f) => (!best || off(f) < off(best) ? f : best), undefined);
    };
    const targetAt = (e: MapLayerMouseEvent) => {
      const peak = peakAt(e);
      if (peak) return { kind: "peak" as const, f: peak };
      const name = map.queryRenderedFeatures(around(e, LABEL_HIT), { layers: PICKED_NAMES })[0];
      if (name) return { kind: "name" as const, f: name };
      // A river first; else the deepest range drawn here (a ticked sub-range over its parent), else a plain.
      const under = map.queryRenderedFeatures(e.point, { layers: ["rivers-hit", "ranges-hit", "shown-hit", "terrain-hit"] });
      if (under[0]?.layer.id === "rivers-hit") return { kind: "rivers-hit", f: under[0] };
      const level = (f: (typeof under)[number]) => Number(f.properties?.level ?? 0);
      const range = under
        .filter((f) => f.layer.id !== "terrain-hit")
        .reduce<(typeof under)[number] | undefined>((best, f) => (!best || level(f) > level(best) ? f : best), undefined);
      if (range) return { kind: "ranges-hit", f: range };
      const plain = under.find((f) => f.layer.id === "terrain-hit");
      return plain && { kind: plain.layer.id, f: plain };
    };
    // In quiz mode only a drawn range counts: no names are shown, and a river must not take the click.
    const quizAt = (e: MapLayerMouseEvent) => {
      if (naming.current) return undefined;
      const on = map.queryRenderedFeatures(e.point, { layers: ["ranges-hit"] })[0];
      if (on) return on.properties?.id as string;
      const { x, y } = e.point;
      const box: [[number, number], [number, number]] = [[x - QUIZ_HIT, y - QUIZ_HIT], [x + QUIZ_HIT, y + QUIZ_HIT]];
      const near = new Set(map.queryRenderedFeatures(box, { layers: ["ranges-hit"] }).map((f) => String(f.properties?.id)));
      return near.size === 1 ? [...near][0] : undefined;
    };
    const pickAt = (e: MapLayerMouseEvent) => {
      if (quizzing.current) return quizAt(e);
      return targetAt(e)?.f.properties?.id as string | undefined;
    };
    // Tooltips name what a click would pick, where its name is not on the map: a peak, at its triangle,
    // a river or a plain, plateau or desert, at the pointer. A name on the map says what it is, and a
    // range is named on the map. None in quiz mode.
    const tip = new Popup({ closeButton: false, closeOnClick: false, offset: 8, className: "peak-tip" });
    const tipAt = (e: MapLayerMouseEvent) => {
      const t = quizzing.current ? undefined : targetAt(e);
      const id = String(t?.f.properties?.id);
      const text = t?.kind === "peak" ? String(t.f.properties?.tip)
        : t?.kind === "rivers-hit" ? region.riverById.get(id)?.name
          : t?.kind === "terrain-hit" ? region.terrainById.get(id)?.name : undefined;
      if (!t || !text) return void tip.remove();
      const at = t.kind === "peak" ? (t.f.geometry as Point).coordinates as [number, number] : e.lngLat;
      tip.setLngLat(at).setText(text).addTo(map);
    };
    map.on("click", (e: MapLayerMouseEvent) => {
      const id = pickAt(e);
      if (id) pick.current(String(id));
    });
    map.on("mousemove", (e: MapLayerMouseEvent) => {
      map.getCanvas().style.cursor = pickAt(e) ? "pointer" : "";
      tipAt(e);
    });
    map.on("mouseout", () => tip.remove());
    return () => {
      setReady(false);
      clearTimeout(resized);
      map.remove();
      mapRef.current = null;
    };
  }, [region]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    const level = region.byId.get(current)?.children ?? [];
    const leaf = selected !== current && region.byId.has(selected) ? [selected] : [];
    map.setFilter("river-selected", idIn(region.riverById.has(selected) ? [selected] : []));
    const terrain = region.terrainById.get(selected);
    const outlined = terrain?.outline && !terrain.background ? [selected] : [];
    map.setFilter("terrain-selected-fill", idIn(outlined));
    map.setFilter("terrain-selected-edge", idIn(outlined));
    map.setFilter("ranges-hit", idIn(level));
    // The current level's sub-ranges are outlined in quiz mode only: in Explore only ticked ranges are
    // drawn (owner's choice, 2026-12-03), and the level is only clickable.
    const levelLines = quizOn ? level : [];
    map.setFilter("ranges-line", uncut(levelLines));
    map.setFilter("ranges-cut-line", idIn(levelLines));
    map.setFilter("parent-edge", idIn(hasSoiusaChildren(region, region.byId.get(current)) ? [current] : []));
    map.setFilter("selected-fill", idIn(colour ? [] : leaf));
    map.setFilter("selected-line", uncut(leaf));
    map.setFilter("selected-cut-line", idIn(leaf));
    map.setFilter("ranges-fill", idIn(colour || quizOn ? level : []));
    const opacity: ExpressionSpecification | number = quizOn ? QUIZ_FILL : leaf.length
      ? ["case", ["==", ["get", "id"], selected], FILL_SELECTED, FILL_FADED]
      : FILL_OPACITY;
    map.setPaintProperty("ranges-fill", "fill-opacity", opacity);
    map.setPaintProperty("ranges-fill", "fill-color", quizOn ? QUIZ_TINT : ["get", "fill"]);
    // Ticked ranges: all of them clickable, and those the current level does not colour drawn here.
    // A ticked range with ticked ranges inside it is not drawn as a whole: its sub-ranges cover it (ADR
    // 0003) and their colours would be muddied by its own under them, and its outline would run round
    // sub-ranges not ticked. It is drawn as the sub-ranges no tick lies in or under (gapsOf), in its own
    // colour and with their outlines. A parent its sub-ranges need not fill (SOIUSA's, Antarctica's) is
    // filled under them. Whether it is the range being explored does not matter: a ticked range opened
    // in the list keeps its colour.
    const coloured = new Set(colour ? level : []);
    const extra = [...shown].filter((id) => !coloured.has(id));
    const covered = new Set<string>();
    for (const id of shown) for (const a of ancestry(region.byId, id).slice(0, -1)) covered.add(a.id);
    const filled = extra.filter((id) => !covered.has(id) || partlyCovered(region, region.byId.get(id)!));
    const gaps = gapsOf(region, shown);
    const byOwner = new Map<string, string[]>();
    for (const [gap, owner] of gaps) byOwner.set(owner, [...(byOwner.get(owner) ?? []), gap]);
    const drawn = [...filled, ...gaps.keys()];
    map.setFilter("shown-hit", idMatch([...shown]));
    map.setFilter("shown-fill", idMatch(drawn));
    map.setFilter("shown-line", ["all", idMatch(drawn), ["!=", ["get", "cut"], true]]);
    map.setFilter("shown-cut-line", idMatch(drawn));
    const owners = [...byOwner].filter(([owner]) => region.byId.get(owner)?.display?.fill);
    map.setPaintProperty("shown-fill", "fill-color", owners.length
      ? ["match", ["get", "id"], ...owners.flatMap(([owner, ids]) => [ids, region.byId.get(owner)!.display!.fill]), ["get", "fill"]] as unknown as ExpressionSpecification
      : ["get", "fill"]);
    map.setPaintProperty("shown-fill", "fill-opacity", leaf.length && shown.has(selected)
      ? ["match", ["get", "id"], [selected, ...(byOwner.get(selected) ?? [])], FILL_SELECTED, FILL_FADED]
      : FILL_OPACITY);
  }, [ready, region, current, selected, colour, quizOn, shown]);

  // Quiz mode: names hidden, and the answered question's ranges outlined.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    for (const layer of NAME_LAYERS) map.setLayoutProperty(layer, "visibility", quizOn ? "none" : "visible");
  }, [ready, quizOn]);
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    const ids = (id: string | null | undefined) => (id ? [id] : []);
    // Outlines cut at the 180th meridian are stroked from Region.rangeEdges, as in Explore.
    const marks: [string, string | null | undefined][] = [["right", quiz?.right], ["wrong", quiz?.wrong]];
    for (const [kind, id] of marks) {
      map.setFilter(`quiz-${kind}-fill`, idIn(ids(id)));
      map.setFilter(`quiz-${kind}-line`, uncut(ids(id)));
      map.setFilter(`quiz-${kind}-cut-line`, idIn(ids(id)));
    }
    map.setFilter("quiz-ask-fill", idIn(ids(quiz?.ask)));
    for (const layer of ["quiz-ask-edge", "quiz-ask-line"]) map.setFilter(layer, uncut(ids(quiz?.ask)));
    for (const layer of ["quiz-ask-cut-edge", "quiz-ask-cut-line"]) map.setFilter(layer, idIn(ids(quiz?.ask)));
  }, [ready, quiz?.right, quiz?.wrong, quiz?.ask]);

  // "Name the highlighted range": bring the range into view whatever the zoom switch says, as the
  // question cannot be answered unseen; but leave the view alone where it is seen already. The view is
  // the set's when the range with room round it would be larger, so it moves no farther out than that.
  useEffect(() => {
    const map = mapRef.current;
    const id = quiz?.ask;
    if (!map || !ready || !id) return;
    // Checked once any framing started by the same change (a new set) has ended.
    const check = () => !inView(map, region, id) && showRange(map, region, globeFits.current, current, id, detailShift);
    const later = setTimeout(() => (map.isMoving() ? map.once("moveend", check) : check()));
    return () => {
      clearTimeout(later);
      map.off("moveend", check);
    };
  }, [ready, region, current, quiz?.ask]);
  // After a wrong answer the blue range or the orange one may lie outside the view (zoomed in by hand,
  // or a name chosen whose range is far off): both are then framed together.
  useEffect(() => {
    const map = mapRef.current;
    const [right, wrong] = [quiz?.right, quiz?.wrong];
    if (!map || !ready || !right || !wrong) return;
    const check = () =>
      (!inView(map, region, right) || !inView(map, region, wrong)) && showBoth(map, region, right, wrong, detailShift);
    const later = setTimeout(() => (map.isMoving() ? map.once("moveend", check) : check()));
    return () => {
      clearTimeout(later);
      map.off("moveend", check);
    };
  }, [ready, region, quiz?.right, quiz?.wrong]);
  // Once there is no range to name (the round is over, or the question is "Click the range" now), the
  // set is framed again: the view was the last range's.
  const named = useRef<string | null>(null);
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    const was = named.current;
    named.current = quiz?.ask ?? null;
    if (was && quizOn && !quiz?.ask) frame(map, region, globeFits.current, current, detailShift);
  }, [ready, region, current, quiz?.ask, quizOn]);

  // Names on the map (ADR 0013). The coloured sub-ranges are named along their middle line where
  // the name fits (stage 2), else at the pipeline's label point; a range that is also a plateau
  // (Terrain.range) is left unnamed while the plateau's own name is shown. The selected range, plain,
  // plateau or desert is named by its own layers, in the selected style. Names of plains, plateaus
  // and deserts are thinned by zoom as the pipeline decided (min_zoom).
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    // The current level's sub-ranges while coloured, and every ticked range (app/src/shown.ts).
    const named = new Set([...(colour ? region.byId.get(current)?.children ?? [] : []), ...shown]);
    const ranges = [...named].flatMap((id) => {
      const f = region.byId.get(id);
      const at = f?.display?.label;
      if (!f || !at) return [];
      if ((region.terrainByRange.get(id) ?? []).some((t) => terrainLabelShown(t, selected, zoomStep))) return [];
      const properties = { id, name: displayName(f), sort: -(mappedArea(f)?.value ?? 0) };
      const flatOnly = crowded.tileZoom === Math.floor(zoomStep) && crowded.ids.has(id);
      return [rangeName(f, at, id === selected ? 13 : 12, zoomStep, measured && !flatOnly, properties)];
    });
    const terrain = region.terrainById.get(selected);
    const chosen = [
      ...ranges.filter((f) => f.properties?.id === selected),
      // `sort`: the selected layers order by it as range names do; without it MapLibre warned on every pick.
      ...(terrain && !terrain.background ? [point(terrain.label, { id: terrain.id, name: terrain.name, sort: 0 })] : []),
    ];
    const others = ranges.filter((f) => f.properties?.id !== selected);
    const flat = <G extends Geometry>(fs: GeoFeature<G>[]) => collection(fs.filter((f) => f.geometry.type === "Point"));
    const along = <G extends Geometry>(fs: GeoFeature<G>[]) => collection(fs.filter((f) => f.geometry.type === "LineString"));
    (map.getSource("range-labels") as GeoJSONSource).setData(flat(others));
    (map.getSource("range-line-labels") as GeoJSONSource).setData(along(others));
    (map.getSource("selected-label") as GeoJSONSource).setData(flat(chosen));
    (map.getSource("selected-line-label") as GeoJSONSource).setData(along(chosen));
    map.setFilter("terrain-labels", terrainLabelsAt(zoomStep, selected));
  }, [ready, region, current, selected, colour, shown, zoomStep, measured, crowded]);

  // A name along a line cannot move a line down or up: MapLibre hides it where another name is (and
  // even the selected name, which may overlap others, where its line bends too sharply for it). Once
  // the map is still, each one sent for a range in view and not drawn is drawn flat instead.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    const check = () => {
      if (quizzing.current) return; // names are hidden, not crowded out
      const tileZoom = Math.floor(map.getZoom());
      const view = map.getBounds();
      const lostIn = (layer: string) => {
        const drawn = new Set(map.queryRenderedFeatures({ layers: [layer] }).map((f) => String(f.properties?.id)));
        return (map.getSource(layer) as GeoJSONSource).getData().then((data) =>
          (data as FeatureCollection<LineString>).features.filter((f) => {
            const c = f.geometry.coordinates;
            return !drawn.has(String(f.properties?.id)) && view.contains(c[Math.floor(c.length / 2)] as [number, number]);
          }).map((f) => String(f.properties?.id)));
      };
      Promise.all([lostIn("range-line-labels"), lostIn("selected-line-label")]).then((found) => {
        const lost = found.flat();
        if (!lost.length) return;
        setCrowded((was) => ({
          tileZoom, ids: new Set([...(was.tileZoom === tileZoom ? was.ids : []), ...lost]),
        }));
      });
    };
    map.on("idle", check);
    return () => void map.off("idle", check);
  }, [ready]);

  // Names of rivers and peaks, by zoom, except the selected river and the selected peak or range's
  // highest point, which have their own.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    map.setFilter("river-names", riverNamesAt(zoomStep, region.riverById.has(selected) ? selected : ""));
    map.setFilter("peak-names", peakNamesAt(zoomStep, labelledPeak(region, selected)?.[0] ?? ""));
  }, [ready, region, selected, zoomStep]);

  // The selected peak, ringed, or the selected range's highest point, named beside its triangle.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    const p = labelledPeak(region, selected);
    map.setFilter("peak-selected", idIn(p && p[0] === selected ? [selected] : []));
    const [id, lon, lat, , name, height, ref] = p ?? [];
    const label = name ?? `Unnamed peak (${ref})`;
    const text = height == null ? label : `${label} ${height.toLocaleString("en-GB")} m`;
    (map.getSource("peak-label") as GeoJSONSource).setData(collection(p ? [point([lon!, lat!], { id, name: text })] : []));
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

  // Frame each newly selected feature, while "Zoom to selected feature" is on: a peak is brought into
  // view only if it is not in view already (as when it is clicked on the map).
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready || !framing.current) return;
    frameFeature(map, region, globeFits.current, selected, detailShift, false);
  }, [ready, region, selected]);

  // A row of the list double-clicked: frame and centre its feature, whatever the switch says. Only a
  // new request moves the map, not a new region (App clears the request when the continent changes).
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready || !focus) return;
    frameFeature(map, region, globeFits.current, focus.id, detailShift, true);
  }, [ready, focus]);

  return <div ref={container} className="map" />;
}
