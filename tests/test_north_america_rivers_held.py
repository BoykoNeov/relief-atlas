"""North America's held rivers, decided by the owner (ADR 0014, stage 11): traces that ran up the wrong
branch start at a point picked from a source, the stubs and canals stay out, the St. Lawrence is drawn
on below Cornwall, and two names are mended. The checks against the built map skip when it is not
built."""

from __future__ import annotations

import json

import pytest
import shapely

from pipeline.config import OUT
from pipeline.features import rivers


def test_a_stretch_below_the_line_starts_at_its_end():
    """`joins` with a trace below Natural Earth's line: the trace is cut where the line ends, so the two
    do not overlap, and the river is one line."""
    river = {"geometry": shapely.LineString([(0, 0), (0.5, 0)])}
    stretch = {"geometry": shapely.LineString([(0.3, 0.01), (0.6, 0.01), (1.5, 0.01)]), "ne_name": "below",
               "hyriv": {"mouth": 1, "segments": 3}, "checked": "2026-10-14", "checked_by": "claude", "note": None}
    rivers.join_trace(river, stretch)
    line = river["geometry"]
    assert line.geom_type == "LineString" and river["provenance"] == "natural_earth+hydrorivers"
    assert line.coords[0] == (0, 0) and line.coords[-1] == (1.5, 0.01)
    assert [c for c in line.coords if c[0] < 0.5 and c[1] > 0] == []      # the overlapping start is cut off


def test_a_stretch_above_the_line_ends_at_its_end():
    """The Paraguay's and Kagera's case is unchanged: the trace's lower end joins the line's nearest end."""
    river = {"geometry": shapely.LineString([(1, 0), (2, 0)])}
    stretch = {"geometry": shapely.LineString([(0, 0), (0.99, 0.01)]), "ne_name": "above",
               "hyriv": {"mouth": 1, "segments": 1}, "checked": "2026-10-14", "checked_by": "claude", "note": None}
    rivers.join_trace(river, stretch)
    assert list(river["geometry"].coords) == [(0, 0), (0.99, 0.01), (1, 0), (2, 0)]


def test_a_stretch_far_from_the_line_stops_the_build():
    river = {"geometry": shapely.LineString([(0, 0), (0.5, 0)])}
    stretch = {"geometry": shapely.LineString([(0.5, 0.2), (1.5, 0.2)]), "ne_name": "far",
               "hyriv": {}, "checked": "x", "checked_by": "x", "note": None}
    with pytest.raises(ValueError, match="far"):
        rivers.join_trace(river, stretch)


def test_the_entries():
    entries = {e["wikidata"]: e for e in rivers.read_gapfill()}
    # Started at a point picked from a source (GeoNames, Wikidata's P885 or Wikipedia), and checked.
    for q in ["Q48245", "Q1494095", "Q268666", "Q2055835", "Q1138870", "Q1439158", "Q270955", "Q900828",
              "Q1099559", "Q2277839"]:
        assert entries[q].get("source_by_hand") and entries[q].get("checked"), q
    # Mouths corrected: the Tempisque's own outlet (not the Bebedero's), the Fortymile's at the Yukon,
    # the Chetco's at Brookings, the Shelburne's at Lake Rossignol.
    assert entries["Q615246"]["mouth"] == 70974390 and entries["Q1439158"]["mouth"] == 80146359
    assert entries["Q2962885"]["mouth"] == 70513191 and entries["Q2277839"]["mouth"] == 70450998
    # Not drawn: the stubs and the canals. Ontario's Mississippi (HydroRIVERS cannot draw it) has no entry
    # since stage 14: Natural Earth's supplement draws it (owner's decision).
    assert "Q1503538" not in entries
    for q in ["Q643284", "Q1410560", "Q1156321", "Q2258289", "Q2748122", "Q1408661"]:
        assert not entries[q].get("checked"), q
    stl = entries["Q134750"]
    assert stl["joins"] == "natural_earth" and stl["mouth"] == 70367865 and stl["checked"]


@pytest.fixture(scope="module")
def built():
    path = OUT / "north_america" / "rivers.json"
    if not path.exists():
        pytest.skip("North America's rivers not built")
    index = json.loads(path.read_text(encoding="utf-8"))["rivers"]
    by_q = {r["source_ids"]["wikidata"]: r for r in index if r["source_ids"]["wikidata"]}
    lines = {f["properties"]["id"]: shapely.geometry.shape(f["geometry"])
             for f in json.loads((OUT / "north_america" / "rivers.geojson").read_text("utf-8"))["features"]}
    return by_q, lines


def test_the_st_lawrence_runs_to_quebec_city(built):
    by_q, lines = built
    stl = by_q["Q134750"]
    line = lines[stl["id"]]
    assert line.geom_type == "LineString" and stl["geometry_source"] == "natural_earth+hydrorivers"
    assert rivers.distance_km(line, (-73.55, 45.50)) < 5        # past Montreal
    assert rivers.distance_km(line, (-71.19, 46.81)) < 3        # to Quebec City
    assert 470 < rivers.length_km(line) < 520                   # 107 km before
    mapped = next(f for f in stl["facts"]["length_km"] if f["source"] == "computed")
    assert "lower course traced" in mapped["note"]


def test_the_traced_rivers_drawn(built):
    by_q, lines = built
    near = {   # a point each line must pass: where it starts or a place on its own course
        "Q48245": (-71.48, 19.21),       # Artibonite, below Loma Nalga de Maco
        "Q900828": (-77.09, 42.15),      # Chemung, Painted Post
        "Q270955": (-126.10, 54.38),     # Bulkley, Bulkley Lake
        "Q268666": (-129.10, 57.17),     # Nass, Nass Lake
        "Q1099559": (-109.37, 57.72),    # Clearwater, Broach Lake
        "Q1439158": (-140.53, 64.43),    # Fortymile, at the Yukon
        "Q2962885": (-124.27, 42.05),    # Chetco, at Brookings
    }
    for q, pt in near.items():
        assert q in by_q, q
        assert rivers.distance_km(lines[by_q[q]["id"]], pt) < 5, q
    # Ontario's Mississippi, from Natural Earth's supplement (ADR 0014, stage 14), not traced.
    assert by_q["Q1503538"]["geometry_source"] == "natural_earth"
    assert by_q["Q1867521"]["name"] == "Lockhart River" and by_q["Q2180983"]["name"] == "Toa River"
