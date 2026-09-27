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
import { displayName, peakHeight, peakName, type Region } from "./data";

// Set once per page, not per map.
if (import.meta.env.PROD) setWorkerUrl(workerUrl);
addProtocol("pmtiles", new Protocol().tile);

const OUTLINE = "#1E5476";
const OCEAN = "#E8F0F2";
const PADDING = 48; // px around a framed feature
// Subdivision fills: see-through so the relief shows; with a range selected, its siblings fade.
const FILL_OPACITY = 0.4;
const FILL_SELECTED = 0.55;
const FILL_FADED = 0.22;
const ATTRIBUTION =
  "Natural Earth II (public domain) · Mountain outlines: GMBA Mountain Inventory v2 (CC BY 4.0) · " +
  "Peaks: GeoNames (CC BY 4.0), Wikidata (CC0) · Rivers: Natural Earth, Wikidata, " +
  "HydroSHEDS v1 (© World Wildlife Fund, Inc. 2006-2022)";
const PEAK_INK = "#4A3826";
const PEAK_HALO = "rgba(252,248,238,0.9)";
const RIVER = "#3F84B0";
const RIVER_SELECTED = "#173F5A";
const RIVER_CASING = "rgba(252,248,238,0.75)";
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
  onPick: (id: string) => void;
}

const idIn = (ids: string[]): FilterSpecification => ["in", ["get", "id"], ["literal", ids]];

