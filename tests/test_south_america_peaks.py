"""South America's peaks drawn far from their Wikidata point (ADR 0012): reviewed placements, cuts and
merges in peak_overrides.yaml, checked on the built peaks.json. No ID numbers are asserted."""

from __future__ import annotations

import json

import pytest

from pipeline.config import OUT

PEAKS_OUT = OUT / "south_america" / "peaks.json"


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


@pytest.mark.skipif(not PEAKS_OUT.exists(), reason="South America peaks not built")
def test_drawn_at_wikidata_point_where_geonames_is_off_the_summit(peaks):
    by_wd, _ = peaks
    # GeoNames' Cerro Bonete stands 19.7 km off, on ground 880 m below the summit.
    [bonete] = by_wd["Q859712"]
    assert bonete["coord"] == [-68.75611, -28.01861]
    # Huachamacari: off at both points, Wikidata's nearer; joined to Tepuy Huachamakari.
    [huacha] = by_wd["Q5064930"]
    assert huacha["coord"] == [-65.75611, 3.84639] and "Q3518260" not in by_wd


@pytest.mark.skipif(not PEAKS_OUT.exists(), reason="South America peaks not built")
def test_links_to_another_mountain_of_the_same_name_are_cut(peaks):
    by_wd, by_gn = peaks
    # Cerro El Picacho (Santander) was drawn at a Cerro El Picacho in Boyacá, 182 km away.
    [picacho] = by_wd["Q23706207"]
    assert picacho["source_ids"]["geonames"] is None and picacho["coord"] == [-72.96886, 7.10789]
    assert by_gn[3776421][0]["source_ids"]["wikidata"] is None
    # Pico El Toro (4,755 m) is joined to the record at its point; the 3,600 m one 26 km away is apart.
    [toro] = by_wd["Q7191011"]
    assert toro["source_ids"]["geonames"] == 3753622 and height(toro) == 4755
    [other] = by_gn[3753789]
    assert other["source_ids"]["wikidata"] is None and height(other) == 3600
    # Cerro Ramada of the Cordillera de la Ramada, not Cerro Ramadas in Jujuy, 1,140 km north.
    [ramada] = by_wd["Q5064980"]
    assert ramada["source_ids"]["geonames"] == 3849119 and height(ramada) == 6384
    [jujuy] = by_gn[3849120]
    assert jujuy["source_ids"]["wikidata"] is None and jujuy["name"] == "Cerro Ramadas"


@pytest.mark.skipif(not PEAKS_OUT.exists(), reason="South America peaks not built")
def test_copies_found_on_the_way_are_merged_and_drawn_on_the_summit(peaks):
    by_wd, by_gn = peaks
    # Cerro Pintado: GeoNames' Colombian copy joined; drawn at the Venezuelan record on the summit.
    [pintado] = by_wd["Q257173"]
    assert pintado["coord"] == [-72.9051, 10.3362] and 3757989 not in by_gn
    # Ulla Qhaya drawn at GeoNames' Nevado Ulla Khaya, on a top of its height.
    [ulla] = by_wd["Q17776762"]
    assert ulla["coord"] == [-69.05256, -15.00578] and height(ulla) == 5617
    # Cerro Tacune and Takuni are one peak.
    [takuni] = by_wd["Q3513679"]
    assert takuni["source_ids"]["geonames"] == 3928104 and "Q31507152" not in by_wd
