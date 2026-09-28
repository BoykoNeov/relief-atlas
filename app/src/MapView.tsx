import { useEffect, useRef, useState } from "react";
import {
  addProtocol,
  Map as MapLibre,
  Marker,
  NavigationControl,
  Popup,
  setWorkerUrl,
  type FilterSpecification,
  type ExpressionSpecification,
  type MapLayerMouseEvent,
  type StyleSpecification,
} from "maplibre-gl";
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
    sources: {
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
      // Icons only: text would need glyph files. Density comes from the pipeline's min_zoom
      // (pipeline/features/peaks.py), so icons may overlap and never flicker.
      {
        id: "peaks",
        type: "symbol",
        source: "peaks",
        filter: peaksAt(0),
        layout: { "icon-image": "peak", "icon-allow-overlap": true, "icon-ignore-placement": true },
      },
    ],
  };
}

/** Peaks the pipeline allows at this zoom (steps of 0.5, as min_zoom is computed). */
function peaksAt(zoom: number): FilterSpecification {
  return ["<=", ["get", "min_zoom"], Math.floor(zoom * 2) / 2];
}

/** Rivers the pipeline allows at this zoom. */
function riversAt(zoom: number): FilterSpecification {
  return ["<=", ["get", "min_zoom"], zoom];
}
const RIVER_LAYERS = ["rivers-casing", "rivers", "rivers-hit"];

/** A small triangle with a light halo, drawn at 2x for sharp edges. */
/** Whether a plain, plateau or desert has its name on the map: always when selected or a background
 * region, else from the zoom the pipeline chose (min_zoom). */
function terrainLabelShown(t: Terrain, selected: string, zoomStep: number): boolean {
  return t.id === selected || t.background || (t.min_zoom !== null && t.min_zoom <= zoomStep);
}

// Rank of an HTML label when two overlap (declutter): the selected feature's own label first, then
// range labels, largest range first, then terrain labels in the order the pipeline shows them.
const RANK_SELECTED = 1e12;
const rangeRank = (areaKm2: number) => 1e9 + areaKm2;
const terrainRank = (t: Terrain) => (20 - (t.min_zoom ?? 20)) * 1e4 + t.sitelinks;

/** Keeps HTML labels (those with a data-rank) from overlapping, most important first: a label that
 * meets one already placed moves one line down or up, and is hidden if neither is free. MapLibre's
 * own collision handling needs glyph files for EB Garamond, which the pipeline does not build yet.
 * Run when the map stops moving and when labels change, not every frame, so labels do not flicker
 * while the map moves. A label on the far side of the globe (MapLibre dims it) blocks nothing.
 * Background regions (the Sahara) have no rank: they lie under the other labels by design. */
