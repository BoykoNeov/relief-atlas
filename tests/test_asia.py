"""The pieces added for the Asia map (ADR 0010): extents across the 180th meridian, ranges left out
(New Guinea), Russia's Asian provinces in the focus land, rivers without a gap-fill source.
Synthetic data where possible; the checks against real files skip when the data is not fetched."""

from __future__ import annotations

import geopandas as gpd
import pandas as pd
import pytest
import shapely

from pipeline.config import OUT, bbox_parts, bbox_shape, in_bbox, load_region, read_in_bbox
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
        return {"id": i, "name": name, "coord": [1.0, 2.0], "min_zoom": 5.0, "range": "r" if name else None,
                "facts": {"height_m": [{"value": h, "source": "wikidata", "note": "n"}]} if h else {},
                "source_ids": {"geonames": g, "wikidata": w, "ne": None}}

    index = {"region": "x", "note": "not checked", "ranges": {"r": {"highest_peaks": ["a"]}},
             "peaks": [peak("a", "Alpha", 4000), peak("b", None, None, g=7), peak("c", None, 12, w="Q9")]}
    m = map_index(index)
    assert m["fields"] == MAP_FIELDS and m["note"] == "not checked"
    assert m["points"] == [["a", 1.0, 2.0, 5.0, "Alpha", 4000, None, "r"], ["b", 1.0, 2.0, 5.0, None, None, "GeoNames 7", None],
                           ["c", 1.0, 2.0, 5.0, None, 12, "Wikidata Q9", None]]
    assert [p["id"] for p in m["peaks"]] == ["a"]


# --- stage 2: rivers traced from several HydroRIVERS files ----------------------------------------

def test_hydrorivers_ids_one_file_or_a_list():
    assert rivers.hydrorivers_ids({"hydrorivers": "hydrorivers_af"}) == ["hydrorivers_af"]
    assert rivers.hydrorivers_ids({"hydrorivers": ["hydrorivers_as", "hydrorivers_si"]}) == ["hydrorivers_as", "hydrorivers_si"]
    assert rivers.hydrorivers_ids({"natural_earth": "ne_10m_rivers"}) == []
    assert rivers.hydrorivers_ids(load_region("asia")["rivers"]) == [
        "hydrorivers_as", "hydrorivers_si", "hydrorivers_eu", "hydrorivers_au"]


def hydrorivers_file(tmp_path, name: str, ids: list[int]) -> dict:
    """A tiny HydroRIVERS shapefile laid out as fetch.py unpacks it; returns its manifest entry."""
    folder = tmp_path / name / name
    folder.mkdir(parents=True)
    gpd.GeoDataFrame(
        {"HYRIV_ID": ids, "NEXT_DOWN": [0] * len(ids), "UPLAND_SKM": [1.0] * len(ids)},
        geometry=[shapely.LineString([(i, 0), (i, 1)]) for i in range(len(ids))], crs="EPSG:4326",
    ).to_file(folder / "HydroRIVERS_v10_xx.shp")
    return {"path": f"{name}.zip"}


def test_read_hydrorivers_joins_files_and_refuses_shared_ids(tmp_path, monkeypatch):
    monkeypatch.setattr(rivers, "raw_file", lambda src: tmp_path / src["path"])
    a = hydrorivers_file(tmp_path, "a", [40000001, 40000002])
    b = hydrorivers_file(tmp_path, "b", [30000001])
    segs = rivers.read_hydrorivers([a, b], [-1, -1, 10, 2])
    assert sorted(segs.index) == [30000001, 40000001, 40000002]
    assert rivers.Network(segs).upland[30000001] == 1.0
    c = hydrorivers_file(tmp_path, "c", [40000002])
    with pytest.raises(ValueError, match="share segment IDs"):
        rivers.read_hydrorivers([a, c], [-1, -1, 10, 2])


def test_query_retries_an_answer_cut_off_partway(monkeypatch):
    from pipeline.sources import wikidata

    class Reply:
        def __init__(self, text):
            self.status_code, self.text, self.content, self.headers = 200, text, text.encode(), {}

        def raise_for_status(self):
            pass

        def json(self):
            import requests
            import json as js
            try:
                return js.loads(self.text)
            except ValueError as e:
                raise requests.exceptions.JSONDecodeError(e.msg, e.doc, e.pos) from None

    replies = iter([Reply('{"results": {"bindings": [{"item": {"value": "Q'),
                    Reply('{"results": {"bindings": [{"item": {"value": "Q5"}}]}}')])
    monkeypatch.setattr(wikidata.requests, "get", lambda *a, **k: next(replies))
    monkeypatch.setattr(wikidata.time, "sleep", lambda s: None)
    assert wikidata.query("SELECT") == [{"item": "Q5"}]


ASIA = load_region("asia")
needs_asia_rivers = pytest.mark.skipif(
    not fetched("ne_10m_rivers", "wikidata_rivers_asia", *rivers.hydrorivers_ids(ASIA["rivers"])),
    reason="Asia river sources not fetched",
)


