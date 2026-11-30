// Feature index written by pipeline/features/gmba.py (data/out/<region>/mountains.json),
// peaks written by pipeline/features/peaks.py (data/out/<region>/peaks_map.json, the slim part of
// peaks.json), rivers written by
// pipeline/features/rivers.py (data/out/<region>/rivers.json + rivers.geojson), and plains,
// plateaus and deserts written by pipeline/features/terrain.py (terrain.json + terrain.geojson), and
// for a region with focus land, the land around it from pipeline/features/focus.py (land.geojson,
// neighbours.geojson).

import type { Feature as GeoFeature, FeatureCollection, Geometry, MultiLineString, Position } from "geojson";

export type Bbox = [number, number, number, number]; // west, south, east, north

export interface Fact<T> {
  value: T;
  source: string;
  note: string;
}

export interface Feature {
  id: string;
  /** "mountain_range", or "region" for the entry grouping several top ranges (no outline, no source). */
  type: string;
  name: string | null;
  names: Record<string, string>;
  local_names: string | null;
  gmba_kind: string | null;
  support: "unnamed" | "named" | null;
  level: number;
  parent: string | null;
  children: string[];
  in_region: boolean;
  children_complete: boolean;
  countries: string[];
  /** Notes on claimed land the feature lies in (docs/naming.md, pipeline/features/naming.py). */
  claims?: string[];
  facts: { mapped_area_km2?: Fact<number>[] };
  /** `natural_earth`: the NE_IDs of a range outlined by Natural Earth, where GMBA has none (Antarctica, ADR 0016). */
  source_ids: { gmba: number | null; wikidata: string | null; natural_earth?: number[]; soiusa?: string };
  /** SOIUSA's finer Alpine units (ADR 0018): a supergroup or a group, outlined by ARPA Piemonte, hung under a
   * GMBA range; its outline can reach beyond that range. */
  soiusa_kind?: "supergroup" | "group";
  /** False for a SOIUSA unit still under SOIUSA's Italian name, not yet checked: shown in Explore, never
   * asked in the quiz (ADR 0018). Absent elsewhere. */
  name_checked?: boolean;
  /** What the region's top entry groups, and why (pipeline/regions.yaml `top_note`); on a single top range too (ADR 0014). */
  note?: string;
  /** The region's top entry only: the children its view is framed on, where not all of them (pipeline/regions.yaml
   * `top_frame`; Oceania opens on its main land, not on Hawaii and Easter Island too, ADR 0015). */
  frame?: string[];
  /** Map fill colour, label point and, for an elongated range, the middle line its name follows
   * (pipeline/features/display.py); only for ranges in the region. */
  display?: { fill: string; label: [number, number] | null; line: [number, number][] | null };
  /** How well known the range is (pipeline/features/range_tiers.py; ADR 0017, stage 2): its item's
   * Wikipedias other than Cebuano, log2 of the count it is ranked by, and its tier (1 a school atlas
   * would label, 3 specialist). Only for ranges the quiz can ask, else null. */
  wikipedias: number | null;
  importance: number | null;
  tier: 1 | 2 | 3 | null;
}

export interface RegionIndex {
  region: string;
  name: string;
  bbox: Bbox;
  root: string;
  features: Feature[];
}

export interface Peak {
  id: string;
  type: "peak";
  name: string | null;
  names: Record<string, string>;
  kind: string;
  coord: [number, number];
  /** Deepest range whose outline contains the peak. */
  range: string | null;
  /** Heights in display order (ADR 0007): Wikidata, then GeoNames, then Natural Earth. */
  facts: { height_m?: Fact<number>[]; model_height_m?: Fact<number>[] };
  sitelinks: number;
  importance: number;
  /** First map zoom at which the peak is drawn. */
  min_zoom: number;
  source_ids: { geonames: number | null; wikidata: string | null; ne: number | null };
  /** Another name a government uses (docs/naming.md; Denali, ADR 0014). */
  notes?: string[];
}

export interface RangePeaks {
  peaks: number;
  peaks_with_height: number;
  /** Highest peak inside the outline with a stated height, or null if none has one. */
  highest_point: string | null;
  highest_peaks: string[];
}

