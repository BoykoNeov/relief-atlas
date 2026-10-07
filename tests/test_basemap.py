"""Basemap colour steps, tile maths, and a low-zoom Atlas render from the cached source window."""

from __future__ import annotations

import io
import math

import numpy as np
import pytest
from PIL import Image
from pmtiles.reader import MmapSource, Reader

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
