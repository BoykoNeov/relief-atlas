"""Europe and the Americas clean-up (2026-10-17): open items of ADR 0011, 0012 and 0014 fixed by
existing rules, checked on the built outputs and the fix files. No internal ID is asserted."""

from __future__ import annotations

import json
import math
import re

import pytest
import yaml

from pipeline.config import OUT

ROOT = OUT.parents[1]
FIXES = ROOT / "pipeline" / "features"


def _load(region: str, layer: str):
    path = OUT / region / f"{layer}.json"
    if not path.exists():
        pytest.skip(f"{region} {layer} not built")
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def _km(a, b) -> float:
    lat = math.radians((a[1] + b[1]) / 2)
    return math.hypot((a[0] - b[0]) * math.cos(lat), a[1] - b[1]) * 111.32


@pytest.fixture(scope="module")
def peaks():
    out = {}
    for region in ("europe", "south_america", "north_america"):
        by_wd, by_gn, notes = {}, {}, {}
        for p in _load(region, "peaks")["peaks"]:
            by_wd.setdefault(p["source_ids"]["wikidata"], []).append(p)
            by_gn.setdefault(p["source_ids"]["geonames"], []).append(p)
            for h in p["facts"].get("height_m", []):
                notes.setdefault(h["note"].split(",")[0], []).append(p)
        out[region] = (by_wd, by_gn, notes)
    return out


# --- the fix files: one list per key, so a section appended at a file's end cannot replace one --------

@pytest.mark.parametrize("name", ["peak_overrides", "river_overrides", "river_gapfill", "terrain_overrides"])
def test_each_fix_file_has_each_top_level_key_once(name):
    text = (FIXES / f"{name}.yaml").read_text(encoding="utf-8")
    keys = re.findall(r"^([a-z_]+):", text, flags=re.M)
    assert len(keys) == len(set(keys)), keys
    data = yaml.safe_load(text)
    assert set(data) == set(keys)


def test_the_clean_up_sections_sit_inside_their_lists():
    peaks = yaml.safe_load((FIXES / "peak_overrides.yaml").read_text(encoding="utf-8"))
    # An early entry of each list still read, and the clean-up's entries read with it.
    assert any("geonames:3703891" == e["key"] for e in peaks["is_a_peak"])
    assert any(e["keys"][:2] == ["wikidata:Q3328243", "wikidata:Q12397465"] for e in peaks["not_same_peak"])
    assert any(e["key"] == "geonames:786189" and e["name"] == "Ruen" for e in peaks["name"])
    assert any(e["key"] == "geonames:3878115" for e in peaks["show_height"])
    terrain = yaml.safe_load((FIXES / "terrain_overrides.yaml").read_text(encoding="utf-8"))
    assert terrain["drop"][0]["ne_id"] == 1159104343  # the first entry of the file, still there
    assert any(e["wikidata"] == "Q22643081" for e in terrain["coord"])
    assert {e["wikidata"] for e in terrain["hide_fact"]} >= {"Q22643081", "Q47484585", "Q267267"}


# --- Europe ---------------------------------------------------------------------------------------------

def test_trevinca_and_pena_trevinca_norte_are_two_peaks(peaks):
    by_wd, _, notes = peaks["europe"]
    [trevinca] = by_wd["Q3328243"]
    assert trevinca["name"] == "Trevinca"
    assert not any(h["note"].startswith("Q12397465") for h in trevinca["facts"]["height_m"])
    [norte] = notes["Q12397465"]
    assert norte is not trevinca and norte["facts"]["height_m"][0]["value"] == 2041
    assert 1.5 < _km(trevinca["coord"], norte["coord"]) < 2.0


def test_disambiguators_left_out_of_shown_names(peaks):
    _, by_gn, _ = peaks["europe"]
    for gid, name in [(786189, "Ruen"), (731288, "Golyam Perelik"), (254650, "Profitis Ilias"),
                      (789892, "Jankov kamen")]:
        [p] = by_gn[gid]
        assert p["name"] == name


def test_bodrog_starts_where_the_ondava_and_latorica_meet():
    rivers = {r["source_ids"]["wikidata"]: r for r in _load("europe", "rivers")["rivers"]}
    path = OUT / "europe" / "rivers.geojson"
    lines = {f["properties"]["id"]: f["geometry"] for f in json.loads(path.read_text(encoding="utf-8"))["features"]}
    bodrog = lines[rivers["Q828570"]["id"]]
    assert bodrog["type"] == "LineString"
    start = bodrog["coordinates"][0]
    assert _km(start, [21.8195, 48.4546]) < 1.5              # Zemplín, Wikidata's source point
    assert _km(start, [21.906, 48.502]) > 8                  # not the Laborec's water, 9 km up the Latorica
    assert rivers["Q828570"]["facts"]["length_km"][-1]["value"] < 67


def test_montagne_de_suerme_shows_no_protected_areas_area():
    feats = {f["source_ids"]["wikidata"]: f for f in _load("europe", "terrain")["features"]}
    assert not feats["Q47484585"]["facts"].get("area_km2")


# --- South America --------------------------------------------------------------------------------------

def test_olca_shows_the_height_copernicus_supports(peaks):
    by_wd, _, _ = peaks["south_america"]
    [olca] = by_wd["Q1187799"]
    assert olca["facts"]["height_m"][0]["value"] == 5407


def test_guallatiri_shown_without_its_country(peaks):
    _, by_gn, _ = peaks["south_america"]
    [p] = by_gn[3888536]
    assert p["name"] == "Guallatiri"


def test_huallaga_no_longer_runs_up_the_huertas():
    index = _load("south_america", "rivers")
    rivers = {r["source_ids"]["wikidata"]: r for r in index["rivers"]}
    path = OUT / "south_america" / "rivers.geojson"
    lines = {f["properties"]["id"]: f["geometry"] for f in json.loads(path.read_text(encoding="utf-8"))["features"]}

    def points(g):
        return g["coordinates"] if g["type"] == "LineString" else [p for part in g["coordinates"] for p in part]

    huallaga = points(lines[rivers["Q611388"]["id"]])
    assert min(_km(p, [-76.59434, -10.57]) for p in huallaga) > 20   # its old upper end
    huertas = rivers["Q35387154"]
    assert huertas["parent"] == rivers["Q611388"]["id"]
    assert huertas["rank"] == rivers["Q611388"]["rank"]  # the line's upper course keeps its rank
    assert min(_km(p, [-76.59434, -10.57]) for p in points(lines[huertas["id"]])) < 1


def test_llano_de_la_paciencia_at_the_salar_de_atacama():
    feats = {f["source_ids"]["wikidata"]: f for f in _load("south_america", "terrain")["features"]}
    llano = feats["Q22643081"]
    assert _km(llano["label"], [-68.54701, -23.31637]) < 1
    assert 1479 not in [x["value"] for x in llano["facts"].get("elevation_m", [])]


# --- North America --------------------------------------------------------------------------------------

def test_white_cloud_peaks_5_6_7_are_three_peaks(peaks):
    by_wd, _, _ = peaks["north_america"]
    for q, h in [("Q7994583", 3126), ("Q7994585", 3285), ("Q8537506", 3230)]:
        [p] = by_wd[q]
        assert len(p["facts"]["height_m"]) == 1 and p["facts"]["height_m"][0]["value"] == h


def test_us_peaks_shown_without_their_state(peaks):
    _, by_gn, _ = peaks["north_america"]
    for gid, name in [(4958749, "Mount Blue"), (5083587, "Mount Blue"), (4492274, "Snake Mountain")]:
        [p] = by_gn[gid]
        assert p["name"] == name
