"""Trial (option 2): grow approximate outlines for named plains/plateaus from the elevation grid.

One parameter set per feature type, at three strictness levels. All seeds compete: each flat cell
goes to the seed with the shortest path to it through flat ground (geodesic distance), and each
seed only takes cells within an elevation band around its own (snapped) height.

"Flat" = local relief (max - min elevation within a 3.6 km window) below a threshold.
Sea (outside the Natural Earth land polygon) is never flat; lakes count as flat (holes get filled).

Writes outlines_<level>.geojson and stats.json in this folder. Run:
  uv run --project M:/claud_projects/geography --with scipy --with scikit-image python grow.py
"""
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
import rasterio.features
from scipy import ndimage as ndi
from shapely.geometry import Point, shape
from shapely.ops import unary_union
from skimage.graph import MCP_Geometric

HERE = Path(__file__).parent
GEO = Path("M:/claud_projects/geography")
LAND = GEO / "data/raw/natural_earth/ne_10m_land/ne_10m_land.shp"

# name, Wikidata, type, GeoNames lon/lat. First seven are the test set; the rest are neighbours that
# compete for land so the test features cannot swallow them.
SEEDS = [
    ("Saïss", "Q3391008", "plain", -5.03707, 34.01784),
    ("Gharb", "Q21657008", "plain", -6.08, 34.5),
    ("Haouz", "Q19544737", "plain", -8.0, 31.5),
    ("Tadla", "Q6137950", "plain", -6.33, 32.5),
    ("Mitidja", "Q3317118", "plain", 3.0, 36.6),
    ("Hodna", "Q23809933", "plain", 4.55077, 35.63852),
    ("Chelif", "Q23818042", "plain", 0.78986, 35.94355),
    ("Sersou", "Q23790474", "plateau", 2.0, 35.5),
    ("Meseta Marocaine", "Q18398351", "plateau", -7.5, 32.5),
    ("Triffa", "Q3539122", "plain", -2.33, 34.98),
    ("Angad", "Q27529603", "plain", -1.83, 34.71),
    ("Bel Abbès", "Q23822485", "plain", -0.64096, 35.16137),
    ("Ghriss", "Q3390967", "plain", 0.05078, 35.31081),
    ("Abda", "Q27532296", "plain", -9.08, 32.16),
]
TEST = {"Saïss", "Gharb", "Haouz", "Tadla", "Mitidja", "Hodna", "Chelif", "Sersou", "Meseta Marocaine"}

WINDOW = 9  # cells (9 x 400 m = 3.6 km) for local relief
# (local relief threshold m, elevation band +- m) per type and level
LEVELS = {
    "loose":  {"plain": (90, 300), "plateau": (90, 400)},
    "middle": {"plain": (60, 200), "plateau": (60, 300)},
    "strict": {"plain": (35, 120), "plateau": (35, 200)},
}
CLOSE_CELLS = 3      # close gaps (river cuts, towns) up to ~2.4 km
MIN_PART_KM2 = 20


