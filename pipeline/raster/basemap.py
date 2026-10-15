"""Natural-colour relief basemap for a region, as raster PMTiles in Web Mercator.

Steps (recipe and parameters in basemap.yaml):
  1. Read the region window of Natural Earth II (no water) via /vsicurl/; cached in data/interim.
  2. Replace the source's near-white sea by nearby land colour, so resampling cannot pull
     white into coastal land.
  3. Grade the colours once for the whole window.
  4. Per zoom: warp to one Web Mercator mosaic covering all the zoom's tiles, paint ocean, lakes
     and the coast hairline from Natural Earth vector land (masks supersampled), cut into tiles.
  5. Write data/out/<region>/basemap.pmtiles (WebP, 512 px images on the 256 px grid).
Pixels outside the region bbox are transparent. Neighbouring-land greying is done at runtime. For a
region with focus land the relief fades out toward the bbox's outer edges (`edge_fade_km`), so where an
edge crosses neighbouring land the relief melts into the app's flat pale land instead of stopping at a
straight line; the focus land itself never fades (ADR 0014, stage 9).

An extent crossing the 180th meridian (west > east, Asia) is read as one strip, both source windows
side by side, so the colours are graded once with no seam; each side of the meridian is then
rendered as its own set of tiles (they share no tile).

Usage:
    uv run python -m pipeline.raster.basemap atlas [--preview W:/temp/claude/geography]
"""

from __future__ import annotations

import argparse
import io
import json
import math
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
import yaml
from affine import Affine
from PIL import Image
from pmtiles.tile import Compression, TileType, zxy_to_tileid
from pmtiles.writer import Writer
from rasterio.enums import Resampling
from rasterio.features import rasterize
from rasterio.fill import fillnodata
from rasterio.warp import reproject
from rasterio.windows import from_bounds

from pipeline.config import INTERIM, MERCATOR_MAX_LAT, OUT, RAW, bbox_parts, load_region
from pipeline.features.focus import focus as focus_land

RECIPE = Path(__file__).with_name("basemap.yaml")
MANIFEST = Path(__file__).resolve().parents[1] / "sources" / "manifest.yaml"
HALF_WORLD = 20037508.342789244  # Web Mercator half-extent, metres
LUMA = np.array([0.299, 0.587, 0.114], dtype=np.float32)
NE = RAW / "natural_earth"
LAND = [NE / "ne_10m_land" / "ne_10m_land.shp", NE / "ne_10m_minor_islands" / "ne_10m_minor_islands.shp"]
LAKES = NE / "ne_10m_lakes" / "ne_10m_lakes.shp"
# A zoom is drawn in strips of whole tile columns, each at most this many pixels with its margins: all of
# North America's zoom 6 at once is 512 million pixels, over 30 GB of working arrays (ADR 0014). Each strip
# is drawn with a one-tile margin on both sides, then cut back, so the coast blur sees the same neighbours
# as in one piece and every tile comes out the same (render_zoom).
STRIP_PX = 40_000_000
MARGIN_TILES = 1


# ---------------------------------------------------------------- config

def load_recipe(region: dict) -> dict:
    with RECIPE.open(encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    cfg.update(region.get("basemap", {}))
    return cfg


def hex_rgb(h: str) -> np.ndarray:
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], dtype=np.float32)


def padded_bounds(region: dict, cfg: dict) -> tuple[float, float, float, float]:
    w, s, e, n = region["bbox"]
    p = cfg["source_pad_deg"]
    w, s, e, n = (w - p, s - p, e + p, n + p)
    # Antarctica's extent takes every longitude and reaches the pole: no source beyond them (ADR 0016).
    if region["bbox"][0] == -180 and region["bbox"][2] == 180:
        w, e = -180.0, 180.0
    return (w, max(s, -90.0), e, min(n, 90.0))


def tiled(part):
    """A (west, south, east, north) box cut to the latitudes Web Mercator tiles reach."""
    w, s, e, n = part
    return (w, max(s, -MERCATOR_MAX_LAT), e, min(n, MERCATOR_MAX_LAT))


# ---------------------------------------------------------------- source

def shp_path(source: str) -> Path:
    """The shapefile of a downloaded Natural Earth layer (a manifest ID)."""
    with MANIFEST.open(encoding="utf-8") as f:
        z = RAW / yaml.safe_load(f)["sources"][source]["path"]
    return z.with_suffix("") / (z.stem + ".shp")


