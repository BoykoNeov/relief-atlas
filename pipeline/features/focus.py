"""The land a region is about, and the land around it (ADR 0009).

A continent's bbox also takes in its neighbours: Africa's reaches into Arabia, Iberia and the
Levant. A region with `focus` in pipeline/regions.yaml is instead about:
  - the Natural Earth countries whose CONTINENT is `continent`,
  - clipped to `clip`, a [west, south, east, north] box, where a continent's countries reach far
    overseas (Europe: France's Guiana, Antilles and Réunion, the Dutch Caribbean, Norway's Bouvet
    Island, the Canaries and Madeira, which Africa takes; ADR 0011). Or a list of boxes, whose union
    is kept; a box with west > east crosses the 180th meridian (North America: the Aleutians reach
    172 E, and Hawaii and the US Pacific islands, left for Oceania, lie between two boxes; ADR 0014),
  - less the countries listed in `without` (Europe leaves Russia out and adds its provinces back),
  - plus the countries listed in `also`, whole, from any continent (South America: Trinidad and
    Tobago, Aruba and Curaçao, which Natural Earth lists under North America, and South Georgia,
    under the open ocean; ADR 0012),
  - optionally `provinces`: Natural Earth provinces of one country, chosen by their `region` field
    or by their ISO 3166-2 code (`iso`). Natural Earth lists Russia under Europe; Asia adds its
    Urals, Siberian and Far Eastern federal districts (ADR 0010), Europe the others and Turkey's
    Thracian provinces (ADR 0011). With `largest_only`, only the largest connected piece of them is
    kept: Istanbul and Çanakkale provinces reach across the straits into Anatolia. One entry, or a
    list of them,
  - the land under its `islands` GMBA ranges (islands Natural Earth files under another
    continent or the open ocean: the Canaries under Spain, Réunion under France, Mauritius under
    "Seven seas"),
  - the polygons of its `layers`, whole (manifest IDs: Antarctica's ice shelves, which float beyond
    the land Natural Earth's countries and land layers draw; ADR 0016),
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
    countries = pyogrio.read_dataframe(z.with_suffix("") / (z.stem + ".shp"), columns=["CONTINENT", "ADMIN"])
    unknown = set(cfg.get("without", []) + cfg.get("also", [])) - set(countries["ADMIN"])
    if unknown:
        raise ValueError(f"no Natural Earth countries named {sorted(unknown)}")
    chosen = countries[(countries["CONTINENT"] == cfg["continent"]) & ~countries["ADMIN"].isin(cfg.get("without", []))]
    continent = shapely.union_all(shapely.make_valid(chosen.geometry.values))
    if clip := cfg.get("clip"):
        continent = clipped(continent, clip)
    parts = [continent, *shapely.make_valid(countries[countries["ADMIN"].isin(cfg.get("also", []))].geometry.values)]
    for prov in _as_list(cfg.get("provinces")):
        parts.append(provinces(prov))
    for layer in cfg.get("layers", []):
        parts.append(layer_land(layer))
    if cfg.get("islands"):
        islands = shapely.union_all(read_outlines(cfg["islands"]).geometry.values)
        near = islands.buffer(ISLAND_REACH_DEG)
        parts.append(shapely.intersection(read_land(near.bounds), near))
    land = shapely.union_all(parts)
    if cfg.get("exclude"):
        cut = shapely.union_all(read_outlines(cfg["exclude"]).geometry.values)
        land = shapely.union_all([g for g in shapely.get_parts(land) if not shapely.intersects(g, cut)])
    return land


def clipped(geom, clip):
    """`geom` within `clip`: one [west, south, east, north] box or a list of them, west > east across
    the 180th meridian."""
    boxes = clip if isinstance(clip[0], list) else [clip]
    if len(boxes) == 1 and boxes[0][0] <= boxes[0][2]:
        return shapely.clip_by_rect(geom, *boxes[0])
    return shapely.intersection(geom, shapely.union_all([bbox_shape(b) for b in boxes]))


def _as_list(v) -> list:
    return [] if v is None else v if isinstance(v, list) else [v]


def layer_land(source: str):
    """Every polygon of one Natural Earth layer (a manifest ID), as one shape."""
    z = raw_file(manifest()[source])
    g = pyogrio.read_dataframe(z.with_suffix("") / (z.stem + ".shp"), columns=[])
    return shapely.union_all(shapely.make_valid(g.geometry.values))


def provinces(prov: dict):
    """The land of one `provinces` entry: a country's Natural Earth provinces by `region` or `iso`."""
    z = raw_file(manifest()[prov["source"]])
    p = pyogrio.read_dataframe(z.with_suffix("") / (z.stem + ".shp"), columns=["admin", "region", "iso_3166_2"],
                               where=f"admin = '{prov['admin']}'")
    field, wanted = ("region", prov["regions"]) if "regions" in prov else ("iso_3166_2", prov["iso"])
    missing = set(wanted) - set(p[field])
    if missing:
        raise ValueError(f"no {prov['admin']} provinces in Natural Earth {field} {sorted(missing)}")
    land = shapely.union_all(shapely.make_valid(p[p[field].isin(wanted)].geometry.values))
    if prov.get("largest_only"):
        land = max(shapely.get_parts(land), key=lambda g: g.area)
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