function declutter(root: HTMLElement) {
  const labels = [...root.querySelectorAll<HTMLElement>("[data-rank]")]
    .sort((a, b) => Number(b.dataset.rank) - Number(a.dataset.rank));
  const kept: { left: number; right: number; top: number; bottom: number }[] = [];
  for (const el of labels) {
    el.style.visibility = "";
    el.style.translate = ""; // CSS `translate` adds to the transform MapLibre sets on the marker
    if (el.style.opacity !== "" && Number(el.style.opacity) < 1) continue; // behind the globe: MapLibre dims it to 0.2
    const r = el.getBoundingClientRect();
    const line = r.height + 2;
    const dy = [0, line, -line].find((d) =>
      !kept.some((k) => r.left < k.right && k.left < r.right && r.top + d < k.bottom && k.top < r.bottom + d));
    if (dy === undefined) {
      el.style.visibility = "hidden";
      continue;
    }
    if (dy) el.style.translate = `0 ${dy}px`;
    kept.push({ left: r.left, right: r.right, top: r.top + dy, bottom: r.bottom + dy });
  }
}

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
  // Labels change in several effects below; one declutter pass on the next frame covers them all.
  const pending = useRef(0);
  const tidy = () => {
    cancelAnimationFrame(pending.current);
    pending.current = requestAnimationFrame(() => container.current && declutter(container.current));
  };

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
    map.on("moveend", tidy);
    // A click on a river picks the river, not the range or plain under it; a range beats a terrain
    // outline, as ranges are what the drill-down draws.
    const riverAt = (e: MapLayerMouseEvent) => map.queryRenderedFeatures(e.point, { layers: ["rivers-hit"] })[0];
    const rangeAt = (e: MapLayerMouseEvent) => map.queryRenderedFeatures(e.point, { layers: ["ranges-hit"] })[0];
    const tip = new Popup({ closeButton: false, closeOnClick: false, offset: 8, className: "peak-tip" });
    map.on("mousemove", "peaks", (e: MapLayerMouseEvent) => {
      const f = e.features?.[0];
      if (!f || f.geometry.type !== "Point") return;
      tip.setLngLat(f.geometry.coordinates as [number, number]).setText(String(f.properties?.tip)).addTo(map);
    });
    map.on("mouseleave", "peaks", () => tip.remove());
    map.on("mousemove", "rivers-hit", (e: MapLayerMouseEvent) => {
      const r = region.riverById.get(String(e.features?.[0]?.properties?.id));
      if (r) tip.setLngLat(e.lngLat).setText(r.name).addTo(map);
    });
    map.on("mouseleave", "rivers-hit", () => tip.remove());
    map.on("mousemove", "terrain-hit", (e: MapLayerMouseEvent) => {
      const t = region.terrainById.get(String(e.features?.[0]?.properties?.id));
      if (t && !riverAt(e)) tip.setLngLat(e.lngLat).setText(t.name).addTo(map);
    });
    map.on("mouseleave", "terrain-hit", () => tip.remove());
    map.on("click", "rivers-hit", (e: MapLayerMouseEvent) => {
      const id = e.features?.[0]?.properties?.id;
      if (id) pick.current(String(id));
    });
    map.on("click", "ranges-hit", (e: MapLayerMouseEvent) => {
      const id = e.features?.[0]?.properties?.id;
      if (id && !riverAt(e)) pick.current(String(id));
    });
    map.on("click", "terrain-hit", (e: MapLayerMouseEvent) => {
      const id = e.features?.[0]?.properties?.id;
      if (id && !riverAt(e) && !rangeAt(e)) pick.current(String(id));
    });
    for (const layer of ["ranges-hit", "rivers-hit", "terrain-hit"]) {
      map.on("mouseenter", layer, () => (map.getCanvas().style.cursor = "pointer"));
      map.on("mouseleave", layer, () => (map.getCanvas().style.cursor = ""));
    }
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

  // Labels for the coloured sub-ranges, as HTML on the map: MapLibre's own text needs glyph files
  // for EB Garamond, which the pipeline does not build yet. Overlaps are resolved by declutter. A
  // range that is also a plateau (Terrain.range) is left unlabelled while the plateau's own label is
  // shown.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready || !colour) return;
    const markers = (region.byId.get(current)?.children ?? []).flatMap((id) => {
      const f = region.byId.get(id);
      const at = f?.display?.label;
      if (!f || !at) return [];
      if ((region.terrainByRange.get(id) ?? []).some((t) => terrainLabelShown(t, selected, zoomStep))) return [];
      const el = document.createElement("button");
      el.className = id === selected ? "map-label selected" : "map-label";
      el.dataset.rank = String(id === selected ? RANK_SELECTED : rangeRank(mappedArea(f)?.value ?? 0));
      el.textContent = displayName(f);
      el.addEventListener("click", (e) => {
        e.stopPropagation();
        pick.current(id);
      });
      return [new Marker({ element: el }).setLngLat(at).addTo(map)];
    });
    tidy();
    return () => markers.forEach((m) => m.remove());
  }, [ready, region, current, selected, colour, zoomStep]);

  // The selected range's highest point, labelled (HTML, like the range labels).
  useEffect(() => {
    const map = mapRef.current;
    const id = region.peaks.ranges[selected]?.highest_point;
    const p = id ? region.peakById.get(id) : undefined;
    if (!map || !ready || !p) return;
    const h = peakHeight(p);
    const el = document.createElement("div");
    el.className = "peak-label";
    el.dataset.rank = String(RANK_SELECTED);
    el.textContent = h ? `${peakName(p)} ${h.value.toLocaleString("en-GB")} m` : peakName(p);
    const marker = new Marker({ element: el, anchor: "left", offset: [7, 0] }).setLngLat(p.coord).addTo(map);
    tidy();
    return () => {
      marker.remove();
    };
  }, [ready, region, selected]);

  // The selected river's name, at the middle of its line (HTML, like the range labels).
  useEffect(() => {
    const map = mapRef.current;
    const r = region.riverById.get(selected);
    if (!map || !ready || !r) return;
    const el = document.createElement("div");
    el.className = "river-label";
    el.dataset.rank = String(RANK_SELECTED);
    el.textContent = r.name;
    const marker = new Marker({ element: el, anchor: "bottom", offset: [0, -6] }).setLngLat(r.label).addTo(map);
    tidy();
    return () => {
      marker.remove();
    };
  }, [ready, region, selected]);

  // Names of plains, plateaus and deserts (HTML, like the range labels), thinned by zoom as the
  // pipeline decided (min_zoom). The selected one is always shown. They are the click target of
  // features without an outline, so they get a padded hit area (styles.css).
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    const markers = region.terrain.features.flatMap((t) => {
      if (!terrainLabelShown(t, selected, zoomStep)) return [];
      const el = document.createElement(t.background ? "div" : "button");
      el.className = `terrain-label ${terrainLabelClass(t)}${t.id === selected && !t.background ? " selected" : ""}`;
      if (!t.background) el.dataset.rank = String(t.id === selected ? RANK_SELECTED : terrainRank(t));
      el.textContent = t.name;
      if (!t.background) {
        el.title = t.name;
        el.addEventListener("click", (e) => {
          e.stopPropagation();
          pick.current(t.id);
        });
      }
      return [new Marker({ element: el }).setLngLat(t.label).addTo(map)];
    });
    tidy();
    return () => markers.forEach((m) => m.remove());
  }, [ready, region, selected, zoomStep]);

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
