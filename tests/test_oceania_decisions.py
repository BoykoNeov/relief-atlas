"""The owner's decisions of 2026-10-18 on the Oceania map (ADR 0015): Pago and Kamakou drawn at Wikidata's
point, the Great Darling Anabranch drawn, the Einasleigh's name, the Pulau's rank. Checked on the fix lists
and on the built files by source ID (no feature IDs asserted); the checks on built files skip when the map
is not built."""

from __future__ import annotations

import json

import pytest
import shapely
from pyproj import Geod

from pipeline.config import OUT
from pipeline.features import rivers

GEOD = Geod(ellps="WGS84")
PAGO, WITORI = "Q1165152", "Q23925896"
KAMAKOU, UAPA = "Q6355310", 5853851          # Uapa: GeoNames record
ANABRANCH, DARLING, MURRAY = "Q1544248", "Q181482", "Q183078"
EINASLEIGH, GILBERT = "Q1305975", "Q15111636"
BALIEM, PULAU = "Q7942747", "Q694188"


def metres(a, b) -> float:
    return GEOD.inv(*a, *b)[2]


@pytest.fixture(scope="module")
def peaks():
    path = OUT / "oceania" / "peaks.json"
    if not path.exists():
        pytest.skip("Oceania peaks not built")
    index = json.loads(path.read_text(encoding="utf-8"))
    by = {}
    for p in index["peaks"]:
        for s, v in p["source_ids"].items():
            if v is not None:
                by[f"{s}:{v}"] = p
    return by


@pytest.fixture(scope="module")
def built():
    path = OUT / "oceania" / "rivers.json"
    if not path.exists():
        pytest.skip("Oceania rivers not built")
    index = json.loads(path.read_text(encoding="utf-8"))
    geo = json.loads(path.with_suffix(".geojson").read_text(encoding="utf-8"))
    shapes = {f["properties"]["id"]: shapely.geometry.shape(f["geometry"]) for f in geo["features"]}
    by_q = {r["source_ids"]["wikidata"]: r | {"shape": shapes[r["id"]]} for r in index["rivers"]
            if r["source_ids"]["wikidata"]}
    return index, by_q


# --- peaks ---------------------------------------------------------------------------------------

def test_pago_at_wikidatas_point_apart_from_witori(peaks):
    pago, witori = peaks[f"wikidata:{PAGO}"], peaks[f"wikidata:{WITORI}"]
    assert pago["coord"] == [150.5156, -5.57507]            # Wikidata's point, on the summit
    assert pago is not witori and 100 < metres(pago["coord"], witori["coord"]) < 130
    assert pago["name"] == "Pago" and pago["source_ids"]["geonames"] == 2088819


def test_kamakou_at_wikidatas_point_apart_from_uapa(peaks):
    kamakou, uapa = peaks[f"wikidata:{KAMAKOU}"], peaks[f"geonames:{UAPA}"]
    assert kamakou["coord"] == [-156.868, 21.1064]          # Wikidata's point, on the summit
    assert kamakou is not uapa and 100 < metres(kamakou["coord"], uapa["coord"]) < 130
    # Still the peak merged with GeoNames' Kamaku Peak in stage 2, under its own name.
    assert kamakou["name"] == "Kamakou" and kamakou["source_ids"]["geonames"] == 10339437


# --- rivers --------------------------------------------------------------------------------------

def test_fix_lists():
    o = rivers.read_overrides()
    assert 1746286559 not in o["drop"]                      # the Anabranch's supplement row
    assert {1746286945, 1746286953} <= set(o["drop"])       # the McPartlan Pass Canal stays off
    e = o["wikidata"][1746286831]
    assert e["wikidata"] == EINASLEIGH and e["display_name"] == "Einasleigh River"
    pulau = next(e for e in rivers.read_gapfill() if e["wikidata"] == PULAU)
    assert pulau["rank"] == 7


def test_anabranch_drawn_under_the_murray(built):
    _, by_q = built
    a = by_q[ANABRANCH]
    assert a["source_ids"]["ne"] == [1746286559] and a["geometry_source"] == "natural_earth"
    assert a["parent"] == by_q[MURRAY]["id"] and a["id"] in by_q[MURRAY]["children"]
    assert 220 < rivers.length_km(a["shape"]) < 240          # Wikidata: 244 km
    # It leaves the Darling's line and ends on the Murray's.
    ends = [a["shape"].coords[0], a["shape"].coords[-1]]
    assert min(rivers.distance_km(by_q[DARLING]["shape"], e) for e in ends) < 1
    assert min(rivers.distance_km(by_q[MURRAY]["shape"], e) for e in ends) < 1


def test_einasleigh_name(built):
    _, by_q = built
    assert by_q[EINASLEIGH]["name"] == "Einasleigh River"
    assert by_q[EINASLEIGH]["parent"] == by_q[GILBERT]["id"]
    assert {"wikidata": EINASLEIGH, "name": "Einasleigh River", "id": by_q[EINASLEIGH]["id"]} \
        in by_q[GILBERT]["tributaries"]


def test_unlinked_rows_show_natural_earths_other_name(built):
    index, _ = built
    # Natural Earth's name_alt for its unlinked "Ponton", "Cresswell" and "Walker" rows; the Lyndon unchanged.
    by_ne = {n: r for r in index["rivers"] if not r["source_ids"]["wikidata"] for n in r["source_ids"]["ne"]}
    assert by_ne[1746286527]["name"] == "Ponton Creek"
    assert by_ne[1746286557]["name"] == "Cresswell Creek"
    assert by_ne[1746286573]["name"] == "Walker Creek"
    assert by_ne[1746286723]["name"] == "Lyndon"


def test_unlinked_display_name_must_be_natural_earths():
    """A display_name on an unlinked row is checked against Natural Earth's own names for its line."""
    line = lambda: {"wikidata": None, "ne_ids": [1746286527], "ne_names": {"Ponton", "Ponton Creek"}}
    entry = {"ne_id": 1746286527, "wikidata": None, "display_name": "Ponton Creek"}
    ok = line()
    rivers.unlinked_display_names([ok], {1746286527: entry})
    assert ok["display_name"] == "Ponton Creek"
    with pytest.raises(ValueError, match="Ponton River"):
        rivers.unlinked_display_names([line()], {1746286527: entry | {"display_name": "Ponton River"}})
    linked = line() | {"wikidata": "Q1"}          # a linked river is left to the label rule
    rivers.unlinked_display_names([linked], {1746286527: entry})
    assert "display_name" not in linked


def test_pulau_shows_with_the_baliem(built):
    _, by_q = built
    pulau, baliem = by_q[PULAU], by_q[BALIEM]
    assert pulau["rank"] == 7 and pulau["min_zoom"] <= baliem["min_zoom"]
    assert baliem["parent"] == pulau["id"]
