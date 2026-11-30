"""SOIUSA's Alpine units on the Europe map (ADR 0018, stage 2): the Dolomites' units built alone (a smoke test,
in place of the Atlas region, which has no Alps), the peaks' breadcrumb rule, and the built Europe map."""

from __future__ import annotations

import json
import shutil

import pytest
import shapely

from pipeline.config import OUT, load_region
from pipeline.features import gmba, soiusa
from pipeline.features.peaks import own_range

needs_snapshot = pytest.mark.skipif(not soiusa.SNAPSHOT.exists(),
                                    reason="SOIUSA not fetched (pipeline/sources/fetch.py soiusa_arpa)")
DOLOMITES = 31  # SOIUSA's section number
# GMBA's five Dolomites ranges (stage 1's links), by SOIUSA subsection.
DOLOMITES_GMBA = {"II/C-31.I": 15445, "II/C-31.II": 15448, "II/C-31.III": 15446, "II/C-31.IV": 15447,
                  "II/C-31.V": 15449}


@pytest.fixture(scope="module")
def dolomites():
    groups = soiusa.read()
    groups = groups[groups["section_no"] == DOLOMITES].reset_index(drop=True)
    links = {k: v for k, v in soiusa.load_links().items() if k.startswith("II/C-31.")}
    tolerance = load_region("europe")["soiusa"]["simplify_deg"]
    return groups, soiusa.map_units(groups, links, tolerance)


@needs_snapshot
def test_dolomites_units_and_nesting(dolomites):
    groups, units = dolomites
    by = {u.key: u for u in units}
    sgs = [u for u in units if u.kind == "supergroup"]
    gs = [u for u in units if u.kind == "group"]
    # 13 supergroups, none of a single group, so none dropped as a level; 49 groups (ADR 0018).
    assert (len(sgs), len(gs)) == (13, 49)
    assert set(by) == set(groups["key"]) | set(groups["supergroup"])
    for u in sgs:  # a subsection is its GMBA range: supergroups hang straight under it
        assert u.parent_gmba == DOLOMITES_GMBA[u.key.split("-")[0] + "-" + u.key.split("-")[1]]
        assert u.parent_key is None
    for u in gs:
        assert u.parent_gmba is None and by[u.parent_key].kind == "supergroup"
        assert u.gmba == by[u.parent_key].gmba
    assert by["II/C-31.III-A.1"].italian == "Gruppo di Sella"
    assert soiusa.countries(by["II/C-31.III-A.1"].geometry) == ["ITA"]


@needs_snapshot
def test_dolomites_outlines(dolomites):
    _, units = dolomites
    gs = [u for u in units if u.kind == "group"]
    # Drawn groups form one coverage; a supergroup's drawn outline is the union of its groups'.
    assert shapely.coverage_is_valid([u.drawn for u in gs])
    for sg in (u for u in units if u.kind == "supergroup"):
        kids = shapely.union_all([u.drawn for u in gs if u.parent_key == sg.key])
        assert shapely.symmetric_difference(kids, sg.drawn).area < 1e-9
    for u in gs:
        assert not u.drawn.is_empty and u.drawn.is_valid


def test_single_group_supergroup_is_not_a_level(monkeypatch):
    import geopandas as gpd

    box = shapely.box
    g = gpd.GeoDataFrame({
        "key": ["X/A-1.I-A.1", "X/A-1.I-A.2", "X/A-1.I-B.3"],
        "supergroup": ["X/A-1.I-A", "X/A-1.I-A", "X/A-1.I-B"], "subsection": ["X/A-1.I"] * 3,
        "supergroup_name": ["Two", "Two", "One"], "group_name": ["a", "b", "c"],
        "sg_letter": ["A", "A", "B"], "section_no": [1, 1, 1],
    }, geometry=[box(0, 0, 0.1, 0.1), box(0.1, 0, 0.2, 0.1), box(0.2, 0, 0.3, 0.1)], crs="EPSG:4326")
    units = {u.key: u for u in soiusa.map_units(g, {"X/A-1.I": {"gmba": 7}}, 0.001)}
    assert set(units) == {"X/A-1.I-A", "X/A-1.I-A.1", "X/A-1.I-A.2", "X/A-1.I-B.3"}  # no X/A-1.I-B
    assert (units["X/A-1.I-B.3"].parent_gmba, units["X/A-1.I-B.3"].parent_key) == (7, None)
    assert units["X/A-1.I-A.1"].parent_key == "X/A-1.I-A"
    with pytest.raises(ValueError, match="several SOIUSA subsections"):
        soiusa.map_units(g.assign(subsection=["X/A-1.I", "X/A-1.I", "X/A-1.II"]),
                         {"X/A-1.I": {"gmba": 7}, "X/A-1.II": {"gmba": 7}}, 0.001)


