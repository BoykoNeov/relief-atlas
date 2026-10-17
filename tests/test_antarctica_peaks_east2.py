"""Antarctica's first hand review of peaks, east sector 2 (75° E to 180°; ADR 0016, stage 2): duplicate peaks
and peaks drawn more than 1 km from their Wikidata point. Checked on the built output by source ID (no feature
IDs asserted); skips when the map is not built."""

from __future__ import annotations

import json

import pytest

from pipeline.config import OUT
from pipeline.features.peaks import distance_m, manifest, raw_file, read_wikidata

PEAKS_OUT = OUT / "antarctica" / "peaks.json"


@pytest.fixture(scope="module")
def index():
    if not PEAKS_OUT.exists():
        pytest.skip("Antarctica peaks not built")
    with PEAKS_OUT.open(encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture(scope="module")
def peaks(index):
    """Peaks by every source ID they carry ('geonames:123', 'wikidata:Q1')."""
    by = {}
    for p in index["peaks"]:
        for s, v in p["source_ids"].items():
            if v is not None:
                by.setdefault(f"{s}:{v}", []).append(p)
    return by


@pytest.fixture(scope="module")
def items():
    """The Wikidata snapshot's items by QID."""
    src = manifest()["wikidata_peaks_antarctica"]
    if not raw_file(src).exists():
        pytest.skip("Antarctica Wikidata snapshot not fetched")
    return {it["qid"]: it for it in read_wikidata(src)}


def notes(p):
    return {h["note"] for h in p["facts"].get("height_m", [])}


def height(p):
    return p["facts"]["height_m"][0]["value"]


def test_one_peak_under_two_records(peaks, index):
    # Gora Sumgina and the item "Jiangjun Feng", its Chinese name (German Wikipedia), at one point.
    [sumgina] = peaks["wikidata:Q21472906"]
    assert "Jiangjun Feng" in sumgina["names"].values()
    assert not any(p["names"].get("de") == "Jiangjun Feng" and p is not sumgina for p in index["peaks"])
    # Bullfinch Ridge, also spelt Bulfinch; Mount Longhurst, also misspelt Longburst.
    assert peaks["wikidata:Q21476264"][0]["name"] == "Bullfinch Ridge"
    assert not any(p["name"] == "Bulfinch Ridge" for p in index["peaks"])
    [longhurst] = peaks["wikidata:Q6921881"]
    assert longhurst["name"] == "Mount Longhurst" and height(longhurst) == 2845
    assert "GeoNames 6637143, elevation" in notes(longhurst)
    assert "wikidata:Q21489568" not in peaks


def test_mountains_merged_with_their_summits(peaks, index):
    # Mulgrew Nunatak and Peter Crest, its summit, drawn at Peter Crest.
    [mulgrew] = peaks["wikidata:Q6933980"]
    assert mulgrew["name"] == "Mulgrew Nunatak" and mulgrew["coord"] == [157.95, -79.65]
    assert "GeoNames 6629132, elevation" in notes(mulgrew) and "wikidata:Q7173450" not in peaks
    # The Fang with Fang Ridge, Mount Kathleen with Ebony Ridge, Mount Swinford with Stone Ridge (drawn at Swinford).
    assert peaks["wikidata:Q7733372"][0]["name"] == "The Fang"
    names = {p["name"] for p in index["peaks"]}
    assert not names & {"Fang Ridge", "Ebony Ridge", "Stone Ridge"}
    [kathleen] = peaks["wikidata:Q6921603"]
    assert kathleen["name"] == "Mount Kathleen" and height(kathleen) == 900
    [swinford] = peaks["wikidata:Q6923965"]
    assert swinford["name"] == "Mount Swinford" and swinford["coord"] == [161.9, -77.26667]
    assert "wikidata:Q21475736" not in peaks


def test_ridges_at_their_peaks_point_are_one_peak(peaks):
    # Owner's decision (2026-10-17): a ridge listed at exactly its peak's point is one peak, named after the peak.
    # The ridge's item has more sitelinks, so it is the peak's Wikidata ID; the Thumb's GeoNames record (with its
    # height) is its GeoNames ID; the name entry keeps the Thumb's name.
    [thumb] = peaks["geonames:6621959"]
    assert thumb["name"] == "Devils Thumb" and height(thumb) == 245 and peaks["wikidata:Q5267442"] == [thumb]
    assert "wikidata:Q21470791" not in peaks and "geonames:6632083" not in peaks
    [friedmann] = peaks["wikidata:Q5503701"]
    assert friedmann["name"] == "Friedmann Peak" and peaks.get("geonames:6635997", [friedmann]) == [friedmann]
    [hayton] = peaks["wikidata:Q6921099"]
    assert hayton["name"] == "Mount Hayton" and height(hayton) == 2240
    assert peaks.get("geonames:6630741", [hayton]) == [hayton]


def test_ranges_groups_and_a_formation_are_not_peaks(peaks, index):
    names = {p["name"] for p in index["peaks"]}
    for n in ["Wilkniss Mountains", "Darwin Mountains", "Grosvenor Mountains", "Lashly Mountains",
              "Marshall Mountains", "Helicopter Mountains", "The Pleiades", "Inland Forts", "Hanson Formation"]:
        assert n not in names, n
    for k in ["wikidata:Q3298150", "wikidata:Q6034779", "wikidata:Q2768686", "geonames:6623375", "geonames:6635441"]:
        assert k not in peaks, k
    # Mount Atlas, The Pleiades' highest, and Mick Peak, at the Helicopter Mountains' point, stay.
    assert height(peaks["wikidata:Q6919517"][0]) == 3040
    assert peaks["wikidata:Q21490130"][0]["name"] == "Mick Peak"


def test_mount_cerberus_named(peaks):
    # Wikidata's English label for it is "Mount Young (Alaska)", a mistake.
    assert peaks["geonames:6621726"][0]["name"] == "Mount Cerberus"


@pytest.mark.parametrize("qid, point", [
    ("Q1950619", 1),   # Mount Nansen, GeoNames' point 13.7 km off on the ice sheet
    ("Q6920389", 1),   # Mount Deakin, GeoNames' point on another mountain 10.4 km off
    ("Q21489529", 1),  # Low Nunatak
    ("Q5377463", 1),   # Engebretson Peak
    ("Q6922481", 1),   # Mount Odishaw
    ("Q3321699", 1),   # Mount Bird
    ("Q6919867", 1),   # Mount Brooke
    ("Q25204002", 2),  # Mount Saga, at Wikidata's second point, by Hetha Peak in the Asgard Range
    ("Q6920859", 1),   # Mount Garan, by the slope rule
])
def test_drawn_at_wikidata_point(peaks, items, qid, point):
    [p] = peaks[f"wikidata:{qid}"]
    assert distance_m(p["coord"], items[qid]["coords"][point - 1]) < 5


def test_peaks_left_on_their_record(peaks):
    # Already on the summit by Copernicus GLO-30, though Wikidata's point lies far off.
    assert peaks["wikidata:Q188982"][0]["coord"] == [167.14755, -77.53093]   # Mount Erebus, GeoNames' point
    assert peaks["wikidata:Q739945"][0]["coord"] == [164.69973, -74.34992]   # Mount Melbourne
    assert peaks["wikidata:Q7854414"][0]["coord"] == [169.91667, -72.53333]  # Mount Vernon Harcourt