/** One peak on the map (pipeline/features/peaks.py MAP_FIELDS): id, lon, lat, min_zoom, name, displayed
 * height, for an unnamed peak the source ID that names it ("GeoNames 123"), and the deepest range
 * whose outline contains it. */
export type PeakPoint = [string, number, number, number, string | null, number | null, string | null, string | null];

export interface PeakIndex {
  region: string;
  /** What is not checked yet in this region's peaks, for the panel. */
  note?: string;
  ranges: Record<string, RangePeaks>;
  /** Every peak, for the map. */
  points: PeakPoint[];
  /** Full records, only for the peaks the panel lists (each range's highest peaks; ADR 0010). */
  peaks: Peak[];
}

/** A river or feature it points to (mouth, tributary); `id` only when it is drawn on the map. */
export interface RiverRef {
  wikidata: string;
  name: string | null;
  id?: string;
}

export interface River {
  id: string;
  type: "river";
  name: string;
  names: Record<string, string>;
  /** Drawn river it flows into, and drawn rivers that flow into it. */
  parent: string | null;
  children: string[];
  /** Where the line comes from (ADR 0006); both for the Paraguay, whose upper course is traced (ADR 0012, stage 10). */
  geometry_source: "natural_earth" | "hydrorivers" | "natural_earth+hydrorivers";
  rank: number;
  /** First map zoom the river is drawn at (0: always). */
  min_zoom: number;
  /** length_km: Wikidata stated length(s) first, then the drawn line's length (source "computed"). */
  facts: { length_km: Fact<number>[]; basin_km2?: Fact<number>[] };
  mouth: RiverRef[];
  /** The best-known tributaries in Wikidata, drawn ones first; `tributaries_total` counts all. */
  tributaries: RiverRef[];
  tributaries_total: number;
  countries: string[];
  /** Notes on claimed land the feature lies in (docs/naming.md, pipeline/features/naming.py). */
  claims?: string[];
  sitelinks: number;
  /** Where the selected river's label goes. */
  label: [number, number];
  source_ids: { wikidata: string | null; ne: number[]; ne_pieces?: number[]; hyriv: number | null };
  checked?: string;
  checked_by?: string;
  note?: string;
}

export interface RiverIndex {
  region: string;
  /** What is not checked yet in this region's rivers, for the panel. */
  note?: string;
  /** Statements the sources require; `hydrosheds` is present when gap-filled rivers are drawn. */
  attribution: { hydrosheds?: string; hydrorivers?: string };
  rivers: River[];
}

export type TerrainType = "desert" | "erg" | "hamada" | "plateau" | "plain" | "chott" | "basin" | "depression" | "scrubland" | "savanna" | "salt_lake" | "seasonal_lake" | "ice_dome";

/** A plain, plateau, desert, erg, hamada or chott (ADR 0008). */
export interface Terrain {
  id: string;
  type: TerrainType;
  name: string;
  names: Record<string, string>;
  /** Background region containing it (the Sahara), and what it contains. */
  parent: string | null;
  children: string[];
  /** True: a soft Natural Earth outline is drawn. False: only its name, at `label`. */
  outline: boolean;
  /** Manifest ID of the outline's layer (OUTLINE_SOURCES), null without an outline. */
  outline_source: string | null;
  /** A background region: labelled large, no click area of its own. */
  background: boolean;
  label: [number, number];
  /** First map zoom at which its name is shown; null for background regions. */
  min_zoom: number | null;
  /** mapped_area_km2: from the whole outline (source "computed"); the rest as stated in Wikidata. */
  facts: { mapped_area_km2?: Fact<number>[]; area_km2?: Fact<number>[]; elevation_m?: Fact<number>[] };
  countries: string[];
  /** Notes on claimed land the feature lies in (docs/naming.md, pipeline/features/naming.py). */
  claims?: string[];
  sitelinks: number;
  source_ids: { wikidata: string | null; ne: number | null; geonames: string | null };
  /** GMBA range that is the same feature (a plateau GMBA also outlines, as its rugged part), or null. */
  range: string | null;
  /** Plain-language note for the panel: approximate extent, source fixes. */
  note: string;
}

export interface TerrainIndex {
  region: string;
  /** What is not checked yet in this region's terrain, for the panel. */
  note?: string;
  features: Terrain[];
}

