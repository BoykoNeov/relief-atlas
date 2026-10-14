"""Check images for gap-filled rivers (ADR 0006, rule 4): every trace in river_gapfill.yaml, checked
or not, drawn on the Natural Earth II relief with the points it is checked against.

One PNG per river, plus one overview of all of them. Drawn on each image:
  thick red      the traced line as the app draws it (simplified)
  thin black     the full HydroRIVERS path it came from
  blue           Natural Earth rivers
  green triangle Wikidata's source point; purple square Wikidata's mouth point;
  grey cross     a source point the entry does not use (`source_not_used`)

Called by `python -m pipeline.features.rivers <region> --preview DIR`.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import shapely
import rasterio.transform
from PIL import Image, ImageDraw, ImageFont

from pipeline.features import rivers as rv
from pipeline.raster.basemap import load_recipe, read_source

SOURCE, MOUTH = "Q7376362", "Q1233637"  # Wikidata "applies to part": river source, river mouth
TARGET_PX = 1000
PAD_DEG = 0.3


def typeface(size: int):
    """Arial where it exists (it has accents: Drâa, Dadès); Pillow's own font otherwise."""
    try:
        return ImageFont.truetype("arial.ttf", size)
    except OSError:
        return ImageFont.load_default(size=size)


def points(item: dict, part: str) -> list:
    return [c["coord"] for c in item.get("coords", []) if c["part"] == part]


def render(region: dict, out_dir: Path) -> list[Path]:
    cfg = region["rivers"]
    src = rv.manifest()
    net = rv.Network(rv.read_hydrorivers([src[s] for s in rv.hydrorivers_ids(cfg)], region["bbox"]))
    items = {it["qid"]: it for it in rv.read_wikidata(src[cfg["wikidata"]])["items"]}
    ne = rv.read_natural_earth([src[i] for i in rv.natural_earth_ids(cfg)], region["bbox"])
    relief, transform = read_source(region, load_recipe(region))
    # An extent across the 180th meridian (Asia, North America) is one raster window starting at its
    # western edge: western longitudes are drawn 360 degrees on, so they land in the window and a line
    # crossing the meridian stays in one piece.
    west, _, east, _ = region["bbox"]
    if west > east:
        def onward(geom):
            return shapely.transform(geom, lambda xy: np.column_stack([np.where(xy[:, 0] < 0, xy[:, 0] + 360, xy[:, 0]), xy[:, 1]]))
        ne = ne.assign(geometry=[onward(g) for g in ne.geometry])
        items = {q: {**it, "coords": [{**c, "coord": [c["coord"][0] + 360 * (c["coord"][0] < 0), c["coord"][1]]}
                                      for c in it.get("coords", [])]} for q, it in items.items()}
    else:
        def onward(geom):
            return geom

    traces = []
    # The region's own entries, as the build takes them: a mouth segment read here may still be another
    # map's river (North America's extent takes in the Guianas, whose basins it cuts off).
    for e in rv.mouths_on_land([e for e in rv.read_gapfill() if e["mouth"] in net.upland], net.segs.geometry, region):
        path = rv.trace(e, net)
        full = net.line(path)
        if west > east:
            full = onward(full)
            if e.get("source_not_used"):
                e = {**e, "source_not_used": [e["source_not_used"][0] + 360 * (e["source_not_used"][0] < 0), e["source_not_used"][1]]}
        traces.append({
            "entry": e, "full": full, "drawn": full.simplify(rv.SIMPLIFY_DEG, preserve_topology=True),
            "segments": len(path), "item": items.get(e["wikidata"], {}),
        })

    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for t in traces:
        w, s, e, n = t["full"].bounds
        img = draw(relief, transform, (w - PAD_DEG, s - PAD_DEG, e + PAD_DEG, n + PAD_DEG), ne, traces, focus=t)
        p = out_dir / f"{region['id']}_river_{t['entry']['wikidata']}.png"
        img.save(p)
        written.append(p)
    w = min(t["full"].bounds[0] for t in traces)
    s = min(t["full"].bounds[1] for t in traces)
    e = max(t["full"].bounds[2] for t in traces)
    n = max(t["full"].bounds[3] for t in traces)
    img = draw(relief, transform, (w - 1, s - 0.5, e + 1, n + 0.5), ne, traces, focus=None, width=2200)
    p = out_dir / f"{region['id']}_rivers_overview.png"
    img.save(p)
    return [p, *written]


