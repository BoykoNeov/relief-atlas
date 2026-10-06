"""The Kagera's first stretch, from Lake Rweru (where the traced Nyabarongo ends) down to the
Ruvubu's mouth, traced from HydroRIVERS and joined to Natural Earth's Kagera line (`joins`)."""

from __future__ import annotations

import json

import pytest
import shapely

from pipeline.config import OUT
from pipeline.features import rivers


def test_the_kagera_stretch_entry():
    joins = {e["wikidata"]: e for e in rivers.read_gapfill() if e.get("joins")}
    kagera = joins["Q2750140"]
    assert kagera["joins"] == "natural_earth" and kagera["mouth"] == 11063434 and kagera["checked"]


@pytest.mark.skipif(not (OUT / "africa" / "rivers.json").exists(), reason="Africa rivers not built")
def test_the_kagera_is_one_line_from_the_nyabarongos_end():
    index = json.loads((OUT / "africa" / "rivers.json").read_text("utf-8"))["rivers"]
    by_qid = {r["source_ids"]["wikidata"]: r for r in index if r["source_ids"].get("wikidata")}
    lines = {f["properties"]["id"]: shapely.geometry.shape(f["geometry"])
             for f in json.loads((OUT / "africa" / "rivers.geojson").read_text("utf-8"))["features"]}
    kagera, nyabarongo = by_qid["Q2750140"], by_qid["Q505366"]
    line = lines[kagera["id"]]
    assert line.geom_type == "LineString"
    assert kagera["geometry_source"] == "natural_earth+hydrorivers"
    assert kagera["source_ids"]["hyriv"] == 11063434
    assert line.coords[0] == lines[nyabarongo["id"]].coords[-1]          # the Nyabarongo runs on into it
    assert rivers.distance_km(line, (30.78111, -2.38861)) < 0.5          # past the Ruvubu's mouth (GeoNames)
    assert 440 < rivers.length_km(line) < 450                            # 386 km before (Wikidata: 400 km)
    assert nyabarongo["parent"] == kagera["id"] and by_qid["Q1499639"]["parent"] == kagera["id"]
