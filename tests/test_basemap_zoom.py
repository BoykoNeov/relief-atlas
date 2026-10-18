"""The basemap's lowest tile level. Seen from above the pole, Antarctica opens below zoom 0 on smaller
windows (-1.03 at 1280 x 720), where MapLibre asks for level 0 tiles only, so its basemap starts at level 0
(ADR 0016). The built files' headers must say the levels the recipe gives: the app's PMTiles source takes
its lowest zoom from the header, and asks for no tile below it."""

from __future__ import annotations

import pytest
from pmtiles.reader import MmapSource, Reader

from pipeline.config import OUT, load_region
from pipeline.raster import basemap as bm

MAPS = ["africa", "asia", "europe", "south_america", "north_america", "oceania", "antarctica"]


def header(region_id: str):
    path = OUT / region_id / "basemap.pmtiles"
    if not path.exists():
        pytest.skip(f"{path} not built")
    with path.open("rb") as f:
        r = Reader(MmapSource(f))
        return r.header(), r.get(0, 0, 0)


def test_antarctica_basemap_starts_at_zoom_0():
    assert bm.load_recipe(load_region("antarctica"))["min_zoom"] == 0
    h, world = header("antarctica")
    assert h["min_zoom"] == 0
    assert world  # the one level-0 tile, the whole world


@pytest.mark.parametrize("region_id", MAPS)
def test_built_basemap_has_the_recipes_zooms(region_id):
    cfg = bm.load_recipe(load_region(region_id))
    h, _ = header(region_id)
    assert (h["min_zoom"], h["max_zoom"]) == (cfg["min_zoom"], cfg["max_zoom"])
