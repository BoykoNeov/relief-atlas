"""Basemap colour steps, tile maths, and a low-zoom Atlas render from the cached source window."""

from __future__ import annotations

import io
import math

import numpy as np
import pytest
from PIL import Image
from pmtiles.reader import MmapSource, Reader
from shapely.geometry import box

from pipeline.config import INTERIM, load_region
from pipeline.raster import basemap as bm

REGION = load_region("atlas")
CFG = bm.load_recipe(REGION)


def px(*rgb):
    return np.array(rgb, dtype=np.float32).reshape(3, 1, 1)


def test_saturate_leaves_grey_alone():
    assert np.allclose(bm.saturate(px(120, 120, 120), 1.22), 120)


def test_contrast_pivots_on_given_value():
    assert np.allclose(bm.contrast(px(200, 100, 150), 1.1, 150), px(205, 95, 150))


def test_olive_only_where_green_exceeds_red():
    p = {**CFG["olive"], "ramp": 6}
    assert np.allclose(bm.olive(px(150, 140, 120), p), px(150, 140, 120))
    full = bm.olive(px(100, 140, 100), p)
    target = px(100, 140, 100) * np.array(p["multiply"]).reshape(3, 1, 1) + np.array(p["add"]).reshape(3, 1, 1)
    assert np.allclose(full, px(100, 140, 100) + 0.75 * (target - px(100, 140, 100)))
    half = bm.olive(px(100, 103, 100), p)  # G - R = 3, half the ramp
    assert 0 < (100 - half[2, 0, 0]) < (100 - full[2, 0, 0])


def test_desert_warming_ramps_up_to_max_weight():
    p = CFG["desert"]
    assert np.allclose(bm.warm_desert(px(160, 160, 160), p), 160)
    white = bm.warm_desert(px(255, 255, 255), p)
    assert np.allclose(white, px(255, 255, 255) + 0.18 * (bm.hex_rgb(p["colour"]).reshape(3, 1, 1) - 255))


def test_tile_maths():
    assert bm.tile_range((-180, -85, 180, 85), 0) == (0, 0, 0, 0)
    assert bm.lonlat_to_tile(0, 0, 1) == (1.0, 1.0)
    x0, y0, x1, y1 = bm.tile_range((-14.0, 26.0, 12.0, 39.0), 6)
    assert (x0, x1, y0, y1) == (29, 34, 24, 27)  # y counts from the north


def test_fill_sea_replaces_white_with_land_colour():
    src = np.full((3, 8, 8), 255, dtype=np.uint8)
    src[:, :, :4] = np.array([200, 180, 150], dtype=np.uint8)[:, None, None]
    filled, land = bm.fill_sea(src, CFG)
    # The raster's own coast pixel (column 3) and the window border are dropped.
    assert land[1:-1, 1:3].all() and not land[:, 3:].any()
    assert np.allclose(filled[:, :, 5], np.array([200, 180, 150])[:, None])


cached = INTERIM / "atlas" / f"{CFG['source']}.tif"


@pytest.mark.skipif(not cached.exists(), reason="run pipeline.raster.basemap atlas once to cache the source window")
def test_atlas_low_zoom_render(tmp_path):
    tiles, info = bm.build(REGION, zooms=[3, 4])
    path = tmp_path / "basemap.pmtiles"
    bm.write_pmtiles(tiles, REGION, info, path)

    with path.open("rb") as f:
        r = Reader(MmapSource(f))
        h, meta = r.header(), r.metadata()
        assert (h["min_zoom"], h["max_zoom"]) == (3, 4)
        assert meta["tileSize"] == 256 and meta["tile_px"] == 512

        def colour(lon, lat, z=4):
            x, y = bm.lonlat_to_tile(lon, lat, z)
            img = Image.open(io.BytesIO(r.get(z, int(x), int(y)))).convert("RGBA")
            return np.array(img.getpixel((int((x % 1) * 512), int((y % 1) * 512))), dtype=float)

        ocean = bm.hex_rgb(CFG["ocean"])
        assert np.abs(colour(-12, 30)[:3] - ocean).max() <= 4        # Atlantic off Morocco
        assert np.abs(colour(0, 28)[:3] - ocean).max() > 20          # Sahara
        assert colour(0, 28)[3] == 255
        assert colour(REGION["bbox"][2] + 0.3, 30)[3] == 0           # just east of the bbox


