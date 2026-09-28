"""The land a region is about, and the land around it (ADR 0009).

A continent's bbox also takes in its neighbours: Africa's reaches into Arabia, Iberia and the
Levant. A region with `focus` in pipeline/regions.yaml is instead about:
  - the Natural Earth countries whose CONTINENT is `continent`,
  - optionally `provinces`: Natural Earth provinces of one country, chosen by their `region` field
    (Natural Earth lists Russia under Europe; Asia adds its Urals, Siberian and Far Eastern federal
    districts, ADR 0010),
  - the land under its `islands` GMBA ranges (islands Natural Earth files under another
    continent or the open ocean: the Canaries under Spain, Réunion under France, Mauritius under
    "Seven seas"),
  - minus every piece of land touching the outlines of its `exclude` GMBA ranges (Asia leaves
    New Guinea, which Natural Earth partly lists under Asia as Indonesian, for an Oceania map).
Rivers and terrain outlines are chosen by this land (rivers.py, terrain.py), and the map washes
out the land outside it.

Writes, for the app:
  data/out/<region>/land.geojson        all land, coarse: drawn pale where the basemap has no tiles
  data/out/<region>/neighbours.geojson  land in the bbox outside the focus: the pale wash over the basemap
The focus itself is cached in data/interim/<region>/focus.geojson for the other steps.

Usage:
    uv run python -m pipeline.features.focus africa
"""

from __future__ import annotations

import argparse
import json
import sys

import geopandas as gpd
import pyogrio
import shapely
from shapely.geometry import mapping

from pipeline.config import INTERIM, OUT, RAW, bbox_shape, load_region
from pipeline.features.gmba import read_outlines
from pipeline.features.peaks import manifest, raw_file

NE = RAW / "natural_earth"
LAND = [NE / "ne_10m_land" / "ne_10m_land.shp", NE / "ne_10m_minor_islands" / "ne_10m_minor_islands.shp"]
ISLAND_REACH_DEG = 0.1    # land within this of an island range outline belongs to the island
FINE_DEG = 0.005          # wash over the basemap: matches the basemap's own coastline at zoom 6
COARSE_DEG = 0.05         # land beyond the basemap, seen only at globe zooms
COORD_DIGITS = 4


def read_land(bbox=None):
    parts = [pyogrio.read_dataframe(p, bbox=tuple(bbox) if bbox else None).geometry for p in LAND]
    return shapely.union_all(shapely.make_valid(gpd.pd.concat(parts).values))


def build_focus(region: dict):
    """The focus land (EPSG:4326), or None for a region without `focus`."""
    cfg = region.get("focus")
    if not cfg:
        return None
    src = manifest()[cfg["countries"]]
    z = raw_file(src)
    countries = pyogrio.read_dataframe(z.with_suffix("") / (z.stem + ".shp"), columns=["CONTINENT", "NAME"])
    continent = shapely.union_all(shapely.make_valid(countries[countries["CONTINENT"] == cfg["continent"]].geometry.values))
    parts = [continent]
    if prov := cfg.get("provinces"):
        z = raw_file(manifest()[prov["source"]])
        p = pyogrio.read_dataframe(z.with_suffix("") / (z.stem + ".shp"), columns=["admin", "region"],
                                   where=f"admin = '{prov['admin']}'")
        missing = set(prov["regions"]) - set(p["region"])
        if missing:
            raise ValueError(f"no {prov['admin']} provinces in Natural Earth regions {sorted(missing)}")
        parts.append(shapely.union_all(shapely.make_valid(p[p["region"].isin(prov["regions"])].geometry.values)))
    islands = shapely.union_all(read_outlines(cfg.get("islands", [])).geometry.values)
    near = islands.buffer(ISLAND_REACH_DEG)
    island_land = shapely.intersection(read_land(near.bounds), near)
    land = shapely.union_all([*parts, island_land])
    if cfg.get("exclude"):
        cut = shapely.union_all(read_outlines(cfg["exclude"]).geometry.values)
        land = shapely.union_all([g for g in shapely.get_parts(land) if not shapely.intersects(g, cut)])
    return land


def focus(region: dict):
    """The focus land, built once and cached in data/interim/<region>/focus.geojson."""
    if not region.get("focus"):
        return None
    cache = INTERIM / region["id"] / "focus.geojson"
    key = json.dumps(region["focus"], sort_keys=True)
    if cache.exists():
        with cache.open(encoding="utf-8") as f:
            data = json.load(f)
        if data.get("key") == key:
            return shapely.geometry.shape(data["features"][0]["geometry"])
    geom = build_focus(region)
    cache.parent.mkdir(parents=True, exist_ok=True)
    with cache.open("w", encoding="utf-8", newline="\n") as f:
        json.dump({"type": "FeatureCollection", "key": key,
                   "features": [{"type": "Feature", "properties": {}, "geometry": mapping(geom)}]}, f)
    return geom


def rounded(geom, tolerance: float):
    g = shapely.set_precision(geom.simplify(tolerance, preserve_topology=True), 10 ** -COORD_DIGITS)
    return mapping(g)


def write(region: dict) -> dict:
    land_focus = focus(region)
    if land_focus is None:
        raise ValueError(f"region {region['id']} has no `focus` in pipeline/regions.yaml")
    world = read_land()
    extent = bbox_shape(region["bbox"])
    neighbours = shapely.difference(shapely.intersection(world, extent), land_focus)
    out = OUT / region["id"]
    out.mkdir(parents=True, exist_ok=True)
    sizes = {}
    for name, geom, tol in (("land", world, COARSE_DEG), ("neighbours", neighbours, FINE_DEG)):
        path = out / f"{name}.geojson"
        with path.open("w", encoding="utf-8", newline="\n") as f:
            json.dump({"type": "FeatureCollection",
                       "features": [{"type": "Feature", "properties": {}, "geometry": rounded(geom, tol)}]},
                      f, separators=(",", ":"))
            f.write("\n")
        sizes[name] = path.stat().st_size
    return sizes


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("region")
    args = ap.parse_args()
    region = load_region(args.region)
    sizes = write(region)
    print(f"{region['id']}: " + ", ".join(f"{k}.geojson {v / 1e6:.1f} MB" for k, v in sizes.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