def main():
    with rasterio.open(HERE / "dem_laea.tif") as src:
        z = src.read(1)
        tr, crs = src.transform, src.crs
    cell_km2 = (tr.a / 1000) ** 2
    land = gpd.read_file(LAND).to_crs(crs)
    land_mask = rasterio.features.rasterize(((g, 1) for g in land.geometry), out_shape=z.shape,
                                            transform=tr, dtype="uint8").astype(bool)
    valid = land_mask & (z > -1000)
    zz = np.where(valid, z, np.nan)
    hi = ndi.maximum_filter(np.where(valid, z, -1e4), size=WINDOW)
    lo = ndi.minimum_filter(np.where(valid, z, 1e4), size=WINDOW)
    relief = np.where(valid, hi - lo, 1e4)

    seeds = gpd.GeoDataFrame(
        [{"name": n, "qid": q, "type": t} for n, q, t, _, _ in SEEDS],
        geometry=[Point(x, y) for *_, x, y in SEEDS], crs="EPSG:4326").to_crs(crs)
    inv = ~tr

    def snap(level):
        """Nearest cell that is flat at this level (per seed type): (row, col, moved km, height m)."""
        out = {}
        for t in {"plain", "plateau"}:
            flat = relief <= LEVELS[level][t][0]
            dist, (ri, ci) = ndi.distance_transform_edt(~flat, return_indices=True)
            for s in seeds[seeds["type"] == t].itertuples():
                c, r = (int(v) for v in inv * (s.geometry.x, s.geometry.y))
                out[s.name] = (ri[r, c], ci[r, c], float(dist[r, c] * tr.a / 1000), float(z[ri[r, c], ci[r, c]]))
        return out

    stats = {s.name: {"qid": s.qid, "type": s.type} for s in seeds.itertuples()}
    for level, params in LEVELS.items():
        snapped = snap(level)
        for n, v in snapped.items():
            stats[n][f"snap_{level}_km"] = round(v[2], 1)
            stats[n][f"seed_height_{level}_m"] = round(v[3])
        best = np.full(z.shape, np.inf)
        owner = np.full(z.shape, -1, dtype=int)
        for i, s in enumerate(seeds.itertuples()):
            thr, band = params[s.type]
            r0, c0, _, h0 = snapped[s.name]
            allowed = (relief <= thr) & (np.abs(zz - h0) <= band)
            cost = np.where(allowed, 1.0, np.inf)
            mcp = MCP_Geometric(cost)
            d, _ = mcp.find_costs([(r0, c0)])
            take = np.isfinite(d) & (d < best)
            best[take] = d[take]
            owner[take] = i
        feats = []
        for i, s in enumerate(seeds.itertuples()):
            m = owner == i
            m = ndi.binary_closing(m, structure=np.ones((3, 3)), iterations=CLOSE_CELLS) | m
            m = ndi.binary_fill_holes(m)
            lab, n = ndi.label(m)
            r0, c0, *_ = snapped[s.name]
            if n == 0 or lab[r0, c0] == 0:
                continue
            m = lab == lab[r0, c0]  # only the part connected to the seed
            area = m.sum() * cell_km2
            geom = unary_union([shape(g) for g, v in rasterio.features.shapes(
                m.astype("uint8"), mask=m, transform=tr) if v == 1])
            geom = geom.buffer(600).buffer(-600).simplify(400)
            feats.append({"name": s.name, "qid": s.qid, "type": s.type, "level": level,
                          "area_km2": round(area), "geometry": geom})
            stats[s.name][f"area_{level}_km2"] = round(area)
        gdf = gpd.GeoDataFrame(feats, crs=crs)
        gdf.to_crs("EPSG:4326").to_file(HERE / f"outlines_{level}.geojson", driver="GeoJSON")

    # Overlap with GMBA mountain outlines (middle level), in km2 and % of the grown outline.
    mtn = gpd.read_file(GEO / "data/out/atlas/mountains.geojson").to_crs(crs)
    mtn_u = unary_union(mtn[mtn.geometry.notna()].geometry)
    mid = gpd.read_file(HERE / "outlines_middle.geojson").to_crs(crs)
    for f in mid.itertuples():
        ov = f.geometry.intersection(mtn_u).area / 1e6
        stats[f.name]["mountain_overlap_km2"] = round(ov)
        stats[f.name]["mountain_overlap_pct"] = round(100 * ov / max(f.geometry.area / 1e6, 1))
    for n, s in stats.items():
        a = [s.get(f"area_{l}_km2") for l in LEVELS]
        if all(a) and a[2] > 0:
            s["loose_to_strict"] = round(a[0] / a[2], 2)
            s["stable"] = a[0] / a[2] <= 2.0
        s["test"] = n in TEST
    (HERE / "stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")
    for n, s in stats.items():
        print(n, s)


if __name__ == "__main__":
    main()
