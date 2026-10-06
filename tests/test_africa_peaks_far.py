"""Africa's peaks drawn far from their Wikidata point (clean-up 2026-10-06): reviewed placements, cuts
and merges in peak_overrides.yaml, checked on the built peaks.json. No ID numbers are asserted."""

from __future__ import annotations

import json

import pytest

from pipeline.config import OUT

PEAKS_OUT = OUT / "africa" / "peaks.json"
ATLAS_OUT = OUT / "atlas" / "peaks.json"


def load(path):
    with path.open(encoding="utf-8") as f:
        index = json.load(f)
    by_wd, by_gn = {}, {}
    for p in index["peaks"]:
        by_wd.setdefault(p["source_ids"]["wikidata"], []).append(p)
        by_gn.setdefault(p["source_ids"]["geonames"], []).append(p)
    return by_wd, by_gn


@pytest.fixture(scope="module")
def peaks():
    return load(PEAKS_OUT)


def height(p):
    return p["facts"]["height_m"][0]["value"]


@pytest.mark.skipif(not PEAKS_OUT.exists(), reason="Africa peaks not built")
def test_drawn_at_wikidata_point_where_geonames_is_off_the_summit(peaks):
    by_wd, _ = peaks
    # Emi Koussi: GeoNames' point 8.5 km off, 500 m below the summit.
    [emi] = by_wd["Q257441"]
    assert emi["coord"] == [18.55111, 19.78944] and height(emi) == 3445
    # Jebel Ayachi, Mount Kadam, Tarso Toussidé (GeoNames' Pic Toussidé, rounded to whole minutes).
    assert by_wd["Q3088347"][0]["coord"] == [-4.92694, 32.47778]
    assert by_wd["Q3321899"][0]["coord"] == [34.70917, 1.76306]
    assert by_wd["Q788723"][0]["coord"] == [16.47361, 21.04083]
    # A bot-made item in Sinai whose GeoNames record has moved since.
    assert by_wd["Q23950764"][0]["coord"] == [34.52028, 28.70472]
    # 2 to 3 km: Mount Welel, Pico do Areeiro.
    assert by_wd["Q6924537"][0]["coord"] == [34.81167, 8.8775]
    assert by_wd["Q1192102"][0]["coord"] == [-16.92889, 32.73556]


@pytest.mark.skipif(not PEAKS_OUT.exists(), reason="Africa peaks not built")
def test_links_to_another_mountain_of_the_same_name_are_cut(peaks):
    by_wd, by_gn = peaks
    # Mont Bengoué (1,070 m) was drawn at GeoNames' Mont Bengoué (946 m), a top of its own 3.4 km away.
    [bengoue] = by_wd["Q3210770"]
    assert bengoue["source_ids"]["geonames"] is None and bengoue["coord"] == [13.68563, 0.95543]
    [other] = by_gn[2401828]
    assert other["source_ids"]["wikidata"] is None and height(other) == 946


@pytest.mark.skipif(not PEAKS_OUT.exists(), reason="Africa peaks not built")
def test_joined_to_the_record_at_wikidata_point(peaks):
    by_wd, by_gn = peaks
    # Piton Babet, a coastal summit at Saint-Joseph, was drawn at its GeoNames record 54 km away;
    # the record stays joined (whether it is another mountain is held for the owner).
    [babet] = by_wd["Q3389357"]
    assert babet["source_ids"]["geonames"] == 936162 and babet["coord"] == [55.6225, -21.3811]
    assert by_gn[936162] == [babet]
    # Piton Grande Anse: joined to GeoNames' Piton de Grande Anse, 27 m from Wikidata's point.
    [anse] = by_wd["Q2401144"]
    assert anse["coord"] == [55.5509, -21.37236]
    assert by_gn.get(13441963, [anse]) == [anse]


@pytest.mark.skipif(not ATLAS_OUT.exists(), reason="Atlas peaks not built")
def test_atlas_map_follows_the_same_entries():
    by_wd, _ = load(ATLAS_OUT)
    assert by_wd["Q3088347"][0]["coord"] == [-4.92694, 32.47778]
    assert by_wd["Q3321693"][0]["coord"] == [1.48361, 36.4517]
