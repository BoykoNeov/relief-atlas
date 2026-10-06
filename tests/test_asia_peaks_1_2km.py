"""Asia's peaks drawn 1 to 2 km from their Wikidata point (clean-up 2026-10-06): reviewed placements,
cuts and merges in peak_overrides.yaml, checked on the built peaks.json. No ID numbers are asserted."""

from __future__ import annotations

import json

import pytest

from pipeline.config import OUT

PEAKS_OUT = OUT / "asia" / "peaks.json"
pytestmark = pytest.mark.skipif(not PEAKS_OUT.exists(), reason="Asia peaks not built")


@pytest.fixture(scope="module")
def peaks():
    with PEAKS_OUT.open(encoding="utf-8") as f:
        index = json.load(f)
    by_wd, by_gn = {}, {}
    for p in index["peaks"]:
        by_wd.setdefault(p["source_ids"]["wikidata"], []).append(p)
        by_gn.setdefault(p["source_ids"]["geonames"], []).append(p)
    return index, by_wd, by_gn


def test_drawn_at_wikidata_point(peaks):
    _, by_wd, _ = peaks
    # Wikidata's point on the summit, GeoNames' off it.
    [semenov] = by_wd["Q20619813"]
    assert semenov["coord"] == [74.57166, 42.52116]
    [chaukhamba] = by_wd["Q5088154"]
    assert chaukhamba["coord"] == [79.29111, 30.74972]
    # No height: GeoNames' point rounded and on a slope, Wikidata's precise and on a top.
    [bala] = by_wd["Q27206518"]
    assert bala["coord"] == [75.9758, 42.6017]
    # Kūh-e Fāreghān at Natural Earth's point, the record of its stated height, on the summit.
    [fareghan] = by_wd["Q26875277"]
    assert fareghan["coord"] == [56.34998, 27.89008]
    # Gundai Mountain at its second GeoNames record, beside Wikidata's point.
    [gundai] = by_wd["Q15895145"]
    assert gundai["source_ids"]["geonames"] in (1677131, 1677132)
    assert abs(gundai["coord"][0] - 120.9625) < 0.001 and abs(gundai["coord"][1] - 23.5772) < 0.001


def test_left_where_the_rules_say(peaks):
    _, by_wd, _ = peaks
    # Kūh-e Goftāpol: another-named GeoNames record of its height stands at its Wikidata point.
    [goftapol] = by_wd["Q26900521"]
    assert goftapol["coord"] != [50.15028, 32.00944]
    # Mount Pueh: Wikidata's point is rounded to whole minutes, GeoNames' is on a top above the
    # stated height (ADR 0012 stage 9).
    [pueh] = by_wd["Q6923079"]
    assert pueh["coord"] != [109.68333, 1.8]


def test_wrong_links_cut(peaks):
    _, by_wd, by_gn = peaks
    # Bayduk is linked to GeoNames' Bayduk of 3,513 m, a top of its own 1.1 km away.
    [bayduk] = by_wd["Q21775192"]
    assert bayduk["source_ids"]["geonames"] is None and bayduk["coord"] == [70.718, 36.4108]
    [other] = by_gn[1427789]
    assert other["source_ids"]["wikidata"] is None
    # Two Kūh-e Chehel Cheshmeh items, 3.6 km apart, are two peaks.
    [first] = by_wd["Q26857404"]
    [second] = by_wd["Q26904662"]
    assert first["id"] != second["id"]


def test_nilgiri_himal_is_nilgiri_north(peaks):
    _, by_wd, by_gn = peaks
    [nilgiri] = by_wd["Q4135266"]
    assert nilgiri["source_ids"]["geonames"] == 6941658 and "Q20757633" not in by_wd
    # GeoNames' Nilgiri of 6,940 m is a peak of its own.
    [central] = by_gn[6941659]
    assert central["id"] != nilgiri["id"]


def test_duplicates_found_on_the_way(peaks):
    _, by_wd, _ = peaks
    # Çadır Dağı (GeoNames lists Artos Dağı among its names) joined to Mount Artos, at its point.
    [artos] = by_wd["Q6018069"]
    assert artos["source_ids"]["geonames"] == 320054 and artos["coord"] == [43.10657, 38.24631]
    assert "Q34823074" not in by_wd
    # Gunung Senggi and Mount Singai, one name spelt two ways.
    [singai] = by_wd["Q134331146"]
    assert singai["source_ids"]["geonames"] == 1734502 and "Q31762235" not in by_wd
    # Kentur Lokon and Lokon-Empung, the twin volcano named after it; Mount Monbetsu and Mombetsu-dake.
    assert "Q6668748" not in by_wd and len(by_wd["Q265585"]) == 1
    assert "Q31482305" not in by_wd and len(by_wd["Q6922234"]) == 1
