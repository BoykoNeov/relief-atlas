"""River tracing and the rivers index (ADR 0006), smoke-tested on the Atlas region."""

from __future__ import annotations

import shutil

import geopandas as gpd
import pytest
import shapely
import yaml

from pipeline.config import load_region
from pipeline.features import rivers
from pipeline.features.ids import ID_FILE

REGION = load_region("atlas")
SOURCES = rivers.manifest()
needs_data = pytest.mark.skipif(
    not all(rivers.raw_file(SOURCES[s]).exists() for s in REGION["rivers"].values()),
    reason="river sources not fetched (pipeline/sources/fetch.py)",
)


def toy_network() -> rivers.Network:
    """   5 (area 30)   6 (area 40)
            \\          /
             3 (80)   4 (10)
               \\      /
                 2 (100)
                 |
                 1 (mouth)
    Each segment runs from (x, y) down to its downstream neighbour's start."""
    at = {1: (0, 0), 2: (0, 1), 3: (-1, 2), 4: (1, 2), 5: (-2, 3), 6: (0, 3)}
    down = {1: 0, 2: 1, 3: 2, 4: 2, 5: 3, 6: 3}
    area = {1: 110, 2: 100, 3: 80, 4: 10, 5: 30, 6: 40}
    end = {1: (0, -1), **{i: at[d] for i, d in down.items() if d}}
    segs = gpd.GeoDataFrame(
        {"HYRIV_ID": list(at), "NEXT_DOWN": [down[i] for i in at], "UPLAND_SKM": [area[i] for i in at]},
        geometry=[shapely.LineString([at[i], end[i]]) for i in at], crs="EPSG:4326",
    ).set_index("HYRIV_ID", drop=False)
    return rivers.Network(segs)


def test_upstream_follows_the_larger_branch():
    net = toy_network()
    assert net.upstream(1) == [1, 2, 3, 6]
    assert net.basin(3) == {3, 5, 6}


def test_source_point_pins_the_branch():
    net = toy_network()
    # The source lies on the smaller branch: the path goes there, not up the larger one.
    assert net.from_source(1, (0.99, 2.0)) == [1, 2, 4]
    line = net.line([1, 2, 4])
    assert line.coords[0] == (1, 2) and line.coords[-1] == (0, -1)  # drawn from source to mouth
    with pytest.raises(ValueError, match="km from the nearest segment"):
        net.from_source(1, (5, 5))
    # Only segments that drain to the mouth count: 4 is closest, but not upstream of 3.
    with pytest.raises(ValueError):
        net.from_source(3, (1, 2))


def test_snap_joins_a_tributary_to_its_river():
    main = shapely.LineString([(0, 0), (0, 1)])
    trib = shapely.LineString([(0.5, 0.5), (0.05, 0.5)])  # stops ~5 km short
    assert rivers.snap_to(trib, main).coords[-1] == (0, 0.5)
    far = shapely.LineString([(1, 0.5), (0.5, 0.5)])
    assert rivers.snap_to(far, main) == far


def test_label_without_english_follows_a_set_order_of_languages():
    # Not the order Wikidata lists the labels in, which changes between snapshots (ADR 0009 stage 6).
    assert rivers.label({"labels": {"ar": "وادي", "fr": "Oued Daoura", "es": "Uad Daura"}}) == "Oued Daoura"
    assert rivers.label({"labels": {"de": "Daura", "en": "Daoura River"}}) == "Daoura River"
    assert rivers.label({"labels": {}}) is None and rivers.label(None) is None


def test_display_name_must_come_from_the_items_labels():
    # A reviewed display name is one of the item's labels, or one with a trailing qualifier removed.
    mwenezi = {"labels": {"en": "Runde River", "fr": "Mwenezi (rivière)"}}
    assert rivers.checked_display_name("Mwenezi", mwenezi, "Q640970") == "Mwenezi"
    koko = {"labels": {"en": "Koko River, Rusizi District"}}
    assert rivers.checked_display_name("Koko River", koko, "Q15045847") == "Koko River"
    ruvubu = {"labels": {"en": "Rurubu River", "fr": "Rivière Ruvubu"}}   # a leading word for river
    assert rivers.checked_display_name("Ruvubu", ruvubu, "Q1499639") == "Ruvubu"
    with pytest.raises(ValueError, match="not a name"):
        rivers.checked_display_name("Mwenezi River", mwenezi, "Q640970")   # never made up


