"""North America's peaks drawn away from their summit (ADR 0014, stage 13): reviewed placements, cuts
and merges in peak_overrides.yaml, checked on the built peaks.json. No ID numbers are asserted."""

from __future__ import annotations

import json

import pytest

from pipeline.config import OUT

PEAKS_OUT = OUT / "north_america" / "peaks.json"
pytestmark = pytest.mark.skipif(not PEAKS_OUT.exists(), reason="North America peaks not built")


@pytest.fixture(scope="module")
def peaks():
    with PEAKS_OUT.open(encoding="utf-8") as f:
        index = json.load(f)
    by_wd, by_gn = {}, {}
    for p in index["peaks"]:
        by_wd.setdefault(p["source_ids"]["wikidata"], []).append(p)
        by_gn.setdefault(p["source_ids"]["geonames"], []).append(p)
    return by_wd, by_gn


def height(p):
    return p["facts"]["height_m"][0]["value"]


def test_drawn_at_wikidata_point_where_it_is_on_the_summit(peaks):
    by_wd, _ = peaks
    # Steens Mountain: GeoNames' point is 5.6 km north, about 600 m below the summit.
    [steens] = by_wd["Q2335876"]
    assert steens["coord"] == [-118.57672, 42.63642] and height(steens) == 2956
    # Cerro Las Minas, Honduras's highest point: GeoNames' point is rounded to whole minutes.
    [minas] = by_wd["Q1055875"]
    assert minas["coord"] == [-88.68, 14.53417]


def test_wrong_links_to_namesakes_are_cut(peaks):
    by_wd, by_gn = peaks
    # Pinnacle Peak by Scottsdale was drawn at a Pinnacle Peak 180 km away, in the Organ Pipe area.
    [organ_pipe] = by_gn[5309156]
    assert organ_pipe["source_ids"]["wikidata"] is None and height(organ_pipe) == 758
    assert "Q7196306" not in by_wd  # the Scottsdale item's own point lies outside every range
    # Cornice Peak in the Rockies was linked to one in the Kitimat Ranges, 658 km away.
    [rockies] = by_wd["Q16951722"]
    assert rockies["source_ids"]["geonames"] == 5928039
    [kitimat] = by_gn[5928040]
    assert kitimat["source_ids"]["wikidata"] == "Q16951717"


def test_mountain_merged_with_its_summit(peaks):
    by_wd, by_gn = peaks
    # Hart Mountain's item is drawn at Warner Peak, its summit, not at GeoNames' Hart Mountain 7.5 km south.
    [hart] = by_wd["Q1587016"]
    assert hart["name"] == "Hart Mountain" and hart["source_ids"]["geonames"] == 5759253
    assert hart["coord"] == [-119.74162, 42.4596] and 5730426 not in by_gn
    # Rendezvous Mountain and Rendezvous Peak were two peaks at one point; one now, showing 3,331 m.
    [rdv] = by_wd["Q7312826"]
    assert rdv["name"] == "Rendezvous Mountain" and height(rdv) == 3331 and "Q7312830" not in by_wd


def test_left_where_the_point_looks_copied(peaks):
    by_wd, _ = peaks
    # Mount Cobb's Wikidata point is exactly Elkhorn Mountain's: not used, the peak stays at GeoNames'.
    [cobb] = by_wd["Q8527306"]
    assert cobb["coord"] == [-125.78622, 49.7496]


def test_band_2_to_3_km(peaks):
    by_wd, _ = peaks
    # Pico Duarte, the Caribbean's highest: drawn at Natural Earth's point, on the summit; Wikidata's
    # point is on Loma La Pelona, the neighbouring top.
    [duarte] = by_wd["Q783742"]
    assert duarte["coord"] == [-70.99808, 19.02288] and height(duarte) == 3101
    # Aspen Mountain: GeoNames' US record lies at the ground's height of its point, 2.9 km from the summit.
    [aspen] = by_wd["Q4807832"]
    assert aspen["coord"] == [-106.81974, 39.15135]
    # Mount Gandalf: Wikidata's point is 40 m from Mount Aragorn's; not used.
    [gandalf] = by_wd["Q22431624"]
    assert gandalf["coord"] == [-122.66941, 50.63303]


def test_band_1_to_2_km(peaks):
    by_wd, by_gn = peaks
    # Mount Hector, the Murchison Group's highest: off at both points, drawn at the nearer (Wikidata's).
    [hector] = by_wd["Q740274"]
    assert hector["coord"] == [-116.25944, 51.575] and hector["source_ids"]["geonames"] == 6081105
    # Border peaks listed by Canada and the United States are one peak, drawn at the record on the summit.
    [duff] = by_wd["Q22427281"]
    assert duff["source_ids"]["geonames"] == 5844888 and 6080578 not in by_gn and height(duff) == 2198
    [aylesworth] = by_wd["Q22414631"]
    assert 5844494 not in by_gn and aylesworth["coord"] == [-138.79611, 59.92472]
    # Mount Fraser is drawn at Simon Peak, its highest summit.
    [fraser] = by_wd["Q8530583"]
    assert "Q7519504" not in by_wd and height(fraser) == 3322
    # Slope rule: GeoNames' point rounded and on a slope, Wikidata's on a top.
    [pk] = by_wd["Q24829020"]
    assert pk["coord"] == [-37.04444, 66.19333] and "height_m" not in pk["facts"]


def test_band_1_to_2_km_left(peaks):
    by_wd, _ = peaks
    # Cerro Duan (no height): Wikidata's top is 6 m from GeoNames' Cerro Copal, another name; not moved.
    [duan] = by_wd["Q23743647"]
    assert duan["coord"] == [-83.78333, 9.85]