export interface Region {
  index: RegionIndex;
  byId: Map<string, Feature>;
  outlines: FeatureCollection;
  /** Range outlines cut at the 180th meridian (Chukotka's on the Asia map, the Transantarctic and Queen Maud
   * Mountains on Antarctica's), as lines without the cut edges, for the outline layers; those outlines are
   * marked `cut` in `outlines` (see cutEdges). */
  rangeEdges: FeatureCollection;
  /** Extent of every range outline and river line, by ID. */
  bounds: Map<string, Bbox>;
  /** On a map round the pole (Antarctica, ADR 0016), where a longitude-latitude extent says little: the
   * cap of the globe each feature lies in, by ID; null on other maps. */
  caps: Map<string, Cap> | null;
  peaks: PeakIndex;
  /** Full records of the peaks a range's panel lists; any other peak's is fetched (loadPeak). */
  peakById: Map<string, Peak>;
  /** Every peak on the map, by ID: what a click on it can show before its record has come. */
  peakPointById: Map<string, PeakPoint>;
  /** Every peak, with its tooltip text (`tip`) and, for a named peak, its map name (`name`, `height`). */
  peakPoints: FeatureCollection;
  rivers: RiverIndex;
  riverById: Map<string, River>;
  /** River lines, each with its river's `name`. */
  riverLines: FeatureCollection;
  terrain: TerrainIndex;
  terrainById: Map<string, Terrain>;
  /** Terrain features linked to each GMBA range (Terrain.range), by range ID. */
  terrainByRange: Map<string, Terrain[]>;
  terrainOutlines: FeatureCollection;
  /** All land, coarse, and the land in the extent outside the region's focus; null for a region
   * without focus land (its extent is all it shows). */
  land: FeatureCollection | null;
  neighbours: FeatureCollection | null;
}

export async function loadRegion(region: string): Promise<Region> {
  const [index, outlines, peaks, rivers, riverLines, terrain, terrainOutlines, land, neighbours] = await Promise.all([
    fetchJson<RegionIndex>(`/${region}/mountains.json`),
    fetchJson<FeatureCollection>(`/${region}/mountains.geojson`),
    fetchJson<PeakIndex>(`/${region}/peaks_map.json`),
    fetchJson<RiverIndex>(`/${region}/rivers.json`),
    fetchJson<FeatureCollection>(`/${region}/rivers.geojson`),
    fetchJson<TerrainIndex>(`/${region}/terrain.json`),
    fetchJson<FeatureCollection>(`/${region}/terrain.geojson`),
    fetchOptional<FeatureCollection>(`/${region}/land.geojson`),
    fetchOptional<FeatureCollection>(`/${region}/neighbours.geojson`),
  ]);
  const byId = new Map(index.features.map((f) => [f.id, f]));
  const rangeEdges = cutEdges(outlines);
  const wrap = crossesAntimeridian(index.bbox);
  const bounds = new Map<string, Bbox>();
  for (const f of outlines.features) {
    bounds.set(String(f.properties?.id), geometryBounds(f.geometry, wrap));
  }
  const caps = isPolar(index.bbox) ? new Map<string, Cap>() : null;
  if (caps) {
    for (const f of [...outlines.features, ...riverLines.features, ...terrainOutlines.features]) {
      caps.set(String(f.properties?.id), geometryCap(f.geometry));
    }
  }
  const peakById = new Map(peaks.peaks.map((p) => [p.id, p]));
  const peakPointById = new Map(peaks.points.map((p) => [p[0], p]));
  const peakPoints: FeatureCollection = {
    type: "FeatureCollection",
    features: peaks.points.map(([id, lon, lat, minZoom, name, height, ref]) => {
      const label = name ?? `Unnamed peak (${ref})`;
      return {
        type: "Feature",
        geometry: { type: "Point", coordinates: [lon, lat] },
        properties: {
          id, min_zoom: minZoom, tip: height === null ? label : `${label} · ${height.toLocaleString("en-GB")} m`,
          // For the name on the map: unnamed peaks get none; "" stands for none, as GeoJSON drops nulls.
          name: name ?? "", height: height === null ? "" : `${height.toLocaleString("en-GB")} m`,
          sort: minZoom * 1e5 - (height ?? 0),
        },
      };
    }),
  };
  for (const f of riverLines.features) bounds.set(String(f.properties?.id), geometryBounds(f.geometry, wrap));
  const riverById = new Map(rivers.rivers.map((r) => [r.id, r]));
  for (const f of riverLines.features) f.properties = { ...f.properties, name: riverById.get(String(f.properties?.id))?.name ?? "" };
  for (const f of terrainOutlines.features) bounds.set(String(f.properties?.id), geometryBounds(f.geometry, wrap));
  const terrainById = new Map(terrain.features.map((t) => [t.id, t]));
  const terrainByRange = new Map<string, Terrain[]>();
  for (const t of terrain.features) {
    if (t.range) terrainByRange.set(t.range, [...(terrainByRange.get(t.range) ?? []), t]);
  }
  // A range whose SOIUSA groups reach beyond its own outline (ADR 0018) is framed on both.
  for (const f of index.features) {
    const own = bounds.get(f.id);
    if (!own || f.source_ids.soiusa || !f.children.some((c) => byId.get(c)?.source_ids.soiusa)) continue;
    const parts = f.children.map((c) => bounds.get(c)).filter((b): b is Bbox => !!b);
    bounds.set(f.id, parts.reduce((a, b) => [Math.min(a[0], b[0]), Math.min(a[1], b[1]),
      Math.max(a[2], b[2]), Math.max(a[3], b[3])], own));
  }
  // An entry without an outline (the region's top entry) spans its children, or those it is framed on.
  for (const f of index.features) {
    if (bounds.has(f.id)) continue;
    const parts = (f.frame ?? f.children).map((c) => bounds.get(c)).filter((b): b is Bbox => !!b);
    if (parts.length) bounds.set(f.id, parts.reduce((a, b) => [Math.min(a[0], b[0]), Math.min(a[1], b[1]),
      Math.max(a[2], b[2]), Math.max(a[3], b[3])]));
    const capParts = caps && (f.frame ?? f.children).map((c) => caps.get(c)).filter((c): c is Cap => !!c);
    if (caps && capParts?.length && !caps.has(f.id)) caps.set(f.id, mergeCaps(capParts));
  }
  return {
    index, byId, outlines, rangeEdges, bounds, caps, peaks, peakById, peakPointById, peakPoints, rivers, riverById, riverLines,
    terrain, terrainById, terrainByRange, terrainOutlines, land, neighbours,
  };
}

