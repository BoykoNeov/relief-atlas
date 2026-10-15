/** The continents the app shows, in the order of the switch (ADR 0010, ADR 0011, ADR 0012, ADR 0014, ADR 0015, ADR 0016). The build copies only these
 * regions' pipeline outputs (vite.config.ts); the Atlas region is kept for the pipeline's tests only
 * (ADR 0009). */
export const REGIONS = [
  { id: "africa", name: "Africa" },
  { id: "asia", name: "Asia" },
  { id: "europe", name: "Europe" },
  { id: "south_america", name: "South America" },
  { id: "north_america", name: "North America" },
  { id: "oceania", name: "Oceania" },
  { id: "antarctica", name: "Antarctica" },
] as const;

export type RegionId = (typeof REGIONS)[number]["id"];

const STORE_KEY = "relief-atlas.region";

/** The continent shown last in this browser, else the first. */
export function storedRegion(): RegionId {
  try {
    const id = localStorage.getItem(STORE_KEY);
    const known = REGIONS.find((r) => r.id === id);
    if (known) return known.id;
  } catch {
    // storage blocked: fall through to the default
  }
  return REGIONS[0].id;
}

export function storeRegion(id: RegionId): void {
  try {
    localStorage.setItem(STORE_KEY, id);
  } catch {
    // storage blocked: the choice lasts until the page is reloaded
  }
}
