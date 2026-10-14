"""North America's terrain review (ADR 0014): reviewed entries in terrain_overrides.yaml checked against a
build of the real data. Skips when the sources are not fetched or the GMBA step has not run. The build
writes to a copy of the ID file, so the test passes whether or not new IDs are committed yet."""

from __future__ import annotations

import shutil

import pytest

from pipeline.config import OUT, load_region
from pipeline.features import rivers, terrain
from pipeline.features.ids import ID_FILE
from pipeline.features.peaks import raw_file

SOURCES = rivers.manifest()
NORTH_AMERICA = load_region("north_america")

needs_terrain = pytest.mark.skipif(
    not all(raw_file(SOURCES[s]).exists()
            for s in ("ne_10m_regions_polys", "ne_10m_playas", "wikidata_terrain_north_america"))
    or not (OUT / "north_america" / "mountains.json").exists(),
    reason="North America terrain sources not fetched or GMBA step not run",
)


@pytest.fixture(scope="module")
def index(tmp_path_factory):
    id_file = tmp_path_factory.mktemp("ids") / "feature_ids.csv"
    shutil.copy(ID_FILE, id_file)
    return terrain.build(NORTH_AMERICA, id_file=id_file)


@pytest.fixture(scope="module")
def by_qid(index):
    return {f["source_ids"]["wikidata"]: f for f in index["features"] if f["source_ids"]["wikidata"]}


@needs_terrain
def test_not_landforms_are_left_out(index):
    qids = {f["source_ids"]["wikidata"] for f in index["features"]}
    # A 19th-century name, two neighbourhoods, a former river island, a flood-control work, an
    # electoral district's article on a plain's item.
    assert not qids & {"Q5598634", "Q3391022", "Q7989907", "Q5050170", "Q14691862", "Q5561153"}


@needs_terrain
def test_horn_plateau_drawn_once(index):
    horn = [f for f in index["features"] if f["name"] == "Horn Plateau"]
    assert len(horn) == 1
    assert horn[0]["outline"] and horn[0]["source_ids"]["wikidata"] == "Q22640775"


@needs_terrain
def test_kinds_fixed(index, by_qid):
    assert by_qid["Q1366782"]["type"] == "desert"           # Escalante Desert
    assert by_qid["Q49590580"]["type"] == "plateau"         # Fish Lake Hightop Plateau
    assert by_qid["Q49611327"]["type"] == "plateau"         # Uinkaret Plateau
    assert by_qid["Q2459429"]["type"] == "seasonal_lake"    # Tulare Lake
    laurentides = next(f for f in index["features"] if f["source_ids"]["ne"] == 1730072927)
    assert laurentides["type"] == "plateau"


@needs_terrain
def test_names_and_facts_fixed(index, by_qid):
    assert by_qid["Q3401280"]["name"] == "Sandhills"
    assert by_qid["Q27772329"]["name"] == "Mesa Central de Chiapas"
    lowlands = next(f for f in index["features"] if f["source_ids"]["ne"] == 1730073989)
    assert "ru" not in lowlands["names"] and "pt" not in lowlands["names"]   # Scotland's names
    assert "area_km2" not in by_qid["Q267267"]["facts"]     # Colorado Desert, 28 "km"
    assert "area_km2" not in by_qid["Q1045112"]["facts"]    # Carrizo Plain, the monument's area
    assert "elevation_m" not in by_qid["Q3648230"]["facts"]  # Red Desert, the settlement's height
    assert "Bolsón" in by_qid["Q1892075"]["note"]           # local word explained


@needs_terrain
def test_counts(index):
    assert index["stats"]["features"] == 159
    assert index["stats"]["outlined"] == 35


# --- the owner's decisions of 2026-10-14 on the questions the review held -----------------------------

@needs_terrain
def test_uplands_linked(index):
    by_ne = {f["source_ids"]["ne"]: f for f in index["features"] if f["source_ids"]["ne"]}
    superior, laurentides = by_ne[1159103705], by_ne[1730072927]
    assert superior["source_ids"]["wikidata"] == "Q59773599" and superior["name"] == "Superior Upland"
    assert laurentides["source_ids"]["wikidata"] == "Q15241934" and laurentides["name"] == "Laurentian Upland"
    assert laurentides["type"] == "plateau"


@needs_terrain
def test_white_sands_an_erg(index):
    white = next(f for f in index["features"] if f["source_ids"]["ne"] == 1730070773)
    assert white["source_ids"]["wikidata"] == "Q1200164"
    assert white["name"] == "White Sands" and white["type"] == "erg"


@needs_terrain
def test_playas_named_and_words_explained(index, by_qid):
    by_ne = {f["source_ids"]["ne"]: f for f in index["features"] if f["source_ids"]["ne"]}
    assert [by_ne[i]["name"] for i in (1159110859, 1159111205, 1159111219)] == [
        "Railroad Valley Playa", "Buena Vista Valley Playa", "Coal Valley Playa"]
    assert "Playa (Spanish" in by_ne[1159110859]["note"]
    assert "Llano is Spanish" in by_qid["Q1052758"]["note"]         # Llano Estacado
    assert "Mesa (Spanish" in by_qid["Q7108532"]["note"]            # Otero Mesa


@needs_terrain
def test_decided_points(index, by_qid):
    # The Desert of Maine, and two points far from their feature (Cariboo Plateau, Carson Desert).
    assert not by_qid.keys() & {"Q638681", "Q5039482", "Q5046926"}
    assert "Q3297566" in by_qid                                       # Carcross Desert kept
    assert by_qid["Q1062302"]["type"] == "plateau"                   # Channeled Scablands
