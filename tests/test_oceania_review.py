"""Oceania's first hand review (ADR 0015, stage 2): duplicate peaks, peaks drawn away from their summit,
Natural Earth's river lines. Checked on the built outputs by source ID (no feature IDs asserted), plus the
two rules the river review added to rivers.py. The checks against built files skip when not built."""

from __future__ import annotations

import json

import geopandas as gpd
import pytest
import shapely

from pipeline.config import OUT
from pipeline.features import rivers

PEAKS_OUT = OUT / "oceania" / "peaks.json"
RIVERS_OUT = OUT / "oceania" / "rivers.json"
TERRAIN_OUT = OUT / "oceania" / "terrain.json"


@pytest.fixture(scope="module")
def peaks():
    if not PEAKS_OUT.exists():
        pytest.skip("Oceania peaks not built")
    with PEAKS_OUT.open(encoding="utf-8") as f:
        index = json.load(f)
    by = {}
    for p in index["peaks"]:
        for s, v in p["source_ids"].items():
            if v is not None:
                by.setdefault(f"{s}:{v}", []).append(p)
    return by


@pytest.fixture(scope="module")
def river_index():
    if not RIVERS_OUT.exists():
        pytest.skip("Oceania rivers not built")
    with RIVERS_OUT.open(encoding="utf-8") as f:
        return {r["source_ids"]["wikidata"] or r["name"]: r for r in json.load(f)["rivers"]}


@pytest.fixture(scope="module")
def terrain():
    if not TERRAIN_OUT.exists():
        pytest.skip("Oceania terrain not built")
    with TERRAIN_OUT.open(encoding="utf-8") as f:
        return json.load(f)["features"]


def height(p):
    return p["facts"]["height_m"][0]["value"]


def test_mountains_merged_with_their_summits(peaks):
    # Mauna Kea and Puʻuwēkiu, its summit cone, are one peak, drawn at the cone; Puʻukea stays.
    [kea] = peaks["wikidata:Q131230"]
    assert kea["name"] == "Mauna Kea" and kea["coord"] == [-155.46809, 19.82053] and "wikidata:Q49065649" not in peaks
    assert peaks["wikidata:Q49065236"][0]["name"] == "Puʻukea"
    # Haleakalā and Puʻu ʻUlaʻula; Natural Earth's point 3.5 km off joins them.
    [hale] = peaks["wikidata:Q515719"]
    assert hale["source_ids"]["ne"] == 1159107925 and hale["source_ids"]["geonames"] in (5853466, 5855405)
    assert {h["note"] for h in hale["facts"]["height_m"]} >= {"GeoNames 5853466, elevation", "GeoNames 5855405, elevation"}
    # Mount Buffalo is drawn at The Horn, its highest peak.
    [buffalo] = peaks["wikidata:Q16895397"]
    assert buffalo["name"] == "Mount Buffalo" and height(buffalo) == 1723 and "geonames:8578534" not in peaks


def test_one_peak_under_several_names(peaks):
    # Dual names confirmed by Wikidata or English Wikipedia.
    assert peaks["wikidata:Q2612082"][0]["name"] == "St Mary Peak" and "geonames:8168406" not in peaks
    assert "geonames:8166231" in peaks  # Aliwanyiwanyinya, another name at Woodroffe's rounded point, stays
    [coree] = peaks["wikidata:Q6920253"]
    assert coree["coord"] == [148.80855, -35.30837] and height(coree) == 1421   # Coree Mountain's record, on the summit
    assert "geonames:8167429" not in peaks and "geonames:2170345" not in peaks or peaks["geonames:2170345"] == [coree]
    # Mount Obree, not "Ghost Mountain" (the servicemen's name); Mont Puke with Natural Earth's "Mont Singavi".
    assert peaks["wikidata:Q5557117"][0]["name"] == "Mount Obree"
    assert peaks["wikidata:Q1549756"][0]["source_ids"]["ne"] == 1159107985 and height(peaks["wikidata:Q1549756"][0]) == 524
    # GeoNames lists the Marianas' volcanoes under descriptive names: one peak each.
    assert "geonames:7778855" not in peaks and "geonames:12104432" not in peaks   # Mount Pagan
    # Names GeoNames links, the English name shown.
    assert peaks["geonames:8165472"][0]["name"] == "Governor Mountain"
    assert peaks["geonames:8165500"][0]["name"] == "Mount Lambie"


