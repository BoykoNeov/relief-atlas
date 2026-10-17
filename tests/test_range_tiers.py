"""Importance and difficulty tiers of mountain ranges (pipeline/features/range_tiers.py; ADR 0017, stage 2)."""

from __future__ import annotations

import json

import pytest

from pipeline.config import OUT, load_region
from pipeline.features import gmba, range_tiers
from pipeline.features.peaks import manifest
from pipeline.features.range_tiers import score

MAPS = ["atlas", "africa", "asia", "europe", "south_america", "north_america", "oceania", "antarctica"]


# --- the formula ----------------------------------------------------------------------------------

def test_tier_lines_by_wikipedias():
    assert score(30, 1.0, 4)[1] == 1
    assert score(29, 1.0, 4)[1] == 2
    assert score(10, 1.0, 4)[1] == 2
    assert score(9, 1.0, 4)[1] == 3
    assert score(0, 1.0, 4)[1] == 3
    assert score(None, 1.0, 4)[1] == 3


def test_more_wikipedias_rank_higher_and_area_only_breaks_ties():
    assert score(12, 10.0, 6)[0] > score(11, 20_000.0, 6)[0]
    assert score(12, 2000.0, 6)[0] > score(12, 1000.0, 6)[0]
    # The tie-break never moves a range across a tier line.
    assert score(29, 10_000_000.0, 4)[1] == 2
    assert score(9, 10_000.0, 4)[1] == 3
    assert score(None, 49_900.0, 4)[1] == 3  # the area counts for 9.98 Wikipedias


def test_area_and_depth_fall_back_but_never_reach_tier_1():
    # No item: 50,000 km² at level 4 or above counts as 10 Wikipedias; each level deeper halves it.
    assert score(None, 50_000.0, 4)[1] == 2
    assert score(None, 49_000.0, 4)[1] == 3
    assert score(None, 50_000.0, 3)[1] == 2
    assert score(None, 50_000.0, 5)[1] == 3
    assert score(None, 100_000.0, 5)[1] == 2
    assert score(None, 763_848.0, 2)[1] == 2  # East African Highlands
    # An item with almost no articles ranks by size too; a well-known item is not lowered by it.
    assert score(1, 300_000.0, 4) == score(None, 300_000.0, 4)
    assert score(40, 5.0, 8)[1] == 1


def feature(fid, level, area, in_region=True, support=None, name="X"):
    return {"id": fid, "type": "mountain_range", "name": name, "level": level, "in_region": in_region,
            "support": support, "facts": {"mapped_area_km2": [{"value": area}]} if in_region else {}}


def test_apply():
    feats = [feature("a", 1, 9e6, in_region=False), feature("p", 4, 1000.0), feature("c", 5, 900.0),
             feature("s1", 6, 10.0), feature("s2", 6, 12.0), feature("u", 5, 50.0, support="unnamed"),
             feature("n", 5, 120_000.0), feature("two", 5, 100.0)]
    linked = {"a": ["Q1"], "p": ["Q2"], "c": ["Q2"], "s1": ["Q3"], "s2": ["Q3"], "u": [], "n": [],
              "two": ["Q5", "Q6", "Q7"]}
    counts = {"Q1": {"sitelinks": 300, "wikipedias": 280}, "Q2": {"sitelinks": 60, "wikipedias": 50},
              "Q3": {"sitelinks": 14, "wikipedias": 12}, "Q5": {"sitelinks": 3, "wikipedias": 1},
              "Q6": {"sitelinks": 20, "wikipedias": 15}}
    range_tiers.apply(feats, linked, counts)
    by = {f["id"]: f for f in feats}
    # An ancestor outside the region: counts, but no importance or tier (never asked).
    assert (by["a"]["sitelinks"], by["a"]["wikipedias"], by["a"]["importance"], by["a"]["tier"]) == (300, 280, None, None)
    # One item on a range and its sub-range: the sub-range ranks by area and depth alone.
    assert by["p"]["tier"] == 1 and by["c"]["tier"] == 3 and by["c"]["wikipedias"] == 50
    # Siblings at one depth both keep it.
    assert by["s1"]["tier"] == by["s2"]["tier"] == 2
    # GMBA's unnamed filler is never asked.
    assert by["u"]["tier"] is None and by["u"]["importance"] is None
    assert by["n"]["sitelinks"] is None and by["n"]["tier"] == 2
    # Several items in GMBA's field: the best one counts; a QID without counts (deleted) is skipped.
    assert by["two"]["wikipedias"] == 15 and by["two"]["tier"] == 2


