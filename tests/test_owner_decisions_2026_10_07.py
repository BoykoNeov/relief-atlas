"""Questions held for the owner, decided at the owner's request (2026-10-07): Africa's peaks held in
ADR 0009 stage 7, the Salí (ADR 0012), Europe's terrain and rivers held in ADR 0011 stage 8.
Checked on the built outputs; no ID numbers are asserted."""

from __future__ import annotations

import json

import pytest
import yaml

from pipeline.config import OUT
from pipeline.features import peaks, rivers


def load(region, name):
    path = OUT / region / name
    if not path.exists():
        pytest.skip(f"{region} {name} not built")
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def by_wikidata(items):
    out = {}
    for x in items:
        out.setdefault(x["source_ids"].get("wikidata"), []).append(x)
    return out


# --- Africa's peaks --------------------------------------------------------------------------------

def test_mount_elgon_is_one_peak_with_wagagai_on_the_summit():
    by_wd = by_wikidata(load("africa", "peaks.json")["peaks"])
    [elgon] = by_wd["Q732838"]
    assert elgon["name"] == "Mount Elgon" and elgon["coord"] == [34.5265, 1.1185]
    assert elgon["facts"]["height_m"][0]["value"] == 4321
    assert "Q27190702" not in by_wd and "Q31525942" not in by_wd          # Wagagai's items, merged in
    assert [p["name"] for p in by_wd["Q31529210"]] == ["Jacksons Summit"]  # another top, apart


def test_loolmalasin_and_kissane_drawn_at_the_chosen_wikidata_points():
    o = peaks.read_overrides()
    assert o["draw_point"][("wikidata", "Q25226860")] == 2
    assert ("ne", "1159105227") not in o["draw_at"]
    by_wd = by_wikidata(load("africa", "peaks.json")["peaks"])
    assert by_wd["Q25226860"][0]["coord"] == [35.81667, -3.05167]
    for region in ("africa", "atlas"):
        [kissane] = by_wikidata(load(region, "peaks.json")["peaks"])["Q17605402"]
        assert kissane["coord"] == [-6.32806, 30.7028]
        assert kissane["source_ids"]["geonames"] == 2544212                # the record stays joined


# --- The Salí, drawn as the Dulce ------------------------------------------------------------------

def test_the_sali_is_the_dulce_upper_course():
    o = rivers.read_overrides()
    assert 1159127125 not in o["split"] and o["drawn_as"]["Q7407003"]["drawn_as"] == "Q2565430"
    by_wd = by_wikidata(load("south_america", "rivers.json")["rivers"])
    assert "Q7407003" not in by_wd
    [dulce] = by_wd["Q2565430"]
    assert "Salí" in dulce["note"] and dulce["geometry_source"] == "natural_earth"


# --- Europe's rivers -------------------------------------------------------------------------------

def test_angrapa_pissa_and_vorkuta_are_traced():
    o = rivers.read_overrides()
    assert 1159112973 in o["drop"] and 1159112973 not in o["wikidata"] and 1159112973 not in o["split"]
    by_wd = by_wikidata(load("europe", "rivers.json")["rivers"])
    [angrapa], [pissa], [pregolya] = by_wd["Q5613"], by_wd["Q5625"], by_wd["Q5611"]
    [vorkuta], [usa] = by_wd["Q1199347"], by_wd["Q8175"]
    assert pissa["parent"] == angrapa["id"] and angrapa["parent"] == pregolya["id"]
    assert vorkuta["parent"] == usa["id"]
    assert {r["geometry_source"] for r in (angrapa, pissa, vorkuta)} == {"hydrorivers"}


# --- Europe's terrain ------------------------------------------------------------------------------

def test_europe_terrain_decisions():
    by_wd = by_wikidata(load("europe", "terrain.json")["features"])
    for q in ("Q20568528", "Q3443036", "Q1367756", "Q2955921", "Q5350379", "Q121080487", "Q1025310"):
        assert q not in by_wd, q                                           # not landforms of the map
    assert by_wd["Q914789"][0]["name"] == "Fucino"
    assert by_wd["Q12880051"][0]["name"] == "Feneos Plain"
    [plain] = by_wd["Q877091"]
    assert plain["name"] == "European Plain" and plain["source_ids"]["ne"] == 1159104317
    assert by_wd["Q560549"][0]["source_ids"]["ne"] is None                 # the North European Plain, a point
    [salisbury] = by_wd["Q1472049"]
    assert salisbury["type"] == "plateau" and not salisbury["outline"]


def test_overrides_files_have_no_repeated_entries_for_these_items():
    with (rivers.OVERRIDES).open(encoding="utf-8") as f:
        o = yaml.safe_load(f)
    assert sum(e.get("ne_id") == 1159112973 for s in ("wikidata", "split", "drop") for e in o[s]) == 1
