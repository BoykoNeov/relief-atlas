"""Antarctica's first hand review of peaks, west sector (ADR 0016, stage 2): duplicate peaks and peaks drawn away
from their summit, west of 20° W (the Antarctic Peninsula and its islands, the Ellsworth Mountains, Marie Byrd Land).
Checked on the built output by source ID (no feature IDs asserted); skips when the map is not built."""

from __future__ import annotations

import json

import pytest

from pipeline.config import OUT

PEAKS_OUT = OUT / "antarctica" / "peaks.json"
MOUNTAINS_OUT = OUT / "antarctica" / "mountains.json"


@pytest.fixture(scope="module")
def index():
    if not PEAKS_OUT.exists():
        pytest.skip("Antarctica peaks not built")
    with PEAKS_OUT.open(encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture(scope="module")
def peaks(index):
    by = {}
    for p in index["peaks"]:
        for s, v in p["source_ids"].items():
            if v is not None:
                by.setdefault(f"{s}:{v}", []).append(p)
    return by


@pytest.fixture(scope="module")
def range_ids():
    if not MOUNTAINS_OUT.exists():
        pytest.skip("Antarctica ranges not built")
    with MOUNTAINS_OUT.open(encoding="utf-8") as f:
        return {m["name"]: m["id"] for m in json.load(f)["features"]}


def height(p):
    return p["facts"]["height_m"][0]["value"]


def names(index):
    return {p["name"] for p in index["peaks"]}


def test_mountains_merged_with_their_summits(index, peaks, range_ids):
    # Toney Mountain rises to 3,595 m at Richmond Peak (English Wikipedia); drawn at Richmond Peak's record.
    [toney] = peaks["wikidata:Q2441639"]
    assert toney["name"] == "Toney Mountain" and toney["coord"] == [-115.81667, -75.8] and height(toney) == 3595
    # Marks Peak is the main summit of Mount Hampton; drawn at Marks Peak's record, in the Executive Committee Range.
    [hampton] = peaks["wikidata:Q1422565"]
    assert hampton["name"] == "Mount Hampton" and hampton["coord"] == [-125.75, -76.5] and height(hampton) == 3325
    assert hampton["range"] == range_ids["Executive Committee Range"]
    assert index["ranges"][range_ids["Executive Committee Range"]]["highest_peaks"][1] == hampton["id"]
    assert not names(index) & {"Richmond Peak", "Marks Peak"}


def test_one_name_merged(index, peaks):
    # "Pico, Mount" and "Pico, monte" at one point are one peak.
    [pico] = peaks["geonames:6623261"]
    assert pico["coord"] == [-62.45, -64.16667] and "geonames:6624323" not in peaks and "wikidata:Q21473170" not in peaks
    # Stonethrow Ridge, twice in GeoNames; shown under its English name, not its item's "Mount Beazley".
    [ridge] = peaks["geonames:6626105"]
    assert ridge["name"] == "Stonethrow Ridge" and ridge["source_ids"]["wikidata"] == "Q21489980"
    assert "geonames:8521250" not in peaks


def test_not_peaks_dropped(peaks):
    # A crater, a glacier, a col, a headland, a ridge at another peak's point, and ranges filed with a height.
    gone = ["geonames:6624285", "wikidata:Q21472837", "geonames:6629471", "wikidata:Q5127484", "geonames:6629445",
            "wikidata:Q7588377", "wikidata:Q25248146", "geonames:6637961"]
    ranges = [6623917, 6623938, 6624419, 6625086, 6625644, 6625684, 6626624, 6626627, 6626935, 6627766, 6628165,
              6631222, 6631327, 6631608, 6632061, 6632392, 6632440, 6632641, 6634863, 6636079]
    for key in gone + [f"geonames:{g}" for g in ranges]:
        assert key not in peaks, key


def test_read_mountains_no_longer_among_the_shackleton_ranges_highest(index, range_ids):
    top = index["ranges"][range_ids["Shackleton Range"]]["highest_peaks"]
    by_id = {p["id"]: p for p in index["peaks"]}
    assert "Read Mountains" not in [by_id[i]["name"] for i in top]


def test_wrong_join_cut(peaks):
    # Great Needle Peak's item was joined by name to GeoNames' Helmet Peak, 2.1 km east; kept apart.
    [needle] = peaks["wikidata:Q5599616"]
    assert needle["source_ids"]["geonames"] is None and needle["coord"] == [-60.05417, -62.66972]
    [helmet] = peaks["geonames:6634770"]
    assert helmet["name"] == "Helmet Peak" and helmet["source_ids"]["wikidata"] == "Q8528039"


@pytest.mark.parametrize("key, coord", [
    ("wikidata:Q645451", [-135.825, -76.055]),       # Mount Berlin, the Flood Range's highest
    ("wikidata:Q1950776", [-85.86194, -78.41167]),   # Mount Tyree, at its item's point (4,853 m by Copernicus)
    ("wikidata:Q519736", [-85.72472, -78.46361]),    # Mount Shinn
    ("wikidata:Q6177653", [-86.1139, -78.2536]),     # Mount Viets
    ("wikidata:Q12716966", [-85.0194, -78.6961]),    # Mount Allen
    ("wikidata:Q6922311", [-84.7622, -78.7819]),     # Mount Mullen
    ("wikidata:Q678102", [-126.66667, -73.43333]),   # Mount Siple, by hand
    ("wikidata:Q358755", [-112.09987, -76.27285]),   # Mount Takahe, at Natural Earth's point
    ("wikidata:Q6485607", [-66.4833, -74.1667]),     # Lang Nunatak, GeoNames' point 14.7 km off
    ("wikidata:Q6721918", [-60.3961, -62.6972]),     # MacGregor Peaks, off Castellvi Peak's top
])
def test_peaks_drawn_on_their_summit(peaks, key, coord):
    [p] = peaks[key]
    assert p["coord"] == coord


def test_left_where_no_record_is_on_the_summit(peaks):
    # Mount Press: English Wikipedia's point lies 4 km from both records; left at GeoNames'.
    assert peaks["wikidata:Q6923035"][0]["coord"] == [-85.96667, -78.08333]
    # Mount Smart: English Wikipedia's coordinates (75°16′S 70°14′W) are GeoNames', not Wikidata's 51 km away.
    assert peaks["wikidata:Q24573506"][0]["coord"] == [-70.23713, -75.26338]