@pytest.fixture(scope="module")
def atlas(tmp_path_factory):
    id_file = tmp_path_factory.mktemp("ids") / "feature_ids.csv"
    shutil.copy(ID_FILE, id_file)
    before = id_file.read_bytes()
    index = rivers.build(REGION, id_file=id_file)
    return index, id_file.read_bytes() == before


@needs_data
def test_atlas_ids_already_committed(atlas):
    assert atlas[1], "Atlas build added IDs: run `python -m pipeline.features.rivers atlas` and commit feature_ids.csv"


@needs_data
def test_atlas_rivers(atlas):
    index, _ = atlas
    by_q = {r["source_ids"]["wikidata"]: r for r in index["rivers"]}
    # Tajo and Tejo (and a lake centreline) are one river under one Wikidata ID.
    assert len(by_q["Q14294"]["source_ids"]["ne"]) == 3
    # Every checked gap-fill entry is drawn, from HydroRIVERS, with its provenance.
    entries = rivers.gapfill_in(REGION, SOURCES)
    assert len(entries) == 32  # the Atlas's 12, 5 of Africa's stage 4 (Djedi, Noun, Saguia el-Hamra,
    # Sebaou, Zouzfana) and 15 of stage 5 (Guir, Saoura, N'Fis, Isser, Bou Sellam, Río de Oro, Sahel,
    # El-Abid, Macta, Mekerra, Mellah, Mellègue, Tafna, Ksob, Baht); the rest of Africa's are outside
    # its extent
    for e in entries:
        r = by_q[e["wikidata"]]
        assert r["geometry_source"] == "hydrorivers" and r["source_ids"]["hyriv"] == e["mouth"]
        assert r["checked"] == str(e["checked"])
    # Nesting: Wikidata mouths, and the gap-fill list's flows_into.
    assert by_q["Q3054242"]["parent"] == by_q["Q1129810"]["id"]  # Ouergha -> Sebou
    assert by_q["Q1156988"]["parent"] == by_q["Q486636"]["id"]   # Dadès -> Drâa
    assert by_q["Q3178492"]["parent"] == by_q["Q3358050"]["id"]  # Zouzfana -> Saoura (stage 5)
    assert by_q["Q3358019"]["parent"] == by_q["Q3358050"]["id"]  # Guir -> Saoura
    assert by_q["Q3304802"]["parent"] == by_q["Q3275040"]["id"]  # Mekerra -> Macta (flows_into)
    assert by_q["Q14764"]["id"] in by_q["Q14299"]["children"]    # Esla under Douro
    # Stated length first, the drawn line's length last.
    moulouya = by_q["Q1146608"]["facts"]["length_km"]
    assert moulouya[0] == {"value": 520, "source": "wikidata", "note": "Q1146608, P2043 length"}
    assert moulouya[-1]["source"] == "computed" and 400 < moulouya[-1]["value"] < 520
    ids = [r["id"] for r in index["rivers"]]
    assert len(ids) == len(set(ids)) == len(index["_geojson"]["features"])


@needs_data
def test_atlas_unchecked_rivers_are_left_out(tmp_path):
    entries = [{k: v for k, v in e.items() if k != "checked"} for e in rivers.gapfill_in(REGION, SOURCES)]
    gapfill = tmp_path / "gapfill.yaml"
    gapfill.write_text(yaml.safe_dump({"rivers": entries}, allow_unicode=True), encoding="utf-8")
    id_file = tmp_path / "ids.csv"
    shutil.copy(ID_FILE, id_file)
    index = rivers.build(REGION, id_file=id_file, gapfill_file=gapfill)
    assert index["stats"]["hydrorivers"] == 0
    assert len(index["stats"]["unchecked"]) == len(entries)
    assert all(r["geometry_source"] == "natural_earth" for r in index["rivers"])
