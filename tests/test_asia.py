"""The pieces added for the Asia map (ADR 0010): extents across the 180th meridian, ranges left out
(New Guinea), Russia's Asian provinces in the focus land, rivers without a gap-fill source.
Synthetic data where possible; the checks against real files skip when the data is not fetched."""

from __future__ import annotations

import geopandas as gpd
import pandas as pd
import pytest
import shapely

from pipeline.config import bbox_parts, bbox_shape, in_bbox, load_region, read_in_bbox
from pipeline.features import gmba, rivers, terrain
from pipeline.features.peaks import raw_file
from pipeline.raster import basemap

SOURCES = rivers.manifest()


def fetched(*sources: str) -> bool:
    return all(raw_file(SOURCES[s]).exists() for s in sources)


# --- extents across the 180th meridian ------------------------------------------------------------

def test_bbox_parts_split_only_across_the_meridian():
    assert bbox_parts([-30, -40, 64, 42]) == [(-30.0, -40.0, 64.0, 42.0)]
    assert bbox_parts([24, -14, -166, 82]) == [(24.0, -14.0, 180.0, 82.0), (-180.0, -14.0, -166.0, 82.0)]


def test_in_bbox_and_shape_across_the_meridian():
    asia = [24, -14, -166, 82]
    assert in_bbox(100, 40, asia) and in_bbox(-170, 66, asia) and in_bbox(180, 70, asia)
    assert not in_bbox(0, 40, asia) and not in_bbox(-100, 40, asia) and not in_bbox(100, 83, asia)
    assert bbox_shape(asia).area == pytest.approx((156 + 14) * 96)
    assert bbox_shape([-30, -40, 64, 42]).equals(shapely.box(-30, -40, 64, 42))


def test_read_in_bbox_across_the_meridian(tmp_path):
    path = tmp_path / "toy.gpkg"
    both = shapely.MultiPolygon([shapely.box(179, 60, 180, 61), shapely.box(-180, 60, -179, 61)])
    gpd.GeoDataFrame({"name": ["east", "west", "far", "both"]},
                     geometry=[shapely.Point(175, 65), shapely.Point(-175, 65), shapely.Point(0, 65), both],
                     crs="EPSG:4326").to_file(path)
    got = read_in_bbox(path, [170, 50, -170, 70])
    assert sorted(got["name"]) == ["both", "east", "west"]  # the feature on both sides only once
    assert sorted(read_in_bbox(path, [170, 50, 180, 70])["name"]) == ["both", "east"]


def test_basemap_tiles_on_each_side_of_the_meridian_do_not_meet():
    west, east = bbox_parts([24, -14, -166, 82])
    for z in range(1, 7):
        a, b = basemap.tile_range(west, z), basemap.tile_range(east, z)
        assert a[2] == 2 ** z - 1 and b[0] == 0  # the last column, then the first
        assert a[1] == b[1] and a[3] == b[3]


# --- ranges left out ------------------------------------------------------------------------------

def test_cut_excluded_takes_a_child_out_of_its_ancestors(monkeypatch):
    # A (1) > B (2) > {C (3), D (4)}; leaving D out shrinks B and A to C.
    c, d = shapely.box(0, 0, 1, 1), shapely.box(2, 0, 3, 1)
    attrs = pd.DataFrame({"gmba_id": [1, 2, 3, 4], "path": [[1], [1, 2], [1, 2, 3], [1, 2, 4]],
                          "MapName": ["A", "B", "C", "New Guinea"]})
    outlines = gpd.GeoDataFrame({"gmba_id": [1, 2, 3]}, geometry=[shapely.union_all([c, d])] * 2 + [c],
                                crs="EPSG:4326").set_index("gmba_id", drop=False)
    cut = gpd.GeoDataFrame({"gmba_id": [4]}, geometry=[d], crs="EPSG:4326").set_index("gmba_id", drop=False)
    monkeypatch.setattr(gmba, "read_outlines", lambda ids, shp=None: cut.loc[list(ids)])
    done = gmba.cut_excluded(attrs, outlines, [4], None)
    assert done == {1: "New Guinea", 2: "New Guinea"}
    assert outlines.at[1, "geometry"].equals(c) and outlines.at[2, "geometry"].equals(c)


