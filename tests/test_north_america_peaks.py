"""North America's duplicate peaks among each range's five highest (ADR 0014, peak review): reviewed
merges, drops, placements, names and heights in peak_overrides.yaml, checked on the built peaks.json.
No ID numbers are asserted."""

from __future__ import annotations

import json

import pytest

from pipeline.config import OUT

PEAKS_OUT = OUT / "north_america" / "peaks.json"
MOUNTAINS = OUT / "north_america" / "mountains.json"


@pytest.fixture(scope="module")
def peaks():
    with PEAKS_OUT.open(encoding="utf-8") as f:
        index = json.load(f)
    by_wd, by_gn = {}, {}
    for p in index["peaks"]:
        by_wd.setdefault(p["source_ids"]["wikidata"], []).append(p)
        by_gn.setdefault(p["source_ids"]["geonames"], []).append(p)
    return index, by_wd, by_gn


needs_peaks = pytest.mark.skipif(not (PEAKS_OUT.exists() and MOUNTAINS.exists()),
                                 reason="North America peaks not built")


def height(p):
    return p["facts"]["height_m"][0]["value"]


def top_names(index, range_name):
    with MOUNTAINS.open(encoding="utf-8") as f:
        ranges = {m["name"]: m["id"] for m in json.load(f)["features"]}
    by_id = {p["id"]: p for p in index["peaks"]}
    return [by_id[i]["name"] for i in index["ranges"][ranges[range_name]]["highest_peaks"]]


@needs_peaks
def test_denali_range_lists_distinct_peaks(peaks):
    index, by_wd, by_gn = peaks
    # Denali's summit was listed three times (Denali, "South Peak", "Churchill Peaks") and its North
    # Summit twice ("North Peak", "Denali North Peak").
    top = top_names(index, "Alaska Range")
    assert top[0] == "Denali" and top.count("Denali North Peak") == 1
    assert not {"South Peak", "Churchill Peaks", "North Peak"} & set(top)
    [denali] = by_wd["Q130018"]
    assert height(denali) == 6190 and 5874834 not in by_gn and 5859404 not in by_gn
    north = [p for p in index["peaks"] if p["name"] == "Denali North Peak"]
    assert len(north) == 1 and height(north[0]) == 5934 and "Q123374328" not in by_wd


@needs_peaks
def test_border_peaks_listed_by_both_sides_are_one(peaks):
    _, by_wd, by_gn = peaks
    # Alberta's and British Columbia's records of Mount Joffre; Alaska's and Canada's of Mount Augusta.
    assert 6081326 not in by_gn and len(by_gn[6081327]) == 1
    assert 5879780 not in by_gn and by_gn[6079792][0]["name"] == "Mount Augusta"


@needs_peaks
def test_ranges_filed_as_peaks_are_dropped(peaks):
    _, by_wd, by_gn = peaks
    # Clear Range (GeoNames, a range typed as a mountain), Spanish Peaks (the pair), Garibaldi Volcanic
    # Belt (a Wikidata item classed as a mountain), and an eruption item at Volcán de Fuego.
    assert 5923648 not in by_gn
    for q in ("Q7573265", "Q5523303", "Q7058262"):
        assert q not in by_wd, q
    [west] = by_wd["Q7986563"]
    assert west["name"] == "West Spanish Peak"


@needs_peaks
def test_placements_names_and_heights_after_merges(peaks):
    _, by_wd, by_gn = peaks
    # Chinameca drawn at Wikidata's point on the summit, not GeoNames' Cerro El Pacayal 1.3 km off.
    [chinameca] = by_wd["Q780752"]
    assert chinameca["coord"] == [-88.33, 13.478]
    # Brawley Peaks shows its summit's 2,904 m, not the 2,832 m read at its item's point.
    [brawley] = by_wd["Q4958476"]
    assert height(brawley) == 2904
    # Brokeoff Mountain, the summit of the old Mount Tehama, under its own name.
    [brokeoff] = by_wd["Q2065108"]
    assert brokeoff["name"] == "Brokeoff Mountain"
    # Rocky Top, listed by Tennessee (1,652 m) and North Carolina (1,579 m): one peak, Tennessee's height.
    [rocky] = by_gn[4654152]
    assert height(rocky) == 1652 and 4488797 not in by_gn


@needs_peaks
def test_held_ridges_stay_apart(peaks):
    _, _, by_gn = peaks
    # Holston Mountain (the ridge) and Holston High Knob, its high point, are held for the owner.
    assert by_gn[4630271][0]["id"] != by_gn[4630260][0]["id"]