@pytest.mark.skipif(not cached.exists(), reason="run pipeline.raster.basemap atlas once to cache the source window")
def test_strips_draw_the_same_tiles_as_one_piece():
    # Zoom 5 shrinks the relief raster (where a strip warped on its own would differ, ADR 0014); one tile
    # column per strip puts a join between every two columns.
    whole, _ = bm.build(REGION, zooms=[5])
    strips, _ = bm.build(REGION, zooms=[5], strip_px=1)
    assert len(whole) > 2 and strips == whole


def _grid(bbox, z=4):
    _, transform, shape = bm.mosaic_grid(bbox, z, 64)
    return transform, shape


def _lonlat(transform, shape):
    h, w = shape
    lon = np.degrees((transform.c + (np.arange(w) + 0.5) * transform.a) / bm.EARTH_R)
    lat = np.degrees(np.arctan(np.sinh((transform.f + (np.arange(h) + 0.5) * transform.e) / bm.EARTH_R)))
    return lon, lat


def test_edge_fade_rises_from_the_outer_edges():
    """ADR 0014, stage 9: 0 outside the bbox, rising inside it, 255 past the band."""
    bbox = (0.0, 0.0, 40.0, 40.0)
    transform, shape = _grid(bbox)
    a = 255 * bm.edge_fade(bbox, (True, True, True, True), 300, np.zeros(shape, np.float32), transform, shape)
    lon, lat = _lonlat(transform, shape)
    row = np.argmin(abs(lat - 20))
    assert a[row][lon > 40].max() == 0                       # outside: transparent, as before
    assert a[row][(lon > 0) & (lon < 0.5)].max() < 40       # at the west edge: nearly transparent
    assert a[row][(lon > 10) & (lon < 30)].min() == 255     # past the band: opaque
    inside = a[row][(lon > 0) & (lon < 5)]
    assert np.all(np.diff(inside) >= 0)                      # rises steadily
    col = np.argmin(abs(lon - 20))
    assert a[:, col][(lat > 39.6) & (lat < 40)].max() < 40  # at the north edge


def test_edge_fade_keeps_focus_land_and_the_180th_meridian():
    bbox = (150.0, 0.0, 180.0, 40.0)  # the western part of an extent crossing the 180th meridian
    transform, shape = _grid(bbox)
    lon, lat = _lonlat(transform, shape)
    row = np.argmin(abs(lat - 20))
    seam = 255 * bm.edge_fade(bbox, (True, True, False, True), 300, np.zeros(shape, np.float32), transform, shape)
    assert seam[row][(lon > 179.5) & (lon < 180)].min() == 255   # the seam does not fade
    assert seam[row][(lon > 150) & (lon < 150.5)].max() < 40     # the outer west edge does
    focus = np.zeros(shape, np.float32)
    focus[:, (lon > 150) & (lon < 152)] = 1
    kept = 255 * bm.edge_fade(bbox, (True, True, False, True), 300, focus, transform, shape)
    assert kept[row][(lon > 150) & (lon < 152)].min() == 255     # focus land never fades


def test_edge_fade_keeps_the_sea_opaque():
    """Only land, lakes and the coast line fade; the sea is the app's own colour and stays opaque."""
    bbox = (0.0, 0.0, 40.0, 40.0)
    transform, shape = _grid(bbox)
    lon, lat = _lonlat(transform, shape)
    rgb = np.full((3, *shape), 128, np.float32)
    land = bm.gpd.GeoSeries([box(0, 0, 20, 40)], crs="EPSG:4326").to_crs("EPSG:3857")
    empty = bm.gpd.GeoSeries([], crs="EPSG:3857")
    cfg = {**CFG, "edge_fade_km": 300}
    rgba = bm.blend(rgb, land, empty, bbox, cfg, transform, shape, ((True, True, True, True), empty))
    row = np.argmin(abs(lat - 20))
    alpha = rgba[row, :, 3]
    assert alpha[(lon > 0) & (lon < 0.5)].max() < 40       # land at the west edge fades
    assert alpha[(lon > 39.5) & (lon < 40)].min() == 255   # sea at the east edge does not
    assert alpha[lon > 40].max() == 0                       # outside the bbox: transparent


def test_edge_fade_only_with_focus_land():
    """The Atlas region has no focus land: its tiles keep a hard edge (byte for byte as before)."""
    assert bm.focus_land(REGION) is None