def test_rivers_without_a_gapfill_source_trace_none():
    assert rivers.gapfill_in({"bbox": [24, -14, -166, 82], "rivers": {"natural_earth": "ne_10m_rivers"}}, SOURCES) == []


# --- real data --------------------------------------------------------------------------------------

@pytest.mark.skipif(not fetched("ne_10m_admin_0_countries", "ne_10m_admin_1"), reason="Natural Earth countries not fetched")
def test_asia_focus_land():
    from pipeline.features.focus import focus

    land = focus(load_region("asia"))
    on = lambda lon, lat: shapely.dwithin(land, shapely.Point(lon, lat), 0.02)  # noqa: E731
    # Russia east of the Urals, both sides of the 180th meridian, islands filed elsewhere.
    for place in [(60.6, 56.84), (82.9, 55.0), (-169.7, 66.07), (-179.5, 71.2), (147.9, 45.0), (97.0, 79.5),
                  (33.36, 35.17), (125.57, -8.56), (128.18, -3.7)]:
        assert on(*place), place
    # European Russia, Sinai (with Egypt, in Africa), New Guinea (left for an Oceania map).
    for place in [(37.6, 55.75), (56.23, 58.0), (33.8, 28.5), (140.7, -2.55), (138.0, -4.5)]:
        assert not on(*place), place


@pytest.mark.skipif(not fetched("gmba_v2_standard"), reason="GMBA not fetched")
def test_asia_regions_config_names_new_guinea():
    attrs = gmba.read_attributes()
    region = load_region("asia")
    left_out = set(gmba.subtree(attrs, region["gmba_exclude"])["gmba_id"])
    assert 12107 in left_out  # New Guinea Highlands
    assert left_out & set(gmba.subtree(attrs, gmba.roots(region))["gmba_id"]) == left_out


def snapshot_parameters(source: str) -> dict | None:
    import json

    path = raw_file(SOURCES[source])
    if not path.exists():
        return None
    with path.open(encoding="utf-8") as f:
        return json.load(f)["parameters"]


@pytest.mark.skipif(snapshot_parameters("wikidata_rivers_africa") is None, reason="Africa river snapshot not fetched")
def test_africa_river_snapshot_is_not_widened_by_asia():
    assert rivers.wanted_qids("wikidata_rivers_africa") == snapshot_parameters("wikidata_rivers_africa")["rivers"]


@pytest.mark.skipif(snapshot_parameters("wikidata_terrain_africa") is None, reason="Africa terrain snapshot not fetched")
def test_africa_terrain_snapshot_is_not_widened_by_asia():
    assert terrain.wanted_qids("wikidata_terrain_africa") == snapshot_parameters("wikidata_terrain_africa")["outlined"]


# --- Wikidata and the slim peak file ---------------------------------------------------------------

def test_unknown_values_are_skipped():
    from pipeline.sources import wikidata

    blank = wikidata.BLANK + "2fe4184946e770749fcfda4f2ecc6543"
    assert wikidata.value(blank, None) is None and wikidata.value(blank, 1e-3) is None
    assert wikidata.value("http://www.wikidata.org/entity/Q5", None) == "Q5"
    assert wikidata.value("Point(1.5 2)", None) == [1.5, 2.0]


def test_map_index_keeps_every_point_and_full_records_only_for_listed_peaks():
    from pipeline.features.peaks import MAP_FIELDS, map_index

    def peak(i, name, h, g=None, w=None):
        return {"id": i, "name": name, "coord": [1.0, 2.0], "min_zoom": 5.0,
                "facts": {"height_m": [{"value": h, "source": "wikidata", "note": "n"}]} if h else {},
                "source_ids": {"geonames": g, "wikidata": w, "ne": None}}

    index = {"region": "x", "note": "not checked", "ranges": {"r": {"highest_peaks": ["a"]}},
             "peaks": [peak("a", "Alpha", 4000), peak("b", None, None, g=7), peak("c", None, 12, w="Q9")]}
    m = map_index(index)
    assert m["fields"] == MAP_FIELDS and m["note"] == "not checked"
    assert m["points"] == [["a", 1.0, 2.0, 5.0, "Alpha", 4000, None], ["b", 1.0, 2.0, 5.0, None, None, "GeoNames 7"],
                           ["c", 1.0, 2.0, 5.0, None, 12, "Wikidata Q9"]]
    assert [p["id"] for p in m["peaks"]] == ["a"]