def test_held_merges_decided(peaks):
    # The owner's decision on stage 2's held pairs: merged as recommended, each drawn at the record
    # nearer the top; Pago and Witori stay apart.
    [kurow] = peaks["wikidata:Q30508499"]
    assert kurow["name"] == "Mount Kurow" and "wikidata:Q125866095" not in peaks and height(kurow) == 2015
    for item, gone, coord in (("Q21904737", "wikidata:Q21940829", [145.92999, -42.04]),     # Pyramid Hill
                              ("Q21898843", "wikidata:Q21960705", [144.95095, -41.39895]),  # West Bluff
                              ("Q21919403", "wikidata:Q21961158", [153.21585, -28.54039]),  # Blue Knob
                              ("Q21918995", "geonames:2175491", [150.9346, -31.9485]),      # The Black Mountain
                              ("Q21922250", "wikidata:Q21941299", [145.33333, -16.55])):    # Mount Perseverance
        [p] = peaks[f"wikidata:{item}"]
        assert item != "Q21904737" or p["name"] == "Pyramid Mountain"
        assert p["coord"] == coord and gone not in peaks, item
    assert peaks["wikidata:Q1165152"] != peaks["wikidata:Q23925896"]   # Pago, Witori


def test_not_peaks_dropped(peaks):
    for key in ("wikidata:Q18399360", "wikidata:Q4066158", "geonames:7778894", "geonames:8167787",
                "wikidata:Q4976219", "ne:1159106725"):
        assert key not in peaks, key


def test_peaks_drawn_on_their_summit(peaks):
    # Mount Bosavi: GeoNames' point is 3.5 km off and 1,100 m low; Wikidata's is on the summit.
    [bosavi] = peaks["wikidata:Q1297541"]
    assert bosavi["coord"] == [142.82667, -6.61417] and height(bosavi) == 2507
    # Temetiu shows GeoNames' 1,213 m, which Copernicus supports, not Wikidata's 1,190 m.
    assert height(peaks["wikidata:Q1130928"][0]) == 1213


def test_wrong_links_cut(peaks):
    # Mount Eden on the Auckland Islands was linked to Auckland's Maungawhau (196 m), 1,670 km away.
    [eden] = peaks["geonames:2191459"]
    assert eden["source_ids"]["wikidata"] is None and "height_m" not in eden["facts"]
    assert "wikidata:Q19875408" not in peaks
    # The two Mount Buggerys' links were crossed.
    assert peaks["geonames:8166746"][0]["source_ids"]["wikidata"] == "Q17986145"
    assert peaks["geonames:8166747"][0]["source_ids"]["wikidata"] == "Q6919899"


def test_river_links_and_cuts(river_index):
    r = river_index
    # The Avon is cut off Natural Earth's "Avon" line, drawn as the Swan; the Comet off the Mackenzie;
    # the Waterhouse off the Roper; the upper Barwon off the Darling, the lower Macintyre off the Barwon.
    assert r["Q791295"]["parent"] == r["Q1137387"]["id"]
    assert r["Q911313"]["parent"] == r["Q1559088"]["id"] and r["Q2552558"]["parent"] == r["Q743160"]["id"]
    assert 1159128253 in r["Q809666"]["source_ids"]["ne_pieces"] and 1159127961 in r["Q123317"]["source_ids"]["ne_pieces"]
    assert 1746287225 in r["Q971590"]["source_ids"]["ne_pieces"]
    # Relinks: Dumaresq (not the Weir), the Canterbury Ōhau (not Horowhenua's), Southland's Waiau.
    assert r["Q582054"]["parent"] == r["Q123317"]["id"] and "Q2556345" not in r and "Q7080633" not in r
    assert "Q7080632" in r and 1159129275 in r["Q1048696"]["source_ids"]["ne"]
    assert 1159129657 in r["Q2033279"]["source_ids"]["ne"]   # the Waitaki through Lake Benmore
    # Lake centrelines across Taupō and Manapouri dropped.
    assert 1159129609 not in r["Q1048219"]["source_ids"]["ne"] and 1159129267 not in r["Q1048696"]["source_ids"]["ne"]
    # The Baliem, linked; Wikidata's 70 km is hidden, with a note.
    baliem = r["Q7942747"]
    assert [x["source"] for x in baliem["facts"]["length_km"]] == ["computed"] and "70 km" in baliem["note"]