def test_read_counts_follows_redirects_and_skips_cebuano(tmp_path):
    snap = {"parameters": {"region": "x", "linked": ["Q1", "Q2", "Q3"]},
            "items": [{"qid": "Q1", "sitelinks": 4, "wikipedias": ["ceb", "en", "sv"]},
                      {"qid": "Q9", "sitelinks": 2, "wikipedias": ["de"]}],
            "redirects": {"Q2": "Q9"}, "missing": ["Q3"]}
    path = tmp_path / "ranges.json"
    path.write_text(json.dumps(snap), encoding="utf-8")
    sources = {"s": {"query": "fetch_ranges", "region": "x", "path": str(path)}}
    assert range_tiers.read_counts({"id": "x"}, sources) == {
        "Q1": {"sitelinks": 4, "wikipedias": 2}, "Q2": {"sitelinks": 2, "wikipedias": 1}}
    with pytest.raises(ValueError):
        range_tiers.read_counts({"id": "y"}, sources)


def test_gmba_fields_with_two_items_or_a_mark():
    assert gmba.linked_qids("https://www.wikidata.org/wiki/Q31757794 / Q31757785") == ["Q31757794", "Q31757785"]
    assert gmba.linked_qids("https://www.wikidata.org/wiki/Q477164*") == ["Q477164"]
    assert gmba.linked_qids(None) == []


# --- the built maps -------------------------------------------------------------------------------

def built(region: str) -> list[dict]:
    path = OUT / region / "mountains.json"
    if not path.exists():
        pytest.skip(f"{path} not built")
    with path.open(encoding="utf-8") as f:
        return json.load(f)["features"]


@pytest.mark.parametrize("region", MAPS)
def test_every_askable_range_has_a_tier(region):
    for f in built(region):
        assert {"sitelinks", "wikipedias", "importance", "tier"} <= set(f)
        if range_tiers.asked(f):
            assert f["tier"] in (1, 2, 3) and f["importance"] >= 0
        else:
            assert f["tier"] is None and f["importance"] is None


@pytest.mark.parametrize("region", MAPS)
def test_snapshot_covers_the_map(region):
    """Every item the built map links to is in the ranges snapshot (re-fetch it after a GMBA change)."""
    _, path = range_tiers.snapshot_path(load_region(region), manifest())
    if not path.exists():
        pytest.skip(f"{path} not fetched")
    with path.open(encoding="utf-8") as f:
        linked = set(json.load(f)["parameters"]["linked"])
    for f in built(region):
        for q in gmba.linked_qids(f["source_ids"].get("wikidata")):
            assert q in linked, (region, f["name"], q)


# Ranges a school atlas labels, and specialist ones, by their Wikidata items.
TIER_1 = {
    "atlas": ["Q130135"],                                   # Atlas Mountains
    "africa": ["Q130135", "Q183295", "Q319288"],            # Atlas Mountains, Drakensberg, Ethiopian Highlands
    "asia": ["Q5451", "Q35600", "Q5477", "Q5474"],          # Himalaya, Ural Mountains, Caucasus, Tian Shan
    "europe": ["Q1286", "Q12431", "Q35600", "Q1285"],       # Alps, Pyrenees, Ural Mountains, Apennines
    "south_america": ["Q5456"],                             # Andes
    "north_america": ["Q5463", "Q93332", "Q26777"],         # Rocky Mountains, Appalachians, Sierra Nevada
    "antarctica": ["Q319671"],                              # Transantarctic Mountains
}


@pytest.mark.parametrize("region", sorted(TIER_1))
def test_school_atlas_ranges_are_tier_1(region):
    by_qid = {f["source_ids"]["wikidata"]: f for f in built(region) if range_tiers.asked(f)}
    for q in TIER_1[region]:
        assert by_qid[q]["tier"] == 1, (region, by_qid[q]["name"])
