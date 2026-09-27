"""Plains, plateaus and deserts (ADR 0008), smoke-tested on the Atlas region."""

from __future__ import annotations

import shutil

import pytest

from pipeline.config import load_region
from pipeline.features import peaks, terrain
from pipeline.features.ids import ID_FILE

REGION = load_region("atlas")
SOURCES = terrain.manifest()
needs_data = pytest.mark.skipif(
    not all(terrain.raw_file(SOURCES[s]).exists() for s in REGION["terrain"].values()),
    reason="terrain sources not fetched (pipeline/sources/fetch.py)",
)


def test_type_takes_the_most_specific_class():
    assert terrain.wikidata_type({"instance_of": ["Q8514", "Q75520", "Q757301"]}) == "hamada"  # Hamada du Draa
    assert terrain.wikidata_type({"instance_of": ["Q8514", "Q319120"]}) == "erg"  # Grand Erg Occidental
    assert terrain.wikidata_type({"instance_of": ["Q82794", "Q160091"]}) == "plain"  # Tadla: region + plain
    assert terrain.wikidata_type({"instance_of": ["Q46831"]}) is None  # a mountain range is not ours


def test_names_are_capitalised():
    assert terrain.capitalised("plaine de Mornag") == "Plaine de Mornag"
    assert terrain.capitalised("Erg Chebbi") == "Erg Chebbi"


def test_zoom_floor_keeps_a_minor_point_from_blocking_a_major_one():
    # A minor point alone at wide zooms, and a famous one nearby: without floors the minor one takes
    # the room first (at zoom 3) and the famous one waits until they no longer collide.
    coords = [[10.3, 36.7], [8.4, 33.7], [-5.0, 25.0]]
    scores = [2, 39, 69]
    floors = [terrain.zoom_floor(s) for s in scores]
    zooms = peaks.min_zooms(coords, scores, terrain.LABEL_SPACING_PX, floors)
    assert zooms[1] < zooms[0]
    assert all(z >= f for z, f in zip(zooms, floors))


@pytest.fixture(scope="module")
def atlas(tmp_path_factory):
    id_file = tmp_path_factory.mktemp("ids") / "feature_ids.csv"
    shutil.copy(ID_FILE, id_file)
    before = id_file.read_bytes()
    index = terrain.build(REGION, id_file=id_file)
    return index, id_file.read_bytes() == before


@needs_data
def test_atlas_ids_already_committed(atlas):
    assert atlas[1], "Atlas build added IDs: run `python -m pipeline.features.terrain atlas` and commit feature_ids.csv"


@needs_data
def test_atlas_terrain(atlas):
    index, _ = atlas
    by_name = {f["name"]: f for f in index["features"]}
    ids = [f["id"] for f in index["features"]]
    assert len(ids) == len(set(ids))

    # Natural Earth outlines: accents survive the read (UTF-8), the whole outline gives the area.
    tademait = by_name["Tademaït"]
    assert tademait["outline"] and tademait["type"] == "plateau"
    assert 70_000 < tademait["facts"]["mapped_area_km2"][0]["value"] < 100_000
    # Reviewed fixes (terrain_overrides.yaml).
    assert "PENÍNSULA IBÉRICA" not in by_name and "Hoggar Mountains" not in by_name
    assert by_name["Tassili n'Ajjer"]["type"] == "plateau"
    assert by_name["Jabal Nafusah"]["type"] == "plateau"
    assert not any("Tinrhert" in n for n in by_name if n != "Hamada de Tinrhert")  # merged, not twice
    assert "Fadnoun Plateau" in by_name
    # Mostly outside the map: Ténéré (9% inside) is left out, the Sahara (27%) is kept as background.
    assert "Ténéré desert" not in by_name and "Ténéré" not in by_name
    sahara = by_name["Sahara"]
    assert sahara["background"] and sahara["min_zoom"] is None
    assert by_name["Grand Erg Occidental"]["parent"] == sahara["id"]

    # Northern plains and plateaus are named points, never outlines (ADR 0008).
    for name in ("Rharb", "Mitidja", "Tadla", "Hautes Plaines", "Meseta Marocaine"):
        assert not by_name[name]["outline"], name
        assert by_name[name]["parent"] is None
    # Salt lakes: outlined where Natural Earth's playas layer has them. Chott ech Chergui is a lake on
    # Wikidata, so its type comes from the Natural Earth class. Unnamed playas are left out.
    for name in ("Chott el Djerid", "Chott el Fejej", "Shatt al Gharsah", "Chott Ech Chergui"):
        assert by_name[name]["outline"] and by_name[name]["type"] == "chott", name
        assert by_name[name]["outline_source"] == "ne_10m_playas", name
    assert by_name["Grand Erg Oriental"]["outline_source"] == "ne_10m_regions_polys"
    assert all(f["name"] and isinstance(f["name"], str) for f in index["features"])
    # Natural Earth's "Chott Melrhir" outline covers only the Merouane corner: dropped, with a note.
    for name in ("Chott Melrhir", "Chott Merouane", "Chott el Guettar", "Chott Tigri"):
        assert not by_name[name]["outline"] and by_name[name]["outline_source"] is None, name
    assert "Chott Merouane" in by_name["Chott Melrhir"]["note"]
    assert "salt lake" in by_name["Chott Merouane"]["note"]
    assert "zh" not in by_name["Chott el Fejej"]["names"]  # Natural Earth gives it Djerid's name
    # Below sea level is a fact, not a missing value.
    assert by_name["Chott Melrhir"]["facts"]["elevation_m"][0]["value"] == -35
    # No mountain range comes from here: GMBA is the only mountain source (ADR 0003).
    assert {f["type"] for f in index["features"]} <= set(terrain.NE_CLASSES.values()) | {
        t for _, t in terrain.TYPE_ORDER}

    # A famous feature is labelled early (the spacing bug that held Chott el Djerid back to zoom 7).
    assert by_name["Chott el Djerid"]["min_zoom"] <= 4.0
    geo = index["_geojson"]["features"]
    assert {g["properties"]["id"] for g in geo} == {f["id"] for f in index["features"] if f["outline"]}