def source_url(cfg: dict) -> str:
    with MANIFEST.open(encoding="utf-8") as f:
        return yaml.safe_load(f)["sources"][cfg["source"]]["url"]


def read_source(region: dict, cfg: dict) -> tuple[np.ndarray, Affine]:
    """(3, h, w) uint8 window of the source raster in EPSG:4326, and its transform. Cached."""
    bounds = padded_bounds(region, cfg)
    url = source_url(cfg)
    cache = INTERIM / region["id"] / f"{cfg['source']}.tif"
    key = json.dumps({"url": url, "bounds": bounds})
    if cache.exists():
        with rasterio.open(cache) as c:
            if c.tags().get("window") == key:
                return c.read(), c.transform
    env = {"CPL_VSIL_CURL_CHUNK_SIZE": str(10 << 20), "GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR"}

    def window(s, b):
        win = from_bounds(*b, s.transform).round_offsets().round_lengths()
        return s.read(window=win), s.window_transform(win)

    with rasterio.Env(**env), rasterio.open("/vsicurl/" + url) as s:
        w, so, e, n = bounds
        if w <= e:
            data, transform = window(s, bounds)
        else:  # across the 180th meridian: the eastern window continues the western one
            west, transform = window(s, (w, so, 180.0, n))
            east, _ = window(s, (-180.0, so, e, n))
            data = np.concatenate([west, east], axis=2)
    cache.parent.mkdir(parents=True, exist_ok=True)
    profile = dict(driver="GTiff", width=data.shape[2], height=data.shape[1], count=3, dtype="uint8",
                   crs="EPSG:4326", transform=transform, compress="deflate")
    with rasterio.open(cache, "w", **profile) as c:
        c.write(data)
        c.update_tags(window=key)
    return data, transform


