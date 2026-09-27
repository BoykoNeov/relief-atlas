// Feature index written by pipeline/features/gmba.py (data/out/<region>/mountains.json).

import type { FeatureCollection, Geometry } from "geojson";

export type Bbox = [number, number, number, number]; // west, south, east, north

export interface Fact<T> {
  value: T;
  source: string;
  note: string;
}

export interface Feature {
  id: string;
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
  facts: { mapped_area_km2?: Fact<number>[] };
  source_ids: { gmba: number; wikidata: string | null };
  /** Map fill colour and label point (pipeline/features/display.py); only for ranges in the region. */
  display?: { fill: string; label: [number, number] | null };
}

export interface RegionIndex {
  region: string;
  name: string;
  bbox: Bbox;
  root: string;
  features: Feature[];
}

export interface Region {
  index: RegionIndex;
  byId: Map<string, Feature>;
  outlines: FeatureCollection;
  bounds: Map<string, Bbox>;
}

export const REGION = "atlas";

export async function loadRegion(region: string): Promise<Region> {
  const [index, outlines] = await Promise.all([
    fetchJson<RegionIndex>(`/${region}/mountains.json`),
    fetchJson<FeatureCollection>(`/${region}/mountains.geojson`),
  ]);
  const byId = new Map(index.features.map((f) => [f.id, f]));
  const bounds = new Map<string, Bbox>();
  for (const f of outlines.features) {
    bounds.set(String(f.properties?.id), geometryBounds(f.geometry));
  }
  return { index, byId, outlines, bounds };
}

async function fetchJson<T>(url: string): Promise<T> {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url}: HTTP ${r.status} (run the pipeline for this region first)`);
  return r.json() as Promise<T>;
}

function geometryBounds(g: Geometry): Bbox {
  const b: Bbox = [Infinity, Infinity, -Infinity, -Infinity];
  const visit = (c: unknown): void => {
    if (typeof (c as number[])[0] === "number") {
      const [x, y] = c as number[];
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

/** Chain from the top ancestor down to `id`. */
export function ancestry(byId: Map<string, Feature>, id: string): Feature[] {
  const chain: Feature[] = [];
  for (let f = byId.get(id); f; f = f.parent ? byId.get(f.parent) : undefined) chain.unshift(f);
  return chain;
}

export function displayName(f: Feature): string {
  return f.name ?? `Unnamed range (GMBA ${f.source_ids.gmba})`;
}

/** Mapped area as displayed: the value we computed from the outline. */
export function mappedArea(f: Feature): Fact<number> | undefined {
  return f.facts.mapped_area_km2?.find((a) => a.source === "computed");
}
