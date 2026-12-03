// Ranges ticked to stay on the map, coloured and named, at any levels and any number of them, beside
// the level being explored (the sub-ranges of the current range). Kept per continent in this browser.
import type { Feature, Region } from "./data";
import { hasSoiusaChildren } from "./data";

// "shown3": ticks saved before the level-2 start (Europe level 3; 2026-12-02) are left behind, so every
// continent starts once at its first level.
const KEY = (region: string) => `relief-atlas.shown3.${region}`;

/** The level a continent starts at: 2, and 3 on Europe's map (owner's choice, 2026-12-02), or the list's
 * last level where it has fewer. */
export function firstLevel(region: Region): number {
  return Math.min(region.index.region === "europe" ? 3 : 2, maxDepth(region));
}

/** The ranges ticked on this continent in this browser, those still on its map; at first every range
 * down to its first level (firstLevel). */
export function storedShown(region: Region): Set<string> {
  try {
    const stored = localStorage.getItem(KEY(region.index.region));
    if (stored === null) return new Set(rangesToDepth(region, firstLevel(region)));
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
export function partlyCovered(region: Region, f: Feature): boolean {
  return hasSoiusaChildren(region, f) || !!f.source_ids.natural_earth?.length;
}

/** The parts of ticked ranges that their ticked sub-ranges leave out, so a ticked range is still coloured
 * where none of the ranges inside it is ticked: each sub-range under a ticked range (not one whose
 * sub-ranges need not fill it) with no ticked range in or above it below that range, mapped to the ticked
 * range it stands for, whose colour it takes. A ticked range with nothing ticked inside it has none. */
export function gapsOf(region: Region, shown: ReadonlySet<string>): Map<string, string> {
  const gaps = new Map<string, string>();
  const holds = new Map<string, boolean>();
  const holdsTick = (f: Feature): boolean => {
    let v = holds.get(f.id);
    if (v === undefined) holds.set(f.id, (v = children(region, f).some((c) => shown.has(c.id) || holdsTick(c))));
    return v;
  };
  const fill = (f: Feature, owner: string) => {
    for (const c of children(region, f)) {
      if (shown.has(c.id)) continue; // drawn as itself, and fills its own gaps
      if (holdsTick(c) || !drawable(region, c.id)) fill(c, owner);
      else gaps.set(c.id, owner);
    }
  };
  for (const id of shown) {
    const f = region.byId.get(id);
    if (f && holdsTick(f) && !partlyCovered(region, f)) fill(f, id);
  }
  return gaps;
}