function style(region: Region): StyleSpecification {
  const id = region.index.region;
  return {
    version: 8,
    sources: {
      // 512 px images on the 256 px grid (pipeline/raster/basemap.yaml): tileSize must be 256.
      basemap: { type: "raster", url: `pmtiles://${location.origin}/${id}/basemap.pmtiles`, tileSize: 256 },
      ranges: { type: "geojson", data: region.outlines },
      peaks: { type: "geojson", data: region.peakPoints },
      rivers: { type: "geojson", data: region.riverLines },
    },
    layers: [
      { id: "ocean", type: "background", paint: { "background-color": OCEAN } },
      { id: "basemap", type: "raster", source: "basemap" },
      // Parents equal the union of their children, so only the current level is drawn and hit-tested.
      // Colours are chosen by the pipeline (pipeline/features/display.py).
      { id: "ranges-fill", type: "fill", source: "ranges", filter: idIn([]), paint: { "fill-color": ["get", "fill"], "fill-opacity": FILL_OPACITY } },
      { id: "ranges-hit", type: "fill", source: "ranges", filter: idIn([]), paint: { "fill-color": OUTLINE, "fill-opacity": 0 } },
      { id: "selected-fill", type: "fill", source: "ranges", filter: idIn([]), paint: { "fill-color": "rgba(30,84,118,0.20)" } },
      { id: "ranges-line", type: "line", source: "ranges", filter: idIn([]), paint: { "line-color": OUTLINE, "line-width": 1.1 } },
      { id: "selected-line", type: "line", source: "ranges", filter: idIn([]), paint: { "line-color": OUTLINE, "line-width": 2.2 } },
      // Every river at every zoom: there are few, and Natural Earth's own min_zoom (7+) is beyond
      // the basemap's zooms. The hit layer is a wide invisible line, so rivers are easy to click.
      // A light edge under each river keeps it apart from blue range fills and outlines.
      {
        id: "rivers-casing",
        type: "line",
        source: "rivers",
        layout: { "line-cap": "round", "line-join": "round" },
        paint: { "line-color": RIVER_CASING, "line-width": riverWidth(1, 1.6) },
      },
      {
        id: "rivers",
        type: "line",
        source: "rivers",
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
      { id: "rivers-hit", type: "line", source: "rivers", paint: { "line-color": RIVER, "line-width": 12, "line-opacity": 0 } },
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

export function MapView({ region, current, selected, colour, onPick }: Props) {
  const container = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibre | null>(null);
  const pick = useRef(onPick);
  pick.current = onPick;
  const [ready, setReady] = useState(false);

  useEffect(() => {
    const map = new MapLibre({
      container: container.current!,
      style: style(region),
      // Open framed on the top group, as drill-down frames each level (see below).
      bounds: region.bounds.get(region.index.root),
      fitBoundsOptions: { padding: PADDING },
      // Outside the region extent there is no basemap. This also limits zooming out.
      maxBounds: region.index.bbox,
      renderWorldCopies: false,
      attributionControl: { customAttribution: ATTRIBUTION, compact: false },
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
      if (z !== step && map.getLayer("peaks")) map.setFilter("peaks", peaksAt((step = z)));
    };
    map.on("load", thin);
    map.on("zoom", thin);
    const tip = new Popup({ closeButton: false, closeOnClick: false, offset: 8, className: "peak-tip" });
    map.on("mousemove", "peaks", (e: MapLayerMouseEvent) => {
      const p = region.peakById.get(String(e.features?.[0]?.properties?.id));
      if (!p) return;
      const h = peakHeight(p);
      tip.setLngLat(p.coord).setText(h ? `${peakName(p)} · ${h.value.toLocaleString("en-GB")} m` : peakName(p)).addTo(map);
    });
    map.on("mouseleave", "peaks", () => tip.remove());
    map.on("mousemove", "rivers-hit", (e: MapLayerMouseEvent) => {
      const r = region.riverById.get(String(e.features?.[0]?.properties?.id));
      if (r) tip.setLngLat(e.lngLat).setText(r.name).addTo(map);
    });
    map.on("mouseleave", "rivers-hit", () => tip.remove());
    // A click on a river picks the river, not the range under it.
    const riverAt = (e: MapLayerMouseEvent) => map.queryRenderedFeatures(e.point, { layers: ["rivers-hit"] })[0];
    map.on("click", "rivers-hit", (e: MapLayerMouseEvent) => {
      const id = e.features?.[0]?.properties?.id;
      if (id) pick.current(String(id));
    });
    map.on("click", "ranges-hit", (e: MapLayerMouseEvent) => {
      const id = e.features?.[0]?.properties?.id;
      if (id && !riverAt(e)) pick.current(String(id));
    });
    for (const layer of ["ranges-hit", "rivers-hit"]) {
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
  // for EB Garamond, which the pipeline does not build yet. No collision handling.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready || !colour) return;
    const markers = (region.byId.get(current)?.children ?? []).flatMap((id) => {
      const f = region.byId.get(id);
      const at = f?.display?.label;
      if (!f || !at) return [];
      const el = document.createElement("button");
      el.className = id === selected ? "map-label selected" : "map-label";
      el.textContent = displayName(f);
      el.addEventListener("click", (e) => {
        e.stopPropagation();
        pick.current(id);
      });
      return [new Marker({ element: el }).setLngLat(at).addTo(map)];
    });
    return () => markers.forEach((m) => m.remove());
  }, [ready, region, current, selected, colour]);

  // The selected range's highest point, labelled (HTML, like the range labels).
  useEffect(() => {
    const map = mapRef.current;
    const id = region.peaks.ranges[selected]?.highest_point;
    const p = id ? region.peakById.get(id) : undefined;
    if (!map || !ready || !p) return;
    const h = peakHeight(p);
    const el = document.createElement("div");
    el.className = "peak-label";
    el.textContent = h ? `${peakName(p)} ${h.value.toLocaleString("en-GB")} m` : peakName(p);
    const marker = new Marker({ element: el, anchor: "left", offset: [7, 0] }).setLngLat(p.coord).addTo(map);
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
    el.textContent = r.name;
    const marker = new Marker({ element: el, anchor: "bottom", offset: [0, -6] }).setLngLat(r.label).addTo(map);
    return () => {
      marker.remove();
    };
  }, [ready, region, selected]);

  // Frame a river when it is selected. Ranges are framed by `current` below.
  useEffect(() => {
    const map = mapRef.current;
    const b = region.riverById.has(selected) ? region.bounds.get(selected) : undefined;
    if (!map || !ready || !b) return;
    map.fitBounds(b, { padding: PADDING, maxDuration: 1200 });
  }, [ready, region, selected]);

  // Frame the current feature when it changes.
  useEffect(() => {
    const map = mapRef.current;
    const b = region.bounds.get(current);
    if (!map || !ready || !b) return;
    map.fitBounds(b, { padding: PADDING, maxDuration: 1200 });
  }, [ready, region, current]);

  return <div ref={container} className="map" />;
}
