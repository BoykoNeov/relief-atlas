"""Europe's terrain review (clean-up of 2026-10-06): the stricter rule for named points and the reviewed
entries in terrain_overrides.yaml, checked against a build of the real data. Skips when the sources are
not fetched or the GMBA step has not run."""

from __future__ import annotations

import shutil

import pytest

from pipeline.config import OUT, load_region
from pipeline.features import rivers, terrain
from pipeline.features.ids import ID_FILE
from pipeline.features.peaks import raw_file

SOURCES = rivers.manifest()
EUROPE = load_region("europe")

needs_terrain = pytest.mark.skipif(
    not all(raw_file(SOURCES[s]).exists() for s in ("ne_10m_regions_polys", "ne_10m_playas", "wikidata_terrain_europe"))
    or not (OUT / "europe" / "mountains.json").exists(),
    reason="Europe terrain sources not fetched or GMBA step not run",
)


@pytest.fixture(scope="module")
def index(tmp_path_factory):
    id_file = tmp_path_factory.mktemp("ids") / "feature_ids.csv"
    shutil.copy(ID_FILE, id_file)
    return terrain.build(EUROPE, id_file=id_file)


@pytest.fixture(scope="module")
def by_qid(index):
    return {f["source_ids"]["wikidata"]: f for f in index["features"] if f["source_ids"]["wikidata"]}


def test_europe_asks_for_a_real_wikipedia_article():
    assert EUROPE["terrain"]["min_wikipedias"] == 1


@needs_terrain
def test_points_with_only_a_bot_article_are_left_out(index, by_qid):
    # Each has a Cebuano bot article and a Commons category as its only sitelinks.
    left_out = {"Q23984630", "Q27007177", "Q31679695"}   # Llanos de Líbar, Fellaheiði, Hautes Chaumes of Moussey
    assert set(index["stats"]["points_left_out_few_wikipedias"]) == left_out
    assert not left_out & by_qid.keys()


@needs_terrain
def test_not_landforms_or_drawn_as_peaks_are_left_out(by_qid):
    # A reservoir, a rock formation, a village; three mountains already drawn as peaks.
    assert not by_qid.keys() & {"Q680976", "Q4478604", "Q3085789", "Q3365602", "Q106493477", "Q21734976"}


@needs_terrain
def test_karst_plateaus_classed_as_plains(by_qid):
    for q in ("Q11818223", "Q12030043"):   # Dolný vrch, Koniarska planina
        assert by_qid[q]["type"] == "plateau"
        assert "Wikidata classes this as a plain" in by_qid[q]["note"]


@needs_terrain
def test_names_fixed(index, by_qid):
    assert by_qid["Q140346816"]["name"] == "Ostrauer Scheibe"
    assert by_qid["Q4894891"]["name"] == "Plain of Vic"
    assert by_qid["Q3902082"]["name"] == "Tavoliere salentino"
    assert by_qid["Q223019"]["name"] == "Altopiano dei Sette Comuni"
    assert by_qid["Q2906584"]["name"] == "Blidinje"
    baltic = next(f for f in index["features"] if f["source_ids"]["ne"] == 1730072149)
    assert baltic["name"] == "Baltic Plains" and baltic["outline"]
    assert "en" not in baltic["names"] and "de" not in baltic["names"]   # "North-Estonian Coastal Plain", "Osteuropäische Ebene"
    assert baltic["source_ids"]["wikidata"] is None and baltic["countries"] == []


@needs_terrain
def test_stavropol_outline_linked_and_antrim_linked_to_its_range(index, by_qid):
    stavropol = by_qid["Q2316805"]
    assert stavropol["source_ids"]["ne"] == 1730071999 and stavropol["type"] == "plateau"
    antrim = by_qid["Q3626011"]
    ranges = {x["id"]: x for x in __import__("json").load((OUT / "europe" / "mountains.json").open(encoding="utf-8"))["features"]}
    assert ranges[antrim["range"]]["source_ids"]["gmba"] == 19047


@needs_terrain
def test_parts_of_a_reserve_are_not_its_area(by_qid):
    assert [x["value"] for x in by_qid["Q2045017"]["facts"]["area_km2"]] == [11]


@needs_terrain
def test_reviewed_features_kept(by_qid):
    # Volcanoes also classed as plateaus and not in the peak data (as Hachimantai in Asia); a historical
    # region classed as a plain (as Kordofan); plateaus that are parts of larger GMBA ranges.
    assert {"Q27015522", "Q842154", "Q681964", "Q2137514", "Q444851"} <= by_qid.keys()
