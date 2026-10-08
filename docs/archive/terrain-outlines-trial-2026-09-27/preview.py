"""Trial previews: grown outlines at three strictness levels over the NE II relief.

  orange dashed-ish thin  loose     blue thick  middle     purple thin  strict
  dark brown thin         GMBA mountain outlines (top level drawn in the app)
  black dot               seed after snapping (middle), white ring = original GeoNames point
One overview per country block plus one image per test feature.
"""
import json
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio.transform
from PIL import Image, ImageDraw, ImageFont

GEO = Path("M:/claud_projects/geography")
sys.path.insert(0, str(GEO))
from pipeline.config import load_region  # noqa: E402
from pipeline.raster.basemap import load_recipe, read_source  # noqa: E402

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from grow import SEEDS, TEST  # noqa: E402

COL = {"loose": (230, 120, 20), "middle": (25, 80, 160), "strict": (150, 40, 150)}
LW = {"loose": 2, "middle": 4, "strict": 2}


def font(n):
    try:
        return ImageFont.truetype("arial.ttf", n)
    except OSError:
        return ImageFont.load_default(size=n)


def main():
    region = load_region("atlas")
    relief, transform = read_source(region, load_recipe(region))
    outl = {lv: gpd.read_file(HERE / f"outlines_{lv}.geojson") for lv in COL}
    mtn = gpd.read_file(GEO / "data/out/atlas/mountains.geojson")
    stats = json.loads((HERE / "stats.json").read_text(encoding="utf-8"))
    boxes = {"overview_morocco": (-10.2, 30.6, -1.0, 35.9), "overview_algeria": (-1.5, 34.0, 6.5, 37.2)}
    for n, _, _, x, y in SEEDS:
        if n in TEST:
            g = outl["middle"][outl["middle"].name == n]
            if len(g):
                w, s, e, nn = g.total_bounds
            else:
                w, s, e, nn = x - 0.5, y - 0.5, x + 0.5, y + 0.5
            pad = max(0.35, 0.15 * max(e - w, nn - s))
            boxes[n] = (w - pad, s - pad, e + pad, nn + pad)
    for key, box in boxes.items():
        img = draw(relief, transform, box, outl, mtn, stats, focus=None if key.startswith("overview") else key)
        img.save(HERE / f"preview_{key.replace(' ', '_')}.png")
        print("wrote", HERE / f"preview_{key.replace(' ', '_')}.png")


def draw(relief, transform, box, outl, mtn, stats, focus, width=1400):
    w, s, e, n = box
    row0, col0 = rasterio.transform.rowcol(transform, w, n)
    row1, col1 = rasterio.transform.rowcol(transform, e, s)
    row0, col0 = max(row0, 0), max(col0, 0)
    crop = relief[:, row0:row1, col0:col1]
    base = Image.fromarray(np.moveaxis(crop, 0, -1)).convert("RGB")
    base = Image.blend(base, Image.new("RGB", base.size, (255, 255, 255)), 0.3)
    aspect = np.cos(np.radians((s + n) / 2))
    scale = width / (base.width * aspect)
    img = base.resize((width, max(1, round(base.height * scale))), Image.Resampling.BICUBIC)
    g = ImageDraw.Draw(img)
    x0, y0 = transform * (col0, row0)
    px = transform.a

    def xy(lon, lat):
        return ((lon - x0) / px * scale * aspect, (y0 - lat) / px * scale)

    def ring(coords, colour, lw):
        g.line([xy(*c) for c in coords], fill=colour, width=lw, joint="curve")

    def poly(geom, colour, lw):
        for p in getattr(geom, "geoms", [geom]):
            ring(p.exterior.coords, colour, lw)

    top = mtn[mtn.geometry.notna()]
    for geom in top.geometry:
        poly(geom, (110, 80, 50), 1)
    for lv in ("loose", "strict", "middle"):
        for f in outl[lv].itertuples():
            if focus and f.name != focus and lv != "middle":
                continue
            poly(f.geometry, COL[lv] if (not focus or f.name == focus) else (140, 160, 190), LW[lv])
    fnt = font(20)
    for nm, _, _, x, y in SEEDS:
        X, Y = xy(x, y)
        g.ellipse([X - 7, Y - 7, X + 7, Y + 7], outline="white", width=3)
        g.ellipse([X - 4, Y - 4, X + 4, Y + 4], fill="black")
        g.text((X + 9, Y - 10), nm, fill=(20, 20, 20), font=fnt, stroke_width=3, stroke_fill="white")
    head = "loose (orange)  middle (blue)  strict (purple)  mountains (brown)"
    if focus:
        st = stats[focus]
        head = (f"{focus}: loose {st.get('area_loose_km2', 0)} / middle {st.get('area_middle_km2', 0)} / "
                f"strict {st.get('area_strict_km2', 0)} km2, seed moved {st.get('snap_middle_km')} km (middle). ") + head
    g.rectangle([0, 0, img.width, 32], fill="white")
    g.text((8, 5), head, fill=(20, 20, 20), font=font(19))
    # scale bar 50 km
    km_deg = 50 / (111.32 * aspect)
    X0, Y0 = 20, img.height - 25
    X1 = X0 + km_deg / px * scale * aspect
    g.line([(X0, Y0), (X1, Y0)], fill="black", width=4)
    g.text((X0, Y0 - 24), "50 km", fill="black", font=fnt, stroke_width=2, stroke_fill="white")
    return img


if __name__ == "__main__":
    main()
