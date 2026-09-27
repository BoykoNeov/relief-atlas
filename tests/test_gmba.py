"""GMBA extraction and hierarchy check, smoke-tested on the Atlas region."""

from __future__ import annotations

import json
import shutil

import pyogrio
import pytest

from pipeline.config import load_region
from pipeline.features import gmba, gmba_check
from pipeline.features.ids import ID_FILE, assign_ids, read_ids

needs_gmba = pytest.mark.skipif(not gmba.SHP.exists(), reason="GMBA not downloaded (pipeline/sources/fetch.py)")


def test_ids_are_stable_and_append_only(tmp_path):
    path = tmp_path / "ids.csv"
    first = assign_ids("gmba", [30, 4, 200], path)
    assert first == {"4": "f000001", "30": "f000002", "200": "f000003"}
    assert assign_ids("gmba", [200, 4, 30], path) == first
    assert len(read_ids(path)) == 3
    assert assign_ids("gmba", [4, 7], path) == {"4": "f000001", "7": "f000004"}
    assert assign_ids("other", ["4"], path) == {"4": "f000005"}


@pytest.fixture(scope="module")
def attrs():
    return gmba.read_attributes()


@needs_gmba
def test_attribute_rules_worldwide(attrs):
    assert gmba_check.basic_with_children(attrs) == {15806}  # De Long Mountains (nn), known
    assert gmba_check.path_problems(attrs) == {}
    assert gmba_check.check_attributes(attrs) == []


@pytest.fixture(scope="module")
def atlas(tmp_path_factory):
    id_file = tmp_path_factory.mktemp("ids") / "feature_ids.csv"
    shutil.copy(ID_FILE, id_file)
    before = id_file.read_bytes()
    index, geo = gmba.build(load_region("atlas"), id_file=id_file)
    return index, geo, id_file.read_bytes() == before


@needs_gmba
def test_atlas_ids_already_committed(atlas):
    assert atlas[2], "Atlas build added IDs: run `python -m pipeline.features.gmba atlas` and commit feature_ids.csv"


@needs_gmba
def test_atlas_hierarchy(atlas):
    index, geo, _ = atlas
    feats = {f["id"]: f for f in index["features"]}
    by_gmba = {f["source_ids"]["gmba"]: f for f in feats.values()}

    assert sum(f["in_region"] for f in feats.values()) == 55
    assert [by_gmba[g]["level"] for g in (12154, 13946, 19041)] == [1, 2, 3]
    assert not by_gmba[12154]["in_region"] and by_gmba[12154]["parent"] is None

    # The Rif is a sibling of the Atlas under Maghreb Mountains, not part of it.
    maghreb, atlas_mtns, rif = by_gmba[19041], by_gmba[10076], by_gmba[11775]
    assert rif["parent"] == atlas_mtns["parent"] == maghreb["id"]
    assert set(maghreb["children"]) == {atlas_mtns["id"], rif["id"]}

    for f in feats.values():
        if f["parent"]:
            assert f["id"] in feats[f["parent"]]["children"]
            assert feats[f["parent"]]["level"] == f["level"] - 1
        for c in f["children"]:
            assert feats[c]["parent"] == f["id"]

    assert by_gmba[10076]["source_ids"]["wikidata"] == "Q130135"
    assert by_gmba[19345]["support"] == "unnamed"  # Anti-Atlas Range (nn)
    assert by_gmba[12999]["name"] == "Ouled Naïl Range"


@needs_gmba
def test_atlas_children_areas_add_up(atlas):
    index, _, _ = atlas
    feats = {f["id"]: f for f in index["features"]}
    area = {i: f["facts"]["mapped_area_km2"][0]["value"] for i, f in feats.items() if f["in_region"]}
    for i, f in feats.items():
        if f["in_region"] and f["children"]:
            assert sum(area[c] for c in f["children"]) == pytest.approx(area[i], rel=1e-5)


@needs_gmba
def test_atlas_outputs(atlas, tmp_path):
    index, geo, _ = atlas
    gmba.write(index, geo, tmp_path)
    back = pyogrio.read_dataframe(tmp_path / "mountains.geojson")
    in_region = {f["id"] for f in index["features"] if f["in_region"]}
    assert set(back["id"]) == in_region
    assert set(back.geom_type) <= {"Polygon", "MultiPolygon"}
    assert back.is_valid.all()
    text = (tmp_path / "mountains.json").read_text(encoding="utf-8")
    assert "Aurès Mountains" in text
    assert json.loads(text)["region"] == "atlas"