def fill_sea(src: np.ndarray, cfg: dict, white_land: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Replace sea (near-white) pixels by nearby land colour. Returns (filled float32, land mask).
    `white_land`: pixels that are land however white (Antarctica's ice, `white_is_land`)."""
    land = ~(src >= cfg["source_sea_min"]).all(axis=0)
    if white_land is not None:
        land |= white_land
    # Drop the mixed pixels on the raster's own coastline too (one-pixel erosion).
    p = np.pad(land, 1, constant_values=False)
    h, w = land.shape
    for dy in (0, 1, 2):
        for dx in (0, 1, 2):
            land = land & p[dy:dy + h, dx:dx + w]
    out = np.stack([
        fillnodata(band.astype(np.float32), mask=land.astype(np.uint8),
                   max_search_distance=cfg["fill_search_px"], smoothing_iterations=0)
        for band in src
    ])
    return out, land


# ---------------------------------------------------------------- colour grading

def luminance(rgb: np.ndarray) -> np.ndarray:
    """rgb is (3, h, w)."""
    return np.tensordot(LUMA, rgb, axes=1)


def saturate(rgb: np.ndarray, f: float) -> np.ndarray:
    grey = luminance(rgb)
    return np.clip(grey + f * (rgb - grey), 0, 255)


def contrast(rgb: np.ndarray, f: float, pivot: float) -> np.ndarray:
    return np.clip(pivot + f * (rgb - pivot), 0, 255)


def olive(rgb: np.ndarray, p: dict) -> np.ndarray:
    r, g = rgb[0], rgb[1]
    if p["ramp"] > 0:
        w = p["weight"] * np.clip((g - r) / p["ramp"], 0, 1)
    else:
        w = p["weight"] * (g > r)
    mul = np.array(p["multiply"], dtype=np.float32)[:, None, None]
    add = np.array(p["add"], dtype=np.float32)[:, None, None]
    return np.clip(rgb + w * (rgb * mul + add - rgb), 0, 255)


def warm_desert(rgb: np.ndarray, p: dict) -> np.ndarray:
    lo = p["from_luminance"]
    w = p["max_weight"] * np.clip((luminance(rgb) - lo) / (255 - lo), 0, 1)
    return rgb + w * (hex_rgb(p["colour"])[:, None, None] - rgb)


def grade(rgb: np.ndarray, land: np.ndarray, cfg: dict) -> tuple[np.ndarray, float]:
    """Grade the whole window once. The contrast pivot is the mean land luminance after
    saturation (what PIL's Contrast would use on a land-only image). Returns (graded, pivot)."""
    rgb = saturate(rgb.astype(np.float32), cfg["saturation"])
    pivot = float(luminance(rgb)[land].mean())
    rgb = contrast(rgb, cfg["contrast"], pivot)
    rgb = olive(rgb, cfg["olive"])
    rgb = warm_desert(rgb, cfg["desert"])
    return rgb.astype(np.float32), pivot


def even_polar_cap(rgb: np.ndarray, transform: Affine, from_lat: float) -> np.ndarray:
    """The relief faded (smoothstep) to one even colour, the mean of the band, from `from_lat` to the tiles'
    edge at 85.05 S. On the globe MapLibre stretches the tiles' last row over the polar cap, and every pixel
    of a varied row became a streak to the pole (Antarctica, ADR 0016). Rows beyond the edge take the colour
    too."""
    lat = transform.f + (np.arange(rgb.shape[1]) + 0.5) * transform.e
    band = (lat <= from_lat) & (lat >= -MERCATOR_MAX_LAT)
    if not band.any():
        return rgb
    even = rgb[:, band, :].reshape(3, -1).mean(axis=1)[:, None, None]
    t = np.clip((from_lat - lat) / (from_lat + MERCATOR_MAX_LAT), 0, 1)
    w = (t * t * (3 - 2 * t)).astype(np.float32)[None, :, None]
    return rgb * (1 - w) + even * w


# ---------------------------------------------------------------- tiles and masks

def lonlat_to_tile(lon: float, lat: float, z: int) -> tuple[float, float]:
    n = 2 ** z
    x = (lon + 180.0) / 360.0 * n
    y = (1.0 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2.0 * n
    return x, y


def tile_range(bbox, z: int) -> tuple[int, int, int, int]:
    """(x0, y0, x1, y1) inclusive XYZ tiles covering bbox; y counts from the north."""
    w, s, e, n = bbox
    x0, y0 = lonlat_to_tile(w, n, z)
    x1, y1 = lonlat_to_tile(e, s, z)
    # At the world's edge (Antarctica's 85.05 S) rounding can reach a row past the last one.
    return int(x0), max(0, int(y0)), int(math.ceil(x1) - 1), min(2 ** z - 1, int(math.ceil(y1) - 1))


def mosaic_grid(bbox, z: int, tile_px: int):
    x0, y0, x1, y1 = tile_range(bbox, z)
    size = 2 * HALF_WORLD / 2 ** z
    transform = Affine(size / tile_px, 0, -HALF_WORLD + x0 * size, 0, -size / tile_px, HALF_WORLD - y0 * size)
    return (x0, y0, x1, y1), transform, ((y1 - y0 + 1) * tile_px, (x1 - x0 + 1) * tile_px)


def read_polygons(paths, bounds) -> gpd.GeoSeries:
    """Polygons from Natural Earth layers, clipped to bounds (EPSG:4326), in Web Mercator."""
    parts = [gpd.read_file(p, bbox=bounds).geometry for p in paths]
    geoms = gpd.GeoSeries(pd.concat(parts, ignore_index=True), crs="EPSG:4326")
    geoms = geoms.clip_by_rect(*bounds)
    return geoms[~geoms.is_empty].to_crs("EPSG:3857")


def coverage(geoms: gpd.GeoSeries, transform: Affine, shape, ss: int) -> np.ndarray:
    """Fraction of each pixel covered by geoms, from an ss x ss supersampled rasterization."""
    h, w = shape
    if len(geoms) == 0:
        return np.zeros(shape, dtype=np.float32)
    fine = rasterize(((g, 1) for g in geoms), out_shape=(h * ss, w * ss),
                     transform=transform @ Affine.scale(1 / ss), fill=0, dtype="uint8")
    return fine.reshape(h, ss, w, ss).mean(axis=(1, 3), dtype=np.float32)


def blur(a: np.ndarray, sigma: float) -> np.ndarray:
    r = max(1, math.ceil(3 * sigma))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    for axis in (0, 1):
        p = np.pad(a, [(r, r) if i == axis else (0, 0) for i in (0, 1)], mode="edge")
        n = a.shape[axis]
        a = sum(k[i] * np.take(p, range(i, i + n), axis=axis) for i in range(2 * r + 1))
    return a


def bbox_alpha(bbox, transform: Affine, shape) -> np.ndarray:
    w, s, e, n = bbox
    to_merc = lambda lon, lat: (math.radians(lon) * 6378137.0,
                                math.asinh(math.tan(math.radians(lat))) * 6378137.0)
    (mw, mn), (me, ms) = to_merc(w, n), to_merc(e, s)
    inv = ~transform
    c0, r0 = inv @ (mw, mn)
    c1, r1 = inv @ (me, ms)
    alpha = np.zeros(shape, dtype=np.uint8)
    alpha[max(0, round(r0)):max(0, round(r1)), max(0, round(c0)):max(0, round(c1))] = 255
    return alpha


KM_PER_DEG = 111.32
EARTH_R = 6378137.0


def edge_fade(bbox, sides, fade_km: float, focus_f: np.ndarray, transform: Affine, shape) -> np.ndarray:
    """Weight (float32, 0 to 1) that rises from 0 at the bbox's outer edges to 1 at `fade_km` inside,
    measured on the ground (east and west distances shrink by cos(latitude)), with a smoothstep so no
    line shows where the ramp begins. `sides` (west, south, east, north) says which edges are outer ones:
    the 180th meridian between the two parts of an extent crossing it is a seam and does not fade. Focus
    land (`focus_f`, its pixel coverage) keeps weight 1. Outside the bbox the weight is 0."""
    w, s, e, n = bbox
    h, wd = shape
    xs = transform.c + (np.arange(wd) + 0.5) * transform.a
    ys = transform.f + (np.arange(h) + 0.5) * transform.e
    lon = np.degrees(xs / EARTH_R)[None, :]
    lat = np.degrees(np.arctan(np.sinh(ys / EARTH_R)))[:, None]
    inside = (lon >= w) & (lon <= e) & (lat >= s) & (lat <= n)
    d = np.full(shape, np.inf, dtype=np.float32)
    coslat = np.cos(np.radians(lat))
    if sides[0]:
        d = np.minimum(d, (lon - w) * KM_PER_DEG * coslat)
    if sides[2]:
        d = np.minimum(d, (e - lon) * KM_PER_DEG * coslat)
    if sides[1]:
        d = np.minimum(d, (lat - s) * KM_PER_DEG)
    if sides[3]:
        d = np.minimum(d, (n - lat) * KM_PER_DEG)
    t = np.clip(d / fade_km, 0, 1)
    a = np.maximum(t * t * (3 - 2 * t), focus_f)
    return np.where(inside, a, 0).astype(np.float32)


def render_zoom(z: int, graded, src_transform, land, lakes, bbox, cfg, strip_px: int | None = None, fade=None):
    """Zoom z in strips: yields (tile range, RGBA uint8 mosaic (h, w, 4) of that range).

    The relief is warped for the whole zoom at once (3 float32 bands): GDAL scales its filter from the
    source window it reads, so a strip warped on its own differs slightly where the raster is shrunk
    (zoom 5). Only the masks and blending, pixel by pixel but many times larger, go strip by strip."""
    tiles, transform, shape = mosaic_grid(bbox, z, cfg["tile_px"])
    src_px = abs(src_transform.a)
    dst_px = 360.0 / (cfg["tile_px"] * 2 ** z)
    # Averaging when shrinking a lot avoids sparkle; cubic otherwise.
    resampling = Resampling.average if dst_px > 1.5 * src_px else Resampling.cubic
    rgb = np.zeros((3, *shape), dtype=np.float32)
    reproject(graded, rgb, src_transform=src_transform, src_crs="EPSG:4326",
              dst_transform=transform, dst_crs="EPSG:3857", resampling=resampling)
    np.clip(rgb, 0, 255, out=rgb)

    x0, y0, x1, y1 = tiles
    t = cfg["tile_px"]
    per = max(1, (strip_px or STRIP_PX) // (shape[0] * t) - 2 * MARGIN_TILES)
    for c0 in range(x0, x1 + 1, per):
        c1 = min(x1, c0 + per - 1)
        m0, m1 = max(x0, c0 - MARGIN_TILES), min(x1, c1 + MARGIN_TILES)
        cols = slice((m0 - x0) * t, (m1 - x0 + 1) * t)
        rgba = blend(rgb[:, :, cols], land, lakes, bbox, cfg,
                     transform @ Affine.translation((m0 - x0) * t, 0), (shape[0], (m1 - m0 + 1) * t), fade)
        yield (c0, y0, c1, y1), rgba[:, (c0 - m0) * t:(c1 - m0 + 1) * t]


def blend(rgb, land, lakes, bbox, cfg, transform: Affine, shape, fade=None):
    """RGBA uint8 mosaic (h, w, 4): the warped relief `rgb` on land, sea, lakes and the coast hairline,
    over the grid cells `transform` and `shape` cover. `fade`: (outer sides, focus land in Web Mercator)
    for a region whose relief fades out at its edges (edge_fade), else None."""
    ss = cfg["supersample"]
    land_f = coverage(land, transform, shape, ss)
    lake_f = coverage(lakes, transform, shape, ss)
    out = hex_rgb(cfg["ocean"])[:, None, None] * (1 - land_f) + rgb * land_f
    out = out * (1 - lake_f) + hex_rgb(cfg["lake"])[:, None, None] * lake_f
    b = blur(land_f, cfg["coast"]["blur_px"])
    edge = cfg["coast"]["opacity"] * np.clip(4 * b * (1 - b), 0, 1)
    if fade is None:
        alpha = bbox_alpha(bbox, transform, shape)
    else:
        # Only land (with its lakes and coast line) fades: the sea is drawn in the app's own sea colour,
        # so it stays opaque; a sea of half-transparent pixels showed the WebP encoder's banding.
        sides, focus_geoms = fade
        weight = edge_fade(bbox, sides, cfg["edge_fade_km"], coverage(focus_geoms, transform, shape, ss),
                           transform, shape)
        edge = edge * weight
        # Lakes fade with the land: the Caspian is a hole in Natural Earth's land layer.
        ground = blur(np.clip(land_f + lake_f, 0, 1), cfg["coast"]["blur_px"])
        inside = bbox_alpha(bbox, transform, shape) > 0
        alpha = np.where(inside, np.round(255 * (1 - ground * (1 - weight))), 0).astype(np.uint8)
    out = out * (1 - edge) + hex_rgb(cfg["coast"]["colour"])[:, None, None] * edge
    return np.dstack([np.round(out).astype(np.uint8).transpose(1, 2, 0), alpha])


def encode(tile: np.ndarray, quality: int) -> bytes:
    buf = io.BytesIO()
    img = Image.fromarray(tile, "RGBA")
    if tile[..., 3].min() == 255:
        img = img.convert("RGB")
    img.save(buf, "WEBP", quality=quality, method=6)
    return buf.getvalue()


def cut(rgba: np.ndarray, tiles, z: int, cfg: dict):
    x0, y0, x1, y1 = tiles
    t = cfg["tile_px"]
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            tile = rgba[(y - y0) * t:(y - y0 + 1) * t, (x - x0) * t:(x - x0 + 1) * t]
            if tile[..., 3].max() > 0:
                yield zxy_to_tileid(z, x, y), encode(tile, cfg["webp_quality"])


# ---------------------------------------------------------------- build

def build(region: dict, zooms=None, preview_dir: Path | None = None,
          strip_px: int | None = None) -> tuple[list, dict]:
    """Render tiles. Returns ([(tileid, bytes)] sorted, info for the metadata)."""
    cfg = load_recipe(region)
    zooms = zooms or range(cfg["min_zoom"], cfg["max_zoom"] + 1)
    src, src_transform = read_source(region, cfg)
    # Land layers beyond Natural Earth's land, painted as land (Antarctica's ice shelves, ADR 0016).
    land_paths = LAND + [shp_path(i) for i in cfg.get("extra_land", [])]
    white_land = None
    if cfg.get("white_is_land"):
        # Natural Earth II paints the ice shelves and much of the Antarctic Peninsula as white as its sea
        # (252): only the vector land (with the shelves) tells them apart, else the sea fill smears the
        # nearest ice sheet's colour over them (ADR 0016).
        h, w = src.shape[1:]
        west, north = src_transform * (0, 0)
        east, south = src_transform * (w, h)
        geoms = gpd.GeoSeries(pd.concat([gpd.read_file(q, bbox=(west, south, east, north)).geometry
                                         for q in land_paths], ignore_index=True), crs="EPSG:4326")
        white_land = rasterize(((g, 1) for g in geoms[~geoms.is_empty]), out_shape=(h, w),
                               transform=src_transform, fill=0, dtype="uint8").astype(bool)
    filled, src_land = fill_sea(src, cfg, white_land)
    graded, pivot = grade(filled, src_land, cfg)
    if cfg.get("polar_cap_from_lat") is not None:
        graded = even_polar_cap(graded, src_transform, cfg["polar_cap_from_lat"])
    pad = cfg["source_pad_deg"]
    parts = bbox_parts(region["bbox"])
    # Focus land, grown a little so the coast Natural Earth's land layer draws stays opaque where the
    # countries the focus is made of draw it a little differently.
    foc = focus_land(region) if cfg.get("edge_fade_km") else None
    focus_geoms = None
    if foc is not None:
        focus_geoms = gpd.GeoSeries([foc.buffer(cfg["edge_fade_focus_margin_deg"])], crs="EPSG:4326").to_crs("EPSG:3857")
    out = []
    # An extent all the way round the globe has no west or east edge (Antarctica): nothing fades there.
    round_globe = region["bbox"][0] == -180 and region["bbox"][2] == 180
    for i, part in enumerate(parts):
        part = tiled(part)
        w, s, e, n = part
        bounds = (max(-180.0, w - pad), max(-90.0, s - pad), min(180.0, e + pad), min(90.0, n + pad))
        land, lakes = read_polygons(land_paths, bounds), read_polygons([LAKES], bounds)
        # West of the meridian the strip's longitudes run on past 180; read them 360 degrees lower.
        transform = src_transform if i == 0 else Affine.translation(-360.0, 0) * src_transform
        # The outer sides of this part (west, south, east, north): not the 180th meridian between two parts.
        sides = (i == 0 and not round_globe, True, (len(parts) == 1 or i == 1) and not round_globe, True)
        fade = (sides, focus_geoms) if focus_geoms is not None else None
        for z in zooms:
            full = None
            for tiles, rgba in render_zoom(z, graded, transform, land, lakes, part, cfg, strip_px, fade):
                out += list(cut(rgba, tiles, z, cfg))
                if preview_dir:
                    (x0, _, x1, _), _, shape = mosaic_grid(part, z, cfg["tile_px"])
                    if full is None:
                        full = np.zeros((*shape, 4), dtype=np.uint8)
                    left = (tiles[0] - x0) * cfg["tile_px"]
                    full[:, left:left + rgba.shape[1]] = rgba
            if preview_dir:
                preview_dir.mkdir(parents=True, exist_ok=True)
                name = f"{region['id']}_basemap_z{z}" + (f"_part{i + 1}" if len(parts) > 1 else "")
                Image.fromarray(full, "RGBA").save(preview_dir / f"{name}.png")
    info = {"contrast_pivot": round(pivot, 2), "zooms": list(zooms), "recipe": cfg}
    return sorted(out), info


def write_pmtiles(tiles: list, region: dict, info: dict, path: Path) -> None:
    w, s, e, n = tiled(region["bbox"])
    if w > e:  # across the 180th meridian: PMTiles bounds cannot say so, so take every longitude
        centre = (w + e + 360) / 2
        w, e = -180.0, 180.0
    else:
        centre = (w + e) / 2
    cfg = info["recipe"]
    header = {
        "tile_type": TileType.WEBP,
        "tile_compression": Compression.NONE,
        "min_lon_e7": round(w * 1e7), "min_lat_e7": round(s * 1e7),
        "max_lon_e7": round(e * 1e7), "max_lat_e7": round(n * 1e7),
        "center_zoom": min(info["zooms"]) + 1,
        "center_lon_e7": round(((centre + 180) % 360 - 180) * 1e7), "center_lat_e7": round((s + n) / 2 * 1e7),
    }
    metadata = {
        "name": f"Relief Atlas basemap: {region['name']}",
        "attribution": "Natural Earth II (public domain)",
        "format": "webp",
        # 512 px images on the 256 px XYZ grid: the MapLibre source must say tileSize: 256.
        "tile_px": cfg["tile_px"],
        "tileSize": cfg["grid_px"],
        "source": cfg["source"],
        "source_url": source_url(cfg),
        "contrast_pivot": info["contrast_pivot"],
        "generated_by": "pipeline/raster/basemap.py",
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as f:
        wr = Writer(f)
        for tileid, data in tiles:
            wr.write_tile(tileid, data)
        wr.finalize(header, metadata)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("region")
    ap.add_argument("--preview", type=Path, help="also save one PNG mosaic per zoom here")
    args = ap.parse_args()
    region = load_region(args.region)
    tiles, info = build(region, preview_dir=args.preview)
    path = OUT / region["id"] / "basemap.pmtiles"
    write_pmtiles(tiles, region, info, path)
    size = sum(len(d) for _, d in tiles)
    print(f"{region['id']}: {len(tiles)} tiles, zooms {info['zooms'][0]}-{info['zooms'][-1]}, "
          f"{size / 1e6:.1f} MB, contrast pivot {info['contrast_pivot']} -> {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
