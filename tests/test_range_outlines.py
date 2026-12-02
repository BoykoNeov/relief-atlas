"""Range outlines on the built maps: a GMBA parent's drawn outline is the union of its sub-ranges' drawn
outlines, so where both are on the map (ticked ranges, app/src/shown.ts) the parent's edge runs along
theirs and draws no straight lines across them (gmba.simplified)."""

from __future__ import annotations

import json

import pytest
import shapely
from shapely.geometry import shape

from pipeline.config import INTERIM, OUT

REGIONS = ["africa", "asia", "europe", "south_america", "north_america", "oceania", "antarctica", "atlas"]


@pytest.mark.parametrize("region", REGIONS)
def test_parents_are_the_union_of_their_sub_ranges(region):
    index, geo = OUT / region / "mountains.json", OUT / region / "mountains.geojson"
    if not geo.exists():
        pytest.skip(f"{region}'s mountains not built")
    features = {f["id"]: f for f in json.loads(index.read_text(encoding="utf-8"))["features"]}
    # GMBA's outlines only: SOIUSA's units and Natural Earth's ranges have no positive GMBA ID.
    gmba = {o["properties"]["id"]: shape(o["geometry"]) for o in json.loads(geo.read_text(encoding="utf-8"))["features"]
            if (o["properties"].get("gmba_id") or 0) > 0}
    # A parent may reach beyond its sub-ranges where GMBA's own outlines do (gmba.REST_SHARE).
    full_file = INTERIM / region / "mountains_full.geojson"
    full = ({o["properties"]["id"]: shape(o["geometry"]) for o in json.loads(full_file.read_text(encoding="utf-8"))["features"]}
            if full_file.exists() else gmba)
    off = []
    for i, g in gmba.items():
        kids = [gmba[c] for c in features[i]["children"] if c in gmba]
        if not kids:
            continue
        union = shapely.union_all(kids)
        beyond = shapely.difference(union, g).area  # sub-ranges drawn outside their parent
        whole = full[i]
        rest = shapely.difference(whole, shapely.union_all([full[c] for c in features[i]["children"] if c in full])).area
        extra = shapely.difference(g, union).area  # parent drawn outside its sub-ranges
        if beyond > 1e-6 * g.area or (rest <= 1e-3 * whole.area and extra > 1e-6 * g.area):
            off.append((i, features[i].get("name"), beyond / g.area, extra / g.area))
    assert not off, off[:10]