// pipeline/features/peaks.py RECORD_FILES and record_file: a peak's record is in peaks/<n>.json, n its
// ID's number modulo 256.
const RECORD_FILES = 256;
const recordFile = (id: string) => Number(id.slice(1)) % RECORD_FILES;
const recordFiles = new Map<string, Promise<Map<string, Peak>>>();

/** A peak's full record: from the region's panel list, else from its file, fetched once per file.
 * Rejects when the file is missing or older than the map (the peak step was not run again). */
export function loadPeak(region: Region, id: string): Promise<Peak> {
  const listed = region.peakById.get(id);
  if (listed) return Promise.resolve(listed);
  const url = `/${region.index.region}/peaks/${recordFile(id)}.json`;
  let file = recordFiles.get(url);
  if (!file) {
    file = fetchOptional<{ peaks: Peak[] }>(url).then((d) => {
      if (!d) throw new Error(`${url} is missing`);
      return new Map(d.peaks.map((p) => [p.id, p]));
    });
    file.catch(() => recordFiles.delete(url)); // try again on the next click
    recordFiles.set(url, file);
  }
  return file.then((peaks) => {
    const p = peaks.get(id);
    if (!p) throw new Error(`${url} has no peak ${id}`);
    return p;
  });
}

async function fetchJson<T>(url: string): Promise<T> {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url}: HTTP ${r.status} (run the pipeline for this region first)`);
  return r.json() as Promise<T>;
}

/** A file only some regions have. The dev server answers a missing file with the app's own page,
 * so anything that is not JSON counts as missing. */
async function fetchOptional<T>(url: string): Promise<T | null> {
  const r = await fetch(url);
  if (!r.ok) return null;
  try {
    return (await r.json()) as T;
  } catch {
    return null;
  }
}

/** West > east: the region's extent crosses the 180th meridian (Asia reaches Chukotka), as in
 * GeoJSON and pipeline/config.py. */
export function crossesAntimeridian(bbox: Bbox): boolean {
  return bbox[0] > bbox[2];
}

/** The extent to frame a feature on: its own, cut to 179° of longitude about its middle if wider.
 * MapLibre's globe fit reads an extent 180° or wider as running the other way round the globe, and
 * zooms in too far: North America's top range (181.7°, the Commander Islands to Greenland) opened
 * with Central America off the screen on large windows (ADR 0014, stage 3). What is cut lies on the
 * globe's edge in such a view anyway. */
export function frameBounds(b: Bbox): Bbox {
  const cut = (b[2] - b[0] - 179) / 2;
  return cut > 0 ? [b[0] + cut, b[1], b[2] - cut, b[3]] : b;
}

/** A ring's edge along the 180th meridian: both ends on it, on the same side. */
const onAntimeridian = (a: Position, b: Position) => Math.abs(a[0]) === 180 && a[0] === b[0];

type Span = [number, number]; // south, north

/** What is left of a stretch of latitudes once `cuts` are taken out of it. */
function spanMinus(span: Span, cuts: Span[]): Span[] {
  let left: Span[] = [span];
  for (const [s, n] of cuts) {
    left = left.flatMap(([a, b]): Span[] => (n <= a || s >= b ? [[a, b]] : [
      ...(s > a ? [[a, s] as Span] : []),
      ...(n < b ? [[n, b] as Span] : []),
    ]));
  }
  return left;
}

/** The outlines that touch the 180th meridian, as lines without their cut edges. GeoJSON cuts a range
 * across the meridian into pieces on either side; their outlines, stroked whole, drew a line where the
 * pieces meet. An edge on the meridian is dropped where the other side has one at the same latitudes;
 * where it has none, it is the outline's real edge and stays (the Transantarctic Mountains' pieces
 * meet the meridian over different stretches). Each such outline is marked `cut: true`, so the outline
 * layers skip it and stroke these lines instead (MapView). Only those few are copied: a second copy of
 * every outline would be indexed again by MapLibre (Asia's is 1.9 MB). */
function cutEdges(outlines: FeatureCollection): FeatureCollection {
  const features: GeoFeature<MultiLineString>[] = [];
  for (const f of outlines.features) {
    const g = f.geometry;
    if (g.type !== "Polygon" && g.type !== "MultiPolygon") continue;
    const rings = g.type === "Polygon" ? g.coordinates : g.coordinates.flat();
    if (!rings.some((r) => r.some(([lon]) => Math.abs(lon) === 180))) continue;
    // The edges on the meridian, by side, as stretches of latitude; and where both sides have one.
    const sides = new Map<number, Span[]>([[180, []], [-180, []]]);
    for (const ring of rings) {
      ring.forEach((p, i) => {
        const q = ring[i + 1];
        if (q && onAntimeridian(p, q)) sides.get(p[0])!.push([Math.min(p[1], q[1]), Math.max(p[1], q[1])]);
      });
    }
    const shared = sides.get(180)!.flatMap(([s1, n1]) => sides.get(-180)!.flatMap(([s2, n2]): Span[] =>
      Math.max(s1, s2) < Math.min(n1, n2) ? [[Math.max(s1, s2), Math.min(n1, n2)]] : []));
    const lines: Position[][] = [];
    for (const closed of rings) {
      // Start the ring just after an edge on the meridian, so no line is broken elsewhere.
      const ring = closed.slice(0, -1);
      const k = ring.findIndex((p, i) => onAntimeridian(p, ring[(i + 1) % ring.length]));
      const from = k < 0 ? 0 : (k + 1) % ring.length;
      const walk = [...ring.slice(from), ...ring.slice(0, from), ring[from]];
      let run: Position[] = [walk[0]];
      for (let i = 1; i < walk.length; i++) {
        const [a, b] = [walk[i - 1], walk[i]];
        if (onAntimeridian(a, b)) {
          if (run.length > 1) lines.push(run);
          run = [b];
          const kept = spanMinus([Math.min(a[1], b[1]), Math.max(a[1], b[1])], shared);
          for (const [s, n] of kept) lines.push([[a[0], s], [a[0], n]]);
        } else {
          run.push(b);
        }
      }
      if (run.length > 1) lines.push(run);
    }
    f.properties = { ...f.properties, cut: true };
    features.push({ type: "Feature", geometry: { type: "MultiLineString", coordinates: lines }, properties: { id: f.properties.id } });
  }
  return { type: "FeatureCollection", features };
}

/** Extent of a geometry. With `wrap` (a region crossing the 180th meridian), longitudes west of 0
 * lie east of 180 and are counted past it (190 for 170 W), so a range on both sides of the meridian
 * is framed as the few degrees it spans, not the whole world. MapLibre frames such bounds. */
function geometryBounds(g: Geometry, wrap = false): Bbox {
  const b: Bbox = [Infinity, Infinity, -Infinity, -Infinity];
  const visit = (c: unknown): void => {
    if (typeof (c as number[])[0] === "number") {
      const [lon, y] = c as number[];
      const x = wrap && lon < 0 ? lon + 360 : lon;
      b[0] = Math.min(b[0], x);
      b[1] = Math.min(b[1], y);
      b[2] = Math.max(b[2], x);
      b[3] = Math.max(b[3], y);
    } else {
      (c as unknown[]).forEach(visit);
    }
  };
  if ("coordinates" in g) visit(g.coordinates);
  return b;
}

/** A region whose extent goes all the way round the globe and reaches far south: Antarctica (ADR 0016). */
export function isPolar(bbox: Bbox): boolean {
  return bbox[0] === -180 && bbox[2] === 180 && bbox[1] <= -80;
}

/** A cap of the globe: the points within `radius` degrees (great-circle) of `center` [lon, lat]. */
export interface Cap {
  center: [number, number];
  radius: number;
}

const RAD = Math.PI / 180;
type Vec = [number, number, number];
const toVec = ([lon, lat]: number[]): Vec =>
  [Math.cos(lat * RAD) * Math.cos(lon * RAD), Math.cos(lat * RAD) * Math.sin(lon * RAD), Math.sin(lat * RAD)];
const toLonLat = ([x, y, z]: Vec): [number, number] => [Math.atan2(y, x) / RAD, Math.atan2(z, Math.hypot(x, y)) / RAD];
/** Great-circle distance between two points, in degrees. */
export function arc(a: number[], b: number[]): number {
  const [u, v] = [toVec(a), toVec(b)];
  return Math.acos(Math.min(1, Math.max(-1, u[0] * v[0] + u[1] * v[1] + u[2] * v[2]))) / RAD;
}

function capOfPoints(points: number[][]): Cap {
  const sum: Vec = [0, 0, 0];
  for (const p of points) toVec(p).forEach((c, i) => (sum[i] += c));
  const center = toLonLat(sum);
  return { center, radius: points.reduce((r, p) => Math.max(r, arc(center, p)), 0) };
}

/** The cap holding a geometry: centred on the mean of its points on the sphere. */
function geometryCap(g: Geometry): Cap {
  const points: number[][] = [];
  const visit = (c: unknown): void => {
    if (typeof (c as number[])[0] === "number") points.push(c as number[]);
    else (c as unknown[]).forEach(visit);
  };
  if ("coordinates" in g) visit(g.coordinates);
  return capOfPoints(points);
}

/** A cap holding several caps. */
export function mergeCaps(caps: Cap[]): Cap {
  const { center } = capOfPoints(caps.map((c) => c.center));
  return { center, radius: Math.max(...caps.map((c) => arc(center, c.center) + c.radius)) };
}

/** `n` points evenly round a cap's edge (and its centre, first): where a cap's extent is to be seen in a
 * view, as the corners of a longitude-latitude box are meaningless round the pole. */
export function capPoints(cap: Cap, n = 12): [number, number][] {
  const c = toVec(cap.center);
  // Two unit vectors at right angles to the centre and to each other.
  const ref: Vec = Math.abs(c[2]) < 0.9 ? [0, 0, 1] : [1, 0, 0];
  const cross = (a: Vec, b: Vec): Vec => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const unit = (a: Vec): Vec => a.map((v) => v / Math.hypot(...a)) as Vec;
  const e1 = unit(cross(c, ref));
  const e2 = cross(c, e1);
  const r = Math.min(cap.radius, 179) * RAD;
  const points: [number, number][] = [cap.center];
  for (let i = 0; i < n; i++) {
    const t = (2 * Math.PI * i) / n;
    points.push(toLonLat(c.map((v, k) => v * Math.cos(r) + (e1[k] * Math.cos(t) + e2[k] * Math.sin(t)) * Math.sin(r)) as Vec));
  }
  return points;
}

/** Chain from the top ancestor down to `id`. */
export function ancestry(byId: Map<string, Feature>, id: string): Feature[] {
  const chain: Feature[] = [];
  for (let f = byId.get(id); f; f = f.parent ? byId.get(f.parent) : undefined) chain.unshift(f);
  return chain;
}

/** A range whose children are SOIUSA's units (ADR 0018), drawn over it and reaching beyond it. */
export function hasSoiusaChildren(region: Region, f: Feature | undefined): boolean {
  return !!f && !f.source_ids.soiusa && f.children.some((c) => region.byId.get(c)?.source_ids.soiusa);
}

export function displayName(f: Feature): string {
  return f.name ?? `Unnamed range (GMBA ${f.source_ids.gmba})`;
}

/** Mapped area as displayed: the value we computed from the outline. */
export function mappedArea(f: Feature): Fact<number> | undefined {
  return f.facts.mapped_area_km2?.find((a) => a.source === "computed");
}

export function peakName(p: Peak): string {
  const { geonames, wikidata } = p.source_ids;
  const ref = geonames ? `GeoNames ${geonames}` : wikidata ? `Wikidata ${wikidata}` : "no source name";
  return p.name ?? `Unnamed peak (${ref})`;
}

/** Height as displayed: the first stated height in display order. */
export function peakHeight(p: Peak): Fact<number> | undefined {
  return p.facts.height_m?.[0];
}

/** Credit for each terrain outline layer (pipeline/sources/manifest.yaml IDs). */
export const OUTLINE_SOURCES: Record<string, string> = {
  ne_10m_regions_polys: "Natural Earth 1:10m geography regions",
  ne_10m_playas: "Natural Earth 1:10m playas",
};

export const SOURCE_NAMES: Record<string, string> = {
  wikidata: "Wikidata",
  geonames: "GeoNames",
  natural_earth: "Natural Earth",
};

/** Stated heights that differ from the displayed one (ADR 0007: any difference is footnoted). */
export function heightDisagreement(p: Peak): Fact<number>[] {
  const shown = peakHeight(p);
  return shown ? (p.facts.height_m ?? []).filter((h) => h.value !== shown.value) : [];
}

/** Length as displayed: Wikidata's stated length, else the drawn line's ("mapped length"). */
export function riverLength(r: River): Fact<number> {
  return r.facts.length_km[0];
}

export function mappedLength(r: River): Fact<number> | undefined {
  return r.facts.length_km.find((l) => l.source === "computed");
}

/** Rivers from the top down to `id`, following the rivers they flow into. */
export function riverAncestry(byId: Map<string, River>, id: string): River[] {
  const chain: River[] = [];
  for (let r = byId.get(id); r && !chain.includes(r); r = r.parent ? byId.get(r.parent) : undefined) chain.unshift(r);
  return chain;
}

export const TERRAIN_KINDS: Record<TerrainType, string> = {
  desert: "desert",
  erg: "erg (sand sea)",
  hamada: "hamada (rocky desert plateau)",
  plateau: "plateau",
  plain: "plain",
  chott: "salt flat",
  salt_lake: "salt lake",
  seasonal_lake: "seasonal lake",
  basin: "basin",
  depression: "depression",
  scrubland: "semi-arid scrubland",
  savanna: "tropical savanna",
  ice_dome: "ice dome",
};

/** Label class (CLAUDE.md label table): r1 for background regions, w3 for salt flats and lakes, r2 for
 * features a school atlas would label (10+ Wikipedias), r3 for the rest. */
export function terrainLabelClass(t: Terrain): "r1" | "r2" | "r3" | "w3" {
  if (t.background) return "r1";
  if (t.type === "chott" || t.type === "salt_lake" || t.type === "seasonal_lake") return "w3";
  return t.sitelinks >= 10 ? "r2" : "r3";
}

export function terrainAncestry(byId: Map<string, Terrain>, id: string): Terrain[] {
  const chain: Terrain[] = [];
  for (let t = byId.get(id); t && !chain.includes(t); t = t.parent ? byId.get(t.parent) : undefined) chain.unshift(t);
  return chain;
}
