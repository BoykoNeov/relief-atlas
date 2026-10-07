"""Peak questions held for the owner on the Asia, Europe and South America maps, decided at the owner's request (held-peaks,
2026-10-07): the reviewed entries in peak_overrides.yaml, and where the built maps draw a few."""

from __future__ import annotations

import json
import math

import pytest

from pipeline.config import OUT
from pipeline.features import peaks


def test_held_overrides():
    o = peaks.read_overrides()
    # Asia: Jupeng Mountain cut from GeoNames' Jupen Shan (Penju Shan's middle peak) and joined to Penju Shan.
    assert [("wikidata", "Q15897986"), ("geonames", "6748773")] in o["not_same_peak"]
    assert [("wikidata", "Q15897986"), ("geonames", "6748717")] in o["same_peak"]
    # Khazret Sultan with GeoNames' Xazrat Sulton Tog' (its Uzbek name, at its summit).
    assert [("wikidata", "Q519822"), ("geonames", "11245288")] in o["same_peak"]
    # Items drawn at their second Wikidata point (draw_at's `point`).
    for q in ("Q2168095", "Q5288598", "Q1797546", "Q11481282"):          # Kyzyl-Tayga, Phi Pan Nam, Kızılhisar, Kaerikumo
        assert o["draw_point"][("wikidata", q)] == 2
    assert [("wikidata", "Q1797546"), ("geonames", "307207")] in o["not_same_peak"]   # Kızılhisar's Malatya namesake
    # Gunung Halimun: the stage 12 cut is undone (8 m dip, no top of its own).
    assert [("wikidata", "Q13199282"), ("geonames", "1643480")] not in o["not_same_peak"]
    assert [("wikidata", "Q13199282"), ("geonames", "1643480")] in o["same_peak"]
    # Europe: a qualifier join cut (Großer and Kleiner Piz Buin), a tower dropped, a range dropped.
    assert [("geonames", "2661340"), ("wikidata", "Q16848830")] in o["not_same_peak"]
    assert ("geonames", "8593849") in o["not_a_peak"]                     # Mistberget (tower)
    assert ("wikidata", "Q3307610") in o["not_a_peak"]                    # Sierra de la Culebra, the range
    assert o["draw_point"][("wikidata", "Q11236144")] == 2                # Rauddalstindane
    # South America: two tops merged in stage 14 kept apart; bot items carrying GeoNames' model height dropped
    # where it showed; Del Veladero at its second point.
    assert [("geonames", "3944268"), ("geonames", "6309685")] in o["not_same_peak"]
    assert ("geonames", "6309685") not in o["draw_at"]
    assert ("wikidata", "Q31590084") in o["not_a_peak"] and ("wikidata", "Q31554758") in o["not_a_peak"]
    assert o["draw_point"][("wikidata", "Q3555285")] == 2


def _peaks(region):
    path = OUT / region / "peaks.json"
    if not path.exists():
        pytest.skip(f"{region} peaks not built")
    return json.loads(path.read_text(encoding="utf-8"))["peaks"]


def _near(peaks_, lon, lat, metres):
    k = 111320 * math.cos(math.radians(lat))
    return [p for p in peaks_ if math.hypot((p["coord"][0] - lon) * k, (p["coord"][1] - lat) * 110570) <= metres]


def test_held_asia_built():
    ps = _peaks("asia")
    kh = [p for p in _near(ps, 68.1722, 38.9479, 2500) if "Sultan" in p["name"] or "Sulton" in p["name"]]
    assert len(kh) == 1 and kh[0]["name"] == "Khazret Sultan" and kh[0]["facts"]["height_m"][0]["value"] == 4643
    assert [p["name"] for p in _near(ps, 29.2175, 37.5153, 50)] == ["Kızılhisar Dağı"]     # Denizli, its second point
    jup = _near(ps, 121.03255, 23.54861, 20)
    assert [p["name"] for p in jup] == ["Jupeng Mountain"]


def test_held_europe_built():
    ps = _peaks("europe")
    names = {p["name"] for p in _near(ps, 10.117, 46.843, 800)}
    assert {"Piz Buin", "Piz Buin Pitschen"} <= names
    assert not any("tower" in p["name"] for p in _near(ps, 11.1575, 60.374, 100))


def test_held_south_america_built():
    ps = _peaks("south_america")
    assert [p["name"] for p in _near(ps, -68.9333, -27.9175, 50)] == ["Del Veladero"]
    port = [p for p in _near(ps, -75.708, -12.101, 1500) if p["name"] == "Cerro Portachuelo"]
    assert len(port) == 2
