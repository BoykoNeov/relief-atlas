"""Asia's duplicate peaks below each range's five highest (clean-up 2026-10-06, at Africa's stage-3
reach, ADR 0009 stage 3): reviewed merges, drops, placements and names in peak_overrides.yaml, checked
on the built peaks.json. No ID numbers are asserted."""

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


needs_peaks = pytest.mark.skipif(not PEAKS_OUT.exists(), reason="Asia peaks not built")


@needs_peaks
def test_name_listed_twice_and_spellings_merged(peaks):
    _, by_wd, by_gn = peaks
    # Kaba-san (GeoNames) and Mount Kaba (Wikidata), one peak, drawn at Wikidata's point on the
    # summit: GeoNames' point is rounded to whole minutes.
    [kaba] = by_wd["Q11398693"]
    assert kaba["source_ids"]["geonames"] == 2112481 and kaba["coord"] == [140.143, 36.2974]
    # Kūh-e Khebr and GeoNames' unvowelled duplicate "Kwh khbr", under the romanised name.
    [khebr] = by_gn[6986856]
    assert khebr["name"] == "Kūh-e Khebr" and 6986901 not in by_gn
    # Mount Sanjō and Mount Ōmine, its other name.
    [omine] = by_wd["Q3695989"]
    assert omine["source_ids"]["geonames"] == 1852983


@needs_peaks
def test_records_that_are_not_peaks_dropped(peaks):
    _, by_wd, by_gn = peaks
    # A range at its peak's point (Tenshi Mountains), a pass (Ipponsugi Pass), a volcanic group
    # without a height (Tatun Volcano Group), a protected area, a forest reserve.
    for q in ("Q11442517", "Q11352773", "Q575665", "Q18391348", "Q25017802"):
        assert q not in by_wd, q
    assert 1738436 not in by_gn


@needs_peaks
def test_great_trango_tower_and_trango_tower(peaks):
    _, by_wd, _ = peaks
    # Great Trango Tower joins GeoNames' Great Trango and is drawn at its point (Copernicus 6,075 m at
    # most within 300 m; Wikidata's point, rounded to whole minutes, 5,706 m). Trango Tower, which the
    # name rule had joined to it, is a peak of its own.
    [great] = by_wd["Q1544371"]
    assert great["source_ids"]["geonames"] == 12534298
    [trango] = by_wd["Q2448735"]
    assert trango["id"] != great["id"]


@needs_peaks
def test_held_pair_merged(peaks):
    _, by_wd, by_gn = peaks
    # One name at one point, heights more than 40 m apart: held for the owner in stage 11, merged since
    # (held-peaks, 2026-10-07: one name on one top).
    [agepsta] = by_wd["Q2355881"]
    [gora] = by_gn[584028]
    assert agepsta["id"] == gora["id"]
