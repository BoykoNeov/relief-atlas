"""Duplicates among South America's lesser peaks (ADR 0012, clean-up of 2026-10-06): reviewed merges,
records kept apart and placements in peak_overrides.yaml, checked on the built peaks.json. No ID numbers
are asserted."""

from __future__ import annotations

import json

import pytest

from pipeline.config import OUT

PEAKS_OUT = OUT / "south_america" / "peaks.json"
pytestmark = pytest.mark.skipif(not PEAKS_OUT.exists(), reason="South America peaks not built")


@pytest.fixture(scope="module")
def peaks():
    with PEAKS_OUT.open(encoding="utf-8") as f:
        index = json.load(f)
    by_wd, by_gn = {}, {}
    for p in index["peaks"]:
        by_wd.setdefault(p["source_ids"]["wikidata"], []).append(p)
        by_gn.setdefault(p["source_ids"]["geonames"], []).append(p)
    return by_wd, by_gn


def heights(p):
    return [h["value"] for h in p["facts"].get("height_m", [])]


def test_quechua_item_merged_with_geonames_spanish_record(peaks):
    by_wd, by_gn = peaks
    # Waqullani (an item with articles) and GeoNames' Cerro Huacullani with its bot-made item: one peak.
    [waq] = by_gn[3939936]
    assert waq["source_ids"]["wikidata"] == "Q17779867" and waq["name"] == "Waqullani"
    assert heights(waq) == [5290, 5290]


def test_merge_far_from_geonames_point_is_drawn_on_the_summit(peaks):
    by_wd, _ = peaks
    # GeoNames' Cerro Pichupichu (rounded to whole minutes) lies 4.8 km south of Pichu Pichu's summit.
    [pichu] = by_wd["Q1641313"]
    assert pichu["source_ids"]["geonames"] == 3932373 and pichu["coord"] == [-71.24039, -16.44114]


def test_bot_item_with_a_model_height_is_dropped(peaks):
    _, by_gn = peaks
    # Cerro Zapalla's bot-made item carried GeoNames' model height (1,949 m) as a stated one.
    [zapallo] = by_gn[3867540]
    assert zapallo["name"] == "Cerro Zapallo" and heights(zapallo) == []
    assert 3867559 not in by_gn


def test_kept_apart(peaks):
    by_wd, by_gn = peaks
    # Qualified names: Cerro Lari and Cerro Lari Chico, 80 m apart.
    assert len(by_gn[3848981]) == 1 and len(by_gn[3848986]) == 1
    # Wayra Q'asa and Puka Q'asa: the name rule would join them through "Q'asa (Angaraes)".
    [wayra] = by_wd["Q20085611"]
    [puka] = by_wd["Q20085486"]
    assert wayra is not puka and puka["source_ids"]["geonames"] == 8679191
    # Held for the owner in stage 14, merged since (held-peaks, 2026-10-07: one name on one top): Kimsa Qullu
    # (4,624 m) and Cerro Quimsa Kkollu (4,551 m) at one point.
    assert by_wd["Q25104429"][0]["source_ids"]["geonames"] == 3906740
