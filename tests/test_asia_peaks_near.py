"""Asia's peaks drawn 2 to 3 km from their Wikidata point (ADR 0010): reviewed placements, cuts and merges
in peak_overrides.yaml, checked on the built peaks.json. No ID numbers are asserted."""

from __future__ import annotations

import json

import pytest

from pipeline.config import OUT

PEAKS_OUT = OUT / "asia" / "peaks.json"


@pytest.fixture(scope="module")
def peaks():
    with PEAKS_OUT.open(encoding="utf-8") as f:
        index = json.load(f)
    by_wd, by_gn = {}, {}
    for p in index["peaks"]:
        by_wd.setdefault(p["source_ids"]["wikidata"], []).append(p)
        by_gn.setdefault(p["source_ids"]["geonames"], []).append(p)
    return index, by_wd, by_gn


@pytest.mark.skipif(not PEAKS_OUT.exists(), reason="Asia peaks not built")
def test_drawn_at_wikidata_point(peaks):
    _, by_wd, _ = peaks
    # Api: GeoNames' point is 2 km off, on ground 1,370 m below the summit.
    [api] = by_wd["Q4779782"]
    assert api["coord"] == [80.92972, 30.00528]
    # Pik Fikkera drawn at its item's point, joined there with Fikker Peak, a second item.
    [fikkera] = by_wd["Q31473701"]
    assert fikkera["coord"] == [72.38349, 38.56786] and "Q108741247" not in by_wd


@pytest.mark.skipif(not PEAKS_OUT.exists(), reason="Asia peaks not built")
def test_doi_mae_tho_is_doi_lang_ka(peaks):
    index, by_wd, by_gn = peaks
    # Doi Mae Tho is joined to GeoNames' Doi Lang Ka at its point; GeoNames' Doi Mae Tho of 1,767 m,
    # a top of its own, is a peak apart. Doi Mae Tho stays its range's highest point.
    [doi] = by_wd["Q5288594"]
    assert doi["source_ids"]["geonames"] == 1152439
    [other] = by_gn[1116793]
    assert other["source_ids"]["wikidata"] is None
    assert any(r["highest_point"] == doi["id"] for r in index["ranges"].values())


@pytest.mark.skipif(not PEAKS_OUT.exists(), reason="Asia peaks not built")
def test_summits_joined_to_their_mountain(peaks):
    _, by_wd, by_gn = peaks
    # Mount Tai and GeoNames' Yuhuang Ding, its summit; drawn at the Yuhuang Ding item's point.
    [tai] = by_wd["Q216059"]
    assert tai["coord"] == [117.1033, 36.2642] and 1785844 not in by_gn
    # Iyang-Argapura and Mountain Argopuro, its summit, drawn at GeoNames' Gunung Argopuro;
    # its link to Gunung Semen is cut.
    [iyang] = by_wd["Q2549314"]
    assert iyang["source_ids"]["geonames"] == 1651242 and "Q2860906" not in by_wd
    assert by_gn[1627838][0]["source_ids"]["wikidata"] is None
