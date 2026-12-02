// Ranges ticked to stay on the map, coloured and named, at any levels and any number of them, beside
// the level being explored (the sub-ranges of the current range). Kept per continent in this browser.
import type { Feature, Region } from "./data";
import { hasSoiusaChildren } from "./data";

// "shown2": ticks saved before level 0 and the level-1 start (2026-12-02) are left behind, so every
// continent starts once at level 1.
const KEY = (region: string) => `relief-atlas.shown2.${region}`;

/** The ranges ticked on this continent in this browser, those still on its map; at first every range of
 * level 1 (the top entry's sub-ranges). */
export function storedShown(region: Region): Set<string> {
  try {
    const stored = localStorage.getItem(KEY(region.index.region));
    if (stored === null) return new Set(rangesToDepth(region, 1));
    const ids = JSON.parse(stored) as unknown;
    if (Array.isArray(ids)) return new Set(ids.filter((id): id is string => typeof id === "string" && drawable(region, id)));
  } catch {
    // storage blocked or garbled: start empty
  }
  return new Set();
}

export function storeShown(region: Region, ids: Set<string>): void {
  try {
    localStorage.setItem(KEY(region.index.region), JSON.stringify([...ids]));
  } catch {
    // storage blocked: the choice lasts until the page is reloaded
  }
}

const outlined = new WeakMap<Region, Set<string>>();

/** A range on this map with an outline of its own (the top entry grouping several ranges has none, though
 * it has an extent, its sub-ranges', to frame the opening view on). */
export function drawable(region: Region, id: string): boolean {
  let ids = outlined.get(region);
  if (!ids) outlined.set(region, (ids = new Set(region.outlines.features.map((f) => String(f.properties?.id)))));
  return !!region.byId.get(id)?.in_region && ids.has(id);
}

/** Ranges on this map under `f`, in the list's order. */
const children = (region: Region, f: Feature) =>
  f.children.map((c) => region.byId.get(c)).filter((c): c is Feature => !!c?.in_region);

/** How many levels the list has below its top entry (the top entry's sub-ranges are level 1). */
export function maxDepth(region: Region): number {
  const down = (f: Feature): number => Math.max(0, ...children(region, f).map((c) => 1 + down(c)));
  const root = region.byId.get(region.index.root);
  return root ? down(root) : 0;
}

/** Every range down to `depth` levels below the top entry: in each branch the range at that level, or
 * the last one where the branch stops sooner. A parent's outline is the union of its sub-ranges' (ADR
 * 0003), so the map is covered once. Where it is not, the parent is kept too, drawn under them: SOIUSA's
 * Alpine units, which can reach beyond their range and need not fill it (ADR 0018), and Antarctica's
 * Natural Earth ranges, whose named sub-ranges cover a part of them only (ADR 0016). */
export function rangesToDepth(region: Region, depth: number): string[] {
  const out: string[] = [];
  const visit = (f: Feature, d: number) => {
    const below = children(region, f);
    if (d > 0 && (d === depth || below.length === 0 || partlyCovered(region, f))) {
      if (drawable(region, f.id)) out.push(f.id);
    }
    if (d < depth) for (const c of below) visit(c, d + 1);
  };
  const root = region.byId.get(region.index.root);
  if (root) visit(root, 0);
  return out;
}

/** A range whose sub-ranges need not fill it (see rangesToDepth). */
function partlyCovered(region: Region, f: Feature): boolean {
  return hasSoiusaChildren(region, f) || !!f.source_ids.natural_earth?.length;
}
