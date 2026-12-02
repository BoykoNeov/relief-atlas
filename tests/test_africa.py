"""The pieces added for one map of all of Africa (ADR 0009): several top ranges, outlines simplified
level by level, snapshots per region, rivers thinned by zoom. Synthetic data where possible; the
checks against real files skip when the data is not fetched."""

from __future__ import annotations

import json

import geopandas as gpd
import pandas as pd
import pytest
import shapely

from pipeline.config import load_region
from pipeline.features import gmba, rivers, terrain
from pipeline.features.ids import assign_linked, read_ids
from pipeline.features.peaks import raw_file

SOURCES = rivers.manifest()


def toy_hierarchy():
    """Level 1: one square A (id 1). Level 2: its halves B (2) and C (3), split along a jagged line,
    so simplifying B and C on their own would open gaps and overlaps between them."""
    jag = [(0.5 + (0.01 if i % 2 else -0.01), i / 20) for i in range(21)]
    b = shapely.Polygon([(0, 0), *jag, (0, 1)])
    c = shapely.Polygon([(1, 0), (1, 1), *reversed(jag)])
    a = shapely.union_all([b, c])
    attrs = pd.DataFrame({"gmba_id": [1, 2, 3], "Hier_Lvl": [1, 2, 2], "path": [[1], [1, 2], [1, 3]]})
    outlines = gpd.GeoDataFrame({"gmba_id": [1, 2, 3]}, geometry=[a, b, c], crs="EPSG:4326").set_index("gmba_id", drop=False)
    return attrs, outlines


def test_roots_accept_one_id_or_a_list():
    assert gmba.roots({"gmba_root": 19041}) == [19041]
    assert gmba.roots({"gmba_root": [12154, 14267]}) == [12154, 14267]


def test_subtree_and_ancestors_of_several_roots():
    attrs = pd.DataFrame({"gmba_id": [1, 2, 3, 4, 5], "path": [[1], [1, 2], [1, 2, 3], [4], [4, 5]]})
    assert set(gmba.subtree(attrs, [3, 5])["gmba_id"]) == {3, 5}
    assert set(gmba.subtree(attrs, 2)["gmba_id"]) == {2, 3}
    assert set(gmba.ancestors(attrs, [3, 5])["gmba_id"]) == {1, 2, 4}


def test_simplified_siblings_keep_one_shared_border():
    attrs, outlines = toy_hierarchy()
    out = gmba.simplified(attrs, outlines, [0.001, 0.05])
    b, c = out[2], out[3]
    assert shapely.get_num_coordinates(b) < shapely.get_num_coordinates(outlines.at[2, "geometry"])
    assert b.intersection(c).area == pytest.approx(0, abs=1e-12)  # no overlap
    assert shapely.union_all([b, c]).area == pytest.approx(1.0, abs=1e-9)  # no gap
    assert out[1].area == pytest.approx(1.0, abs=1e-9)
    # The parent is its sub-ranges' union, so its edge runs along theirs (no straight lines across them).
    assert out[1].symmetric_difference(shapely.union_all([b, c])).area == pytest.approx(0, abs=1e-12)


def test_simplified_parent_keeps_what_its_sub_ranges_leave_out():
    attrs, outlines = toy_hierarchy()
    outlines.loc[1, "geometry"] = shapely.box(0, 0, 2, 1)  # A reaches beyond B and C
    out = gmba.simplified(attrs, outlines, [0.05])
    assert out[1].area == pytest.approx(2.0, abs=1e-9)
    assert out[1].contains(shapely.union_all([out[2], out[3]]))
    assert set(out) == {1, 2, 3}


def test_simplified_rejects_overlapping_siblings():
    attrs, outlines = toy_hierarchy()
    outlines.loc[2, "geometry"] = shapely.box(0, 0, 0.7, 1)  # now overlaps C
    with pytest.raises(ValueError, match="overlap"):
        gmba.simplified(attrs, outlines, [0.01])


def snapshot_parameters(source: str) -> dict | None:
    path = raw_file(SOURCES[source])
    if not path.exists():
        return None
    with path.open(encoding="utf-8") as f:
        return json.load(f)["parameters"]


@pytest.mark.skipif(snapshot_parameters("wikidata_rivers") is None, reason="Atlas river snapshot not fetched")
def test_atlas_river_snapshot_is_not_widened_by_other_regions():
    # Adding a region must not change the rivers the Atlas snapshot has to cover.
    assert rivers.wanted_qids("wikidata_rivers") == snapshot_parameters("wikidata_rivers")["rivers"]


@pytest.mark.skipif(snapshot_parameters("wikidata_terrain") is None, reason="Atlas terrain snapshot not fetched")
def test_atlas_terrain_snapshot_is_not_widened_by_other_regions():
    assert terrain.wanted_qids("wikidata_terrain") == snapshot_parameters("wikidata_terrain")["outlined"]


def test_every_region_names_known_sources():
    for name in ("atlas", "africa"):
        region = load_region(name)
        rivers_cfg = {k: v for k, v in region["rivers"].items() if k not in ("zoom_shift", "note")}
        ids = [*region["peaks"]["geonames"], region["peaks"]["wikidata"], region["peaks"]["natural_earth"],
               *rivers_cfg.values(), *(v for k, v in region["terrain"].items() if k not in ("note", "min_wikipedias"))]
        assert set(ids) <= set(SOURCES), f"{name}: unknown sources {set(ids) - set(SOURCES)}"


def test_one_source_id_cannot_become_two_features(tmp_path):
    # Makgadikgadi Pans: three Natural Earth outlines, one Wikidata item. As three features they
    # would give the item three internal IDs.
    path = tmp_path / "ids.csv"
    with pytest.raises(ValueError, match="two features"):
        assign_linked([[("wikidata", "Q533041"), ("natural_earth", "1")],
                       [("wikidata", "Q533041"), ("natural_earth", "2")]], path)
    assert not path.exists()


def test_id_file_with_two_ids_for_one_source_id_is_refused(tmp_path):
    path = tmp_path / "ids.csv"
    path.write_text("id,source,source_id\nf000001,wikidata,Q1\nf000002,wikidata,Q1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="two IDs"):
        read_ids(path)