def test_peak_breadcrumb_rule():
    # GMBA A > SOIUSA a1 > a2; GMBA B (a neighbour, same level as A) > b1.
    parent = {"A": "top", "a1": "A", "a2": "a1", "B": "top", "b1": "B", "top": None}
    finer = {"a1", "a2", "b1"}
    assert own_range(["top", "A", "a1", "a2"], finer, parent) == "a2"
    # In A's group a1's overhang, standing in B: B decides, then B's units only.
    assert own_range(["top", "B", "a1"], finer, parent) == "B"
    assert own_range(["top", "B", "a1", "b1"], finer, parent) == "b1"
    # In an overhang outside every GMBA outline: the deepest SOIUSA unit.
    assert own_range(["a1", "a2"], finer, parent) == "a2"
    assert own_range([], finer, parent) is None
    # Without SOIUSA units: the deepest range, as before.
    assert own_range(["top", "A"], set(), parent) == "A"


@pytest.fixture(scope="module")
def europe():
    path = OUT / "europe" / "mountains.json"
    if not path.exists():
        pytest.skip("Europe not built")
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def test_europe_soiusa_units(europe):
    feats = {f["id"]: f for f in europe["features"]}
    units = [f for f in feats.values() if f["source_ids"].get("soiusa")]
    assert len(units) == 873 + 335 - 27  # groups, and supergroups of more than one group
    names = soiusa.load_names()
    for u in units:
        p = feats[u["parent"]]
        assert u["id"] in p["children"]
        assert u["level"] == p["level"] + 1
        assert u["soiusa_kind"] in ("supergroup", "group")
        assert u["name_checked"] == (u["source_ids"]["soiusa"] in names)
        if not u["name_checked"]:
            assert u["names"] == {"it": u["name"]} and u["tier"] is None
        assert u["facts"]["mapped_area_km2"][0]["note"].startswith("SOIUSA outline (ARPA Piemonte)")
    # Every GMBA Alpine range at the finest level has SOIUSA children (stage 1: 134 ranges).
    parents = {feats[u["parent"]]["id"] for u in units if not feats[u["parent"]]["source_ids"].get("soiusa")}
    assert len(parents) == 134
    sella = next(u for u in units if u["source_ids"]["soiusa"] == "II/C-31.III-A.1")
    assert feats[feats[sella["parent"]]["parent"]]["name"] == "Northwest Dolomites"
    klagenfurt = [u for u in units if u.get("note", "").startswith("SOIUSA leaves the Klagenfurt plain")]
    # ARPA's three groups, and the western supergroup; the eastern one holds one group, so is not a level.
    assert len(klagenfurt) == 3 + 1


def test_europe_peaks_follow_the_rule(europe):
    path = OUT / "europe" / "peaks.json"
    with path.open(encoding="utf-8") as f:
        peaks = json.load(f)
    feats = {f["id"]: f for f in europe["features"]}
    finer = {i for i, f in feats.items() if f["source_ids"].get("soiusa")}
    on = [p for p in peaks["peaks"] if p["range"] in finer]
    assert len(on) > 20000
    # A peak's breadcrumb runs through the GMBA range it stands in, so its SOIUSA unit's GMBA range
    # lists it among that range's peaks.
    sample = on[::500]
    for p in sample:
        r = p["range"]
        while r in finer:
            r = feats[r]["parent"]
        assert peaks["ranges"][r]["peaks"] > 0


def test_europe_build_is_reproducible(tmp_path):
    """The Europe map's mountain build, again: same features as the built file (slow, `SLOW`)."""
    built = OUT / "europe" / "mountains.json"
    if not built.exists():
        pytest.skip("Europe not built")
    ids = tmp_path / "feature_ids.csv"
    shutil.copy(gmba.ID_FILE, ids)
    index, geo = gmba.build(load_region("europe"), id_file=ids)
    assert ids.read_bytes() == gmba.ID_FILE.read_bytes(), "the build would add internal IDs"
    with built.open(encoding="utf-8") as f:
        assert json.loads(json.dumps(index, ensure_ascii=False)) == json.load(f)
    assert len(geo) == sum(f["type"] == "mountain_range" and f["in_region"] for f in index["features"])


def test_italian_labels_only_for_items_without_one(monkeypatch):
    """Europe's peaks: Italian is asked only for items with no label in the snapshot's languages (2026-11-30)."""
    from pipeline.sources import wikidata

    asked = []

    def fake(sparql):
        asked.append(sparql)
        return [{"item": "http://www.wikidata.org/entity/Q2", "lang": "it", "label": "Sasso"}]

    monkeypatch.setattr(wikidata, "query", fake)
    items = [{"qid": "Q1", "labels": {"de": "Stein"}}, {"qid": "Q2", "labels": {}}]
    assert wikidata.fallback_labels({"fallback_label_languages": ["it"]}, items) == 1
    assert "wd:Q2" in asked[0] and "wd:Q1" not in asked[0]
    assert items == [{"qid": "Q1", "labels": {"de": "Stein"}}, {"qid": "Q2", "labels": {"it": "Sasso"}}]
    assert wikidata.fallback_labels({}, items) == 0


def test_italian_only_peak_is_named():
    path = OUT / "europe" / "peaks.json"
    if not path.exists():
        pytest.skip("Europe not built")
    with path.open(encoding="utf-8") as f:
        peaks = {p["source_ids"]["wikidata"]: p for p in json.load(f)["peaks"] if p["source_ids"].get("wikidata")}
    assert peaks["Q3950704"]["name"] == "Sasso di Toanella"  # the Bosconero group's third highest