def draw(relief, transform, box, ne, traces, focus, width=TARGET_PX) -> Image.Image:
    w, s, e, n = box
    row0, col0 = rasterio.transform.rowcol(transform, w, n)
    row1, col1 = rasterio.transform.rowcol(transform, e, s)
    row0, col0 = max(row0, 0), max(col0, 0)
    crop = relief[:, row0:row1, col0:col1]
    base = Image.fromarray(np.moveaxis(crop, 0, -1)).convert("RGB")
    # Lighten so the lines stand out; keep plate carree, stretch x by cos(lat) so shapes look right.
    base = Image.blend(base, Image.new("RGB", base.size, (255, 255, 255)), 0.35)
    aspect = np.cos(np.radians((s + n) / 2))
    scale = width / (base.width * aspect)
    size = (width, max(1, round(base.height * scale)))
    img = base.resize(size, Image.Resampling.BICUBIC)
    g = ImageDraw.Draw(img)
    x0, y0 = transform * (col0, row0)
    px_deg = transform.a

    def xy(lon, lat):
        return ((lon - x0) / px_deg * scale * aspect, (y0 - lat) / px_deg * scale)

    def line(geom, colour, lw):
        for part in getattr(geom, "geoms", [geom]):
            g.line([xy(*c) for c in part.coords], fill=colour, width=lw, joint="curve")

    font = typeface(22 if focus else 18)
    for geom in ne.geometry:
        line(geom, (63, 132, 176), 3)
    for t in traces:
        if t is not focus:
            line(t["drawn"], (214, 80, 60) if focus is None else (230, 150, 140), 4 if focus is None else 2)
    if focus:
        line(focus["full"], (20, 20, 20), 1)
        line(focus["drawn"], (214, 39, 40), 4)
        line(focus["full"], (20, 20, 20), 1)
    for t in [focus] if focus else traces:
        it, entry = t["item"], t["entry"]
        for lon, lat in points(it, SOURCE):
            x, y = xy(lon, lat)
            g.polygon([(x, y - 11), (x + 10, y + 7), (x - 10, y + 7)], fill=(30, 150, 60), outline="white")
        for lon, lat in points(it, MOUTH):
            x, y = xy(lon, lat)
            g.rectangle([x - 8, y - 8, x + 8, y + 8], fill=(120, 60, 160), outline="white")
        if entry.get("source_not_used"):
            x, y = xy(*entry["source_not_used"])
            g.line([(x - 10, y - 10), (x + 10, y + 10)], fill=(90, 90, 90), width=4)
            g.line([(x - 10, y + 10), (x + 10, y - 10)], fill=(90, 90, 90), width=4)
        mid = t["drawn"].interpolate(0.5, normalized=True)
        g.text(xy(mid.x, mid.y), entry["name"], fill=(20, 20, 20), font=font, stroke_width=3, stroke_fill="white")
    if focus:
        it, entry = focus["item"], focus["entry"]
        stated = ", ".join(f"{v:.0f}" for v in it.get("length_km", [])) or "none"
        how = "downstream from the source point" if entry.get("source") else "larger branch upstream from the mouth"
        text = (f"{entry['name']} ({entry['wikidata']}): traced {rv.length_km(focus['full']):.0f} km, drawn "
                f"{rv.length_km(focus['drawn']):.0f} km, Wikidata {stated} km. {focus['segments']} segments, {how}.")
        g.rectangle([0, 0, img.width, 34], fill=(255, 255, 255))
        g.text((10, 6), text, fill=(20, 20, 20), font=typeface(20))
    return img