def test_split_on_a_repeated_id_cuts_only_the_row_it_lies_on():
    ne = gpd.GeoDataFrame({"ne_id": [7, 7], "wikidataid": ["Q1", "Q1"], "name": ["R", "R"], "scalerank": [6, 6],
                           "min_zoom": [5.0, 5.0]},
                          geometry=[shapely.LineString([(0, 0), (1, 0), (2, 0)]),
                                    shapely.LineString([(10, 0), (11, 0)])], crs="EPSG:4326")
    entry = {"ne_id": 7, "name": "Upper", "at": [1.0, 0.0], "piece": [0.0, 0.0], "wikidata": "Q2"}
    out = rivers.apply_splits(ne, {7: [entry]})
    assert sorted(out["wikidataid"]) == ["Q1", "Q1", "Q2"]
    assert [round(g.length, 6) for g in out[out["wikidataid"] == "Q1"].geometry] == [1.0, 1.0]
    far = {**entry, "at": [5.0, 0.0], "piece": [5.0, 0.0]}
    with pytest.raises(ValueError, match="lies on 0 of them"):
        rivers.apply_splits(ne, {7: [far]})


def test_hide_facts_leaves_out_a_stated_value_and_stops_when_stale():
    facts = {"length_km": [{"value": 70, "source": "wikidata"}, {"value": 396, "source": "computed"}]}
    rivers.hide_facts(facts, {"hide": {"length_km": [70]}}, "Baliem")
    assert facts == {"length_km": [{"value": 396, "source": "computed"}]}
    with pytest.raises(ValueError, match="no longer states"):
        rivers.hide_facts({"length_km": [{"value": 80, "source": "wikidata"}]}, {"hide": {"length_km": [70]}}, "Baliem")


def test_terrain_review(terrain):
    # Stage 3 (ADR 0015): plains, plateaus and deserts.
    by_wd = {}
    for f in terrain:
        by_wd.setdefault(f["source_ids"]["wikidata"], []).append(f)
    # The Barkly Tableland and the Kimberley Plateau are drawn once, as Natural Earth's outline.
    for q, ne in (("Q2671409", 1730071987), ("Q3576688", 1730072967)):
        [f] = by_wd[q]
        assert f["outline"] and f["source_ids"]["ne"] == ne and f["countries"] == ["Australia"]
    # Outlines linked: the Darling Downs, and the Fortescue Marshes (not "Fortescue Plains", a salt flat still).
    assert by_wd["Q1166361"][0]["type"] == "plain" and by_wd["Q1166361"][0]["outline"]
    [marsh] = by_wd["Q24185321"]
    assert marsh["name"] == "Fortescue Marshes" and marsh["type"] == "chott" and marsh["names"] == {"en": "Fortescue Marshes"}
    assert by_wd["Q381050"][0]["name"] == "Nullarbor Plain"
    # The Ninety Mile Desert's points lie in Victoria, 350 km off: not drawn (owner's decision).
    assert "Q16886712" not in by_wd
    # Summit heights stated as plateau heights are hidden, with a note.
    for q in ("Q190309", "Q5599740"):
        [f] = by_wd[q]
        assert "elevation_m" not in f["facts"] and "so it is not shown" in f["note"]
    # Kept by the owner, with a note: the Great Artesian Basin and the Tirari-Sturt ecoregion.
    assert "underground water basin" in by_wd["Q656985"][0]["note"]
    assert "WWF ecoregion" in by_wd["Q7809139"][0]["note"]
