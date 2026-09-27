import { useEffect, useRef, useState } from "react";
import {
  addProtocol,
  Map as MapLibre,
  Marker,
  NavigationControl,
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
import { displayName, type Region } from "./data";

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
  "Natural Earth II (public domain) · Mountain outlines: GMBA Mountain Inventory v2 (CC BY 4.0)";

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
    ],
  };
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
    map.on("click", "ranges-hit", (e: MapLayerMouseEvent) => {
      const id = e.features?.[0]?.properties?.id;
      if (id) pick.current(String(id));
    });
    map.on("mouseenter", "ranges-hit", () => (map.getCanvas().style.cursor = "pointer"));
    map.on("mouseleave", "ranges-hit", () => (map.getCanvas().style.cursor = ""));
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
    const leaf = selected !== current ? [selected] : [];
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

  // Frame the current feature when it changes.
  useEffect(() => {
    const map = mapRef.current;
    const b = region.bounds.get(current);
    if (!map || !ready || !b) return;
    map.fitBounds(b, { padding: PADDING, maxDuration: 1200 });
  }, [ready, region, current]);

  return <div ref={container} className="map" />;
}
