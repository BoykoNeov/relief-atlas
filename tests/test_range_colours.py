"""Range colours on the built maps: touching ranges never share a colour, at any levels (the app can
show any ranges together), and touching siblings are never a hard-to-tell-apart pair."""

from __future__ import annotations

import json

import pytest
import shapely
from shapely.geometry import shape

from pipeline.config import OUT
from pipeline.features import display

REGIONS = ["africa", "asia", "europe", "south_america", "north_america", "oceania", "antarctica", "atlas"]


@pytest.mark.parametrize("region", REGIONS)
def test_touching_ranges_never_share_a_colour(region):
    index, geo = OUT / region / "mountains.json", OUT / region / "mountains.geojson"
    if not geo.exists():
        pytest.skip(f"{region}'s mountains not built")
    features = {f["id"]: f for f in json.loads(index.read_text(encoding="utf-8"))["features"]}
    outlines = json.loads(geo.read_text(encoding="utf-8"))["features"]
    fill = {f["properties"]["id"]: f["properties"]["fill"] for f in outlines}
    assert all(fill[i] == features[i]["display"]["fill"] for i in fill)
    named = [f["properties"]["id"] for f in outlines if features[f["properties"]["id"]].get("support") != "unnamed"]
    by_id = {o["properties"]["id"]: o["geometry"] for o in outlines}
    geoms = [shape(by_id[i]) for i in named]

    def ancestors(i):
        out = set()
        while (i := features[i]["parent"]) in features:
            out.add(i)
        return out

    up = {i: ancestors(i) for i in named}
    tree = shapely.STRtree(geoms)
    same, alike = [], []
    for k, i in enumerate(named):
        for j in tree.query(geoms[k], predicate="dwithin", distance=display.TOUCH_DEG):
            o = named[j]
            if o <= i or o in up[i] or i in up[o]:
                continue
            if fill[i] == fill[o]:
                same.append((features[i]["name"], features[o]["name"]))
            elif features[i]["parent"] == features[o]["parent"] and frozenset((fill[i], fill[o])) in display.CONFUSABLE:
                alike.append((features[i]["name"], features[o]["name"]))
    assert not same, same[:10]
    assert not alike, alike[:10]
