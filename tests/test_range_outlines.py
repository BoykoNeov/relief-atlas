"""Range outlines on the built maps: a GMBA parent's drawn outline is the union of its sub-ranges' drawn
outlines, so where both are on the map (ticked ranges, app/src/shown.ts) the parent's edge runs along
theirs and draws no straight lines across them (gmba.simplified)."""

from __future__ import annotations

import json

import pytest
import shapely
from shapely.geometry import shape

from pipeline.config import OUT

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
    off = []
    for i, g in gmba.items():
        kids = [gmba[c] for c in features[i]["children"] if c in gmba]
        if not kids:
            continue
        diff = shapely.symmetric_difference(g, shapely.union_all(kids)).area
        if diff > 1e-6 * g.area:
            off.append((i, features[i].get("name"), diff / g.area))
    assert not off, off[:10]