@needs_asia_rivers
def test_asia_rivers_stage2(tmp_path):
    import shutil

    from pipeline.features.ids import ID_FILE

    id_file = tmp_path / "feature_ids.csv"
    shutil.copy(ID_FILE, id_file)
    before = id_file.read_bytes()
    index = rivers.build(ASIA, id_file=id_file)
    assert id_file.read_bytes() == before, "Asia build added IDs: run `python -m pipeline.features.rivers asia` and commit feature_ids.csv"
    by_qid = {r["source_ids"]["wikidata"]: r for r in index["rivers"] if r["source_ids"]["wikidata"]}
    # 296 traced for Asia; the Mzymta and Veleka reach the sea on European land and are on the Europe
    # map since ADR 0011 (a river belongs to the map its mouth is on). The Kara, the boundary river, is
    # on both (`also_on`, owner's choice). The Psou, traced for Europe (ADR 0011, stage 6), ends on the
    # border with Abkhazia, on both continents' land, so it is on this map too.
    assert index["stats"]["hydrorivers"] == 295 and not index["stats"]["unchecked"]
    assert "Q501454" in by_qid
    assert not by_qid.keys() & {"Q1364317", "Q2455311"} and "Q2425552" in by_qid
    # Traced from each of the four HydroRIVERS files: Asia, Siberia, Europe and the Middle East, Australasia.
    for q in ("Q8515", "Q641923", "Q188871", "Q2570778"):   # Kabul, Om, Orontes, Brantas
        assert by_qid[q]["geometry_source"] == "hydrorivers", q
    assert {str(by_qid[q]["source_ids"]["hyriv"])[0] for q in ("Q8515", "Q641923", "Q188871", "Q2570778")} == set("4325")
    # Natural Earth lines relinked: unlinked ones join their river; wrongly linked ones move
    # (`moved_from`), and the river they left is traced under its old ID.
    assert by_qid["Q695610"]["source_ids"]["ne"] == [1159120977]               # Kosi ("Sapt")
    assert by_qid["Q939201"]["source_ids"]["ne"] == [1159126833]               # Kan ("Mana")
    assert by_qid["Q178396"]["geometry_source"] == "hydrorivers"               # Mana, traced
    assert by_qid["Q586733"]["geometry_source"] == "hydrorivers"               # Yom, traced
    assert by_qid["Q1153522"]["source_ids"]["ne"] == [1159118661, 1159118679]  # Nan ("Yom")
    assert "Q2599627" not in by_qid                                            # the small Yarlung
    # A traced tributary nests under the river it joins.
    by_id = {r["id"]: r for r in index["rivers"]}
    assert by_id[by_qid["Q8515"]["parent"]]["source_ids"]["wikidata"] == "Q7348"   # Kabul -> Indus


needs_asia_terrain = pytest.mark.skipif(
    not fetched("ne_10m_regions_polys", "ne_10m_playas", "wikidata_terrain_asia")
    or not (OUT / "asia" / "mountains.json").exists(),
    reason="Asia terrain sources not fetched or GMBA step not run",
)


@needs_asia_terrain
def test_asia_terrain_reviewed_fixes(tmp_path):
    import shutil

    from pipeline.features.ids import ID_FILE

    id_file = tmp_path / "feature_ids.csv"
    shutil.copy(ID_FILE, id_file)
    before = id_file.read_bytes()
    index = terrain.build(ASIA, id_file=id_file)
    assert id_file.read_bytes() == before, "Asia build added IDs: run `python -m pipeline.features.terrain asia` and commit feature_ids.csv"
    ne_ids = {f["source_ids"]["ne"] for f in index["features"]}
    by_qid = {f["source_ids"]["wikidata"]: f for f in index["features"] if f["source_ids"]["wikidata"]}
    # Siberian highlands Natural Earth outlines as plateaus are GMBA's ranges only.
    assert not ne_ids & {1730071991, 1730072981, 1730073599}   # Kolyma, "Stanovoy Range", Aldan
    # The Kazakh Uplands take their Wikidata item, which links them to GMBA's range of that item.
    uplands = by_qid["Q45869"]
    assert uplands["id"] == "f165408" and uplands["type"] == "plateau" and uplands["range"] == "f029119"
    # Ulken-Karoy's two arms are one lake, under the lower of their two old IDs.
    lake = by_qid["Q11878046"]
    assert lake["id"] == "f165403" and lake["type"] == "salt_lake" and lake["outline"]  # holds water (ADR 0012, stage 8)
    assert not [f for f in index["features"] if f["id"] == "f165404"]
    # Seasonal lakes of mostly fresh water, not salt flats (ADR 0012, stage 8): Hamun Lake, Hamun-e
    # Saberi, Kaftar Lake. Hamun-i-Mashkel stays a salt flat.
    by_ne = {f["source_ids"]["ne"]: f for f in index["features"] if f["source_ids"]["ne"]}
    for lake in (by_ne[1159111423], by_ne[1159111535], by_qid["Q5674509"]):
        assert lake["type"] == "seasonal_lake" and "seasonal lake" in lake["note"], lake["name"]
    assert by_ne[1159111165]["type"] == "chott"
    assert "Q1519076" not in by_qid   # Sardarapat Memorial
    # Stage 5: duplicates, a wrong name, an old name for a range.
    assert not by_qid.keys() & {"Q6028913", "Q55703380", "Q104841350", "Q646625", "Q11641630", "Q4939992"}
    assert not ne_ids & {1159111001, 1159111941}   # "Lut Desert" inside Dasht-e Lut; "Terkhiin Tsagaan Lake"
    # Outlines that take the item drawn beside them as a point.
    assert by_qid["Q1206587"]["outline"] and by_qid["Q1206587"]["source_ids"]["ne"] == 1159104203
    assert by_qid["Q1127195"]["outline"] and by_qid["Q1127195"]["source_ids"]["ne"] == 1730072137
    assert by_qid["Q169132"]["type"] == "plain" and by_qid["Q4378931"]["type"] == "plateau"
    # Kumtag Desert's label at GeoNames' point, not at the Shanshan dunes.
    assert by_qid["Q973450"]["label"] == [92.0, 39.66667]
