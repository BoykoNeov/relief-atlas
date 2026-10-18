"""Peak merging, highest points and map density, smoke-tested on the Atlas region."""

from __future__ import annotations

import itertools
import json
import math
import shutil

import geopandas as gpd
import pytest
import shapely

from pipeline.config import OUT, load_region
from pipeline.features import peaks
from pipeline.features.ids import ID_FILE, assign_linked, read_ids

REGION = load_region("atlas")
SOURCES = peaks.manifest()
needs_data = pytest.mark.skipif(
    not all(peaks.raw_file(SOURCES[s]).exists() for s in [*REGION["peaks"]["geonames"], REGION["peaks"]["wikidata"]])
    or not (OUT / "atlas" / "mountains.geojson").exists(),
    reason="peak sources not fetched (pipeline/sources/fetch.py) or GMBA step not run",
)


def test_names_normalise_and_match():
    assert peaks.normalise("Jbel Taska n’Zat") == peaks.normalise("Taska n'Zat") == "taska n zat"
    assert peaks.normalise("Djebel Chélia") == "chelia"
    assert peaks.same_name("zerhoun", "zerhoun", 2500)
    assert not peaks.same_name("zerhoun", "zerhoun", 3500)
    assert peaks.same_name("bou naceur", "bou nasser", 80)  # spelling variant, close together
    assert not peaks.same_name("bou naceur", "bou nasser", 1500)
    assert not peaks.same_name("saghro", "amalou n mansour", 10)


def test_linked_ids_survive_new_and_lost_links(tmp_path):
    path = tmp_path / "ids.csv"
    a, b = assign_linked([[("geonames", "5"), ("wikidata", "Q9")], [("wikidata", "Q2")]], path)
    assert (a, b) == ("f000001", "f000002")
    # Next run: the Wikidata item lost its GeoNames link; Q2 gained one. Both keep their IDs.
    assert assign_linked([[("wikidata", "Q9")], [("geonames", "7"), ("wikidata", "Q2")], [("geonames", "8")]],
                         path) == ["f000001", "f000002", "f000003"]
    assert read_ids(path)[("geonames", "7")] == "f000002"
    with pytest.raises(ValueError, match="merged"):
        assign_linked([[("geonames", "5"), ("wikidata", "Q2")]], path)
    with pytest.raises(ValueError, match="split"):
        assign_linked([[("geonames", "5")], [("wikidata", "Q9")]], path)
    # A reviewed merge (peak_overrides.yaml) keeps the lower ID, the same way on every run.
    for _ in range(2):
        assert assign_linked([[("geonames", "5"), ("wikidata", "Q2")]], path,
                             may_merge=frozenset({("wikidata", "Q2")})) == ["f000001"]


def test_set_name_picks_only_a_name_the_sources_give(capsys):
    import pandas as pd

    gn = pd.DataFrame({"name": ["Mount Hermon"], "asciiname": ["Mount Hermon"], "alternatenames": ["Hermon,Jabal ash Shaykh"]},
                      index=pd.Index(["169612"], name="geonameid"))
    rec = lambda: {"keys": [("geonames", "169612"), ("wikidata", "Q131619088")],  # noqa: E731
                   "name": "Mount Hermon Summit", "names": {"en": "Mount Hermon Summit", "ru": "гора Хермон"}}
    r = rec()
    peaks.set_name(r, {("geonames", "169612"): "Mount Hermon"}, gn)
    assert r["name"] == "Mount Hermon" and r["names"]["en"] == "Mount Hermon Summit"
    for given in ("Jabal ash Shaykh", "гора Хермон"):   # a GeoNames alternate name, a Wikidata label
        r = rec()
        peaks.set_name(r, {("wikidata", "Q131619088"): given}, gn)
        assert r["name"] == given
    r = rec()
    peaks.set_name(r, {("geonames", "999"): "Other"}, gn)   # an entry for another peak
    assert r["name"] == "Mount Hermon Summit"
    with pytest.raises(ValueError, match="not a name its sources give"):
        peaks.set_name(rec(), {("geonames", "169612"): "Hermon Mountain"}, gn)
    with pytest.raises(ValueError, match="several"):
        peaks.set_name(rec(), {("geonames", "169612"): "Mount Hermon", ("wikidata", "Q131619088"): "Hermon"}, gn)
    peaks.set_name(rec(), {("geonames", "169612"): "Mount Hermon Summit"}, gn)
    assert "no longer needed" in capsys.readouterr().out


def test_set_name_trims_only_a_qualifier_at_the_end(capsys):
    import pandas as pd

    gn = pd.DataFrame({"name": ["Mount Blue"], "asciiname": ["Mount Blue"], "alternatenames": [""]},
                      index=pd.Index(["1"], name="geonameid"))
    rec = lambda en: {"keys": [("wikidata", "Q1")], "name": en, "names": {"en": en}}  # noqa: E731
    assert peaks.without_qualifier("Ruen (peak)") == "Ruen"
    assert peaks.without_qualifier("Croaghaun, County Carlow") == "Croaghaun"
    assert peaks.without_qualifier("Los Morretes, Tías (Lanzarote)") == "Los Morretes"
    assert peaks.without_qualifier("Mount Kunimi (Nabari and Tsu, Mie and Soni, Nara)") == "Mount Kunimi"
    assert peaks.without_qualifier("Skålnatten,store") is None   # GeoNames' inverted qualifier: part of the name
    assert peaks.without_qualifier("Mont Lozere - Pic Cassini") is None
    for en, bare in (("Ruen (peak)", "Ruen"), ("Croaghaun, County Carlow", "Croaghaun")):
        r = rec(en)
        peaks.set_name(r, {("wikidata", "Q1"): bare}, gn, {("wikidata", "Q1")})
        assert r["name"] == bare and r["names"]["en"] == en
    r = rec("гора Улутау (Халиловский сельсовет)")   # a lower-case label: the map name starts with a capital
    peaks.set_name(r, {("wikidata", "Q1"): "Гора Улутау"}, gn, {("wikidata", "Q1")})
    assert r["name"] == "Гора Улутау"
    with pytest.raises(ValueError, match="not a name its sources give"):   # without `trim`
        peaks.set_name(rec("Ruen (peak)"), {("wikidata", "Q1"): "Ruen"}, gn)
    for cut in ("Ru", "Ruen (pea", "peak"):   # only the whole qualifier at the end
        with pytest.raises(ValueError, match="without its qualifier"):
            peaks.set_name(rec("Ruen (peak)"), {("wikidata", "Q1"): cut}, gn, {("wikidata", "Q1")})
    r = {"keys": [("geonames", "1")], "name": "Mount Blue (Maine)", "names": {"en": "Mount Blue (Maine)"}}
    peaks.set_name(r, {("geonames", "1"): "Mount Blue"}, gn, {("geonames", "1")})   # a record gives it now
    assert r["name"] == "Mount Blue" and "no longer needed" in capsys.readouterr().out


def test_name_overrides_read_one_per_key(tmp_path):
    path = tmp_path / "o.yaml"
    path.write_text("name:\n  - {key: 'geonames:1', name: A}\n", encoding="utf-8")
    assert peaks.read_overrides(path)["name"] == {("geonames", "1"): "A"}
    path.write_text("name:\n  - {key: 'geonames:1', name: A}\n  - {key: 'wikidata:Q2', name: B, trim: true}\n",
                    encoding="utf-8")
    assert peaks.read_overrides(path)["name_trim"] == {("wikidata", "Q2")}
    path.write_text("name:\n  - {key: 'geonames:1', name: A}\n  - {key: 'geonames:1', name: B}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="two `name` entries"):
        peaks.read_overrides(path)


def test_records_the_app_fetches_on_a_click(tmp_path):
    """peaks/<n>.json holds every peak's record, in the file its ID names, without rejected candidates;
    a rewrite leaves no file of the run before (a peak merged away would stay clickable)."""
    def peak(i, rng):
        return {"id": f"f{i:06d}", "name": None if i == 7 else f"Peak {i}", "coord": [-5.0, 31.0], "range": rng,
                "facts": {"height_m": [{"value": 3000 + i, "source": "geonames", "note": ""}]}, "min_zoom": 5.0,
                "source_ids": {"geonames": i, "wikidata": None, "ne": None}, "rejected": [{"x": 1}]}
    index = {"region": "atlas", "ranges": {}, "peaks": [peak(5, "f000001"), peak(7, None), peak(5 + peaks.RECORD_FILES, "f000002")]}
    peaks.write(index, tmp_path)
    m = json.loads((tmp_path / "peaks_map.json").read_text(encoding="utf-8"))
    assert m["fields"][-1] == "range" and [p[-1] for p in m["points"]] == ["f000001", None, "f000002"]
    for p in m["points"]:
        held = json.loads((tmp_path / "peaks" / f"{peaks.record_file(p[0])}.json").read_text(encoding="utf-8"))["peaks"]
        rec = next(r for r in held if r["id"] == p[0])
        assert "rejected" not in rec and rec["range"] == p[-1]
    assert sorted(f.name for f in (tmp_path / "peaks").iterdir()) == ["5.json", "7.json"]
    peaks.write({**index, "peaks": index["peaks"][:1]}, tmp_path)
    assert [f.name for f in (tmp_path / "peaks").iterdir()] == ["5.json"]


def test_importance_orders_famous_before_obscure():
    famous = {"sitelinks": 53, "heights": [{"value": 4167}]}
    tall = {"sitelinks": 1, "heights": [{"value": 3000}]}
    bare = {"sitelinks": 1, "heights": []}
    assert peaks.importance(famous) > peaks.importance(tall) > peaks.importance(bare)


def test_min_zooms_keep_shown_points_apart():
    # A 20 x 20 grid of points 1 km apart, with a random-ish importance.
    coords = [[-7 + 0.01 * i, 31 + 0.01 * j] for i in range(20) for j in range(20)]
    scores = [(i * 37) % 101 for i in range(len(coords))]
    zooms = peaks.min_zooms(coords, scores)
    best = max(range(len(coords)), key=lambda i: scores[i])
    assert zooms[best] == peaks.ZOOM_MIN
    merc = gpd.GeoSeries([shapely.Point(c) for c in coords], crs="EPSG:4326").to_crs("EPSG:3857")
    for z in (6.0, 9.0, 11.0):
        shown = [i for i, mz in enumerate(zooms) if mz <= z]
        m_per_px = peaks.EARTH_M / (peaks.WORLD_PX * 2 ** z)
        for i, j in itertools.combinations(shown, 2):
            assert merc[i].distance(merc[j]) / m_per_px >= peaks.SPACING_PX - 1e-6


@pytest.fixture(scope="module")
def atlas(tmp_path_factory):
    id_file = tmp_path_factory.mktemp("ids") / "feature_ids.csv"
    shutil.copy(ID_FILE, id_file)
    before = id_file.read_bytes()
    index = peaks.build(REGION, id_file=id_file)
    return index, id_file.read_bytes() == before


@needs_data
def test_atlas_ids_already_committed(atlas):
    assert atlas[1], "Atlas build added IDs: run `python -m pipeline.features.peaks atlas` and commit feature_ids.csv"


@needs_data
def test_atlas_toubkal_is_one_peak_with_all_heights(atlas):
    index, _ = atlas
    t = [p for p in index["peaks"] if p["source_ids"]["wikidata"] == "Q503433"]
    assert len(t) == 1
    t = t[0]
    assert t["source_ids"]["geonames"] == 2526906 and t["source_ids"]["ne"] is not None
    # Display rule (ADR 0007): Wikidata, then GeoNames, then Natural Earth. NE's 4,165 m is kept.
    assert [(h["source"], h["value"]) for h in t["facts"]["height_m"]] == [
        ("wikidata", 4167), ("geonames", 4167), ("natural_earth", 4165)]
    assert t["min_zoom"] == peaks.ZOOM_MIN
    assert not [p for p in index["peaks"] if p["source_ids"]["geonames"] == 2526906 and p is not t]


@needs_data
def test_atlas_highest_points(atlas):
    index, _ = atlas
    by_id = {p["id"]: p for p in index["peaks"]}
    ranges = gpd.read_file(OUT / "atlas" / "mountains.geojson").set_index("gmba_id")
    rid = ranges["id"].to_dict()

    def highest(gmba_id):
        return by_id[index["ranges"][rid[gmba_id]]["highest_point"]]

    assert highest(19041)["source_ids"]["wikidata"] == "Q503433"   # Maghreb Mountains: Toubkal
    assert highest(10076)["source_ids"]["wikidata"] == "Q503433"   # Atlas Mountains
    assert highest(11775)["source_ids"]["wikidata"] == "Q2383371"  # Rif: Tidirhine, 2,456 m
    bou_naceur = highest(11625)                                      # Middle Atlas
    assert bou_naceur["source_ids"] == {"geonames": 2554241, "wikidata": "Q3163381", "ne": 1159105387}
    assert {h["value"] for h in bou_naceur["facts"]["height_m"]} == {3356, 3340}  # sources disagree

    # The rule itself: nothing inside the outline with a stated height is higher.
    for gmba_id, row in ranges.iterrows():
        r = index["ranges"][row["id"]]
        stated = [p for p in index["peaks"] if "height_m" in p["facts"]
                  and row.geometry.contains(shapely.Point(p["coord"]))]
        assert r["peaks_with_height"] == len(stated), gmba_id
        if stated:
            top = max(p["facts"]["height_m"][0]["value"] for p in stated)
            assert by_id[r["highest_point"]]["facts"]["height_m"][0]["value"] == top
        else:
            assert r["highest_point"] is None


@needs_data
def test_atlas_overrides_and_filters(atlas):
    index, _ = atlas
    qids = {p["source_ids"]["wikidata"] for p in index["peaks"]}
    assert "Q1232107" not in qids  # Jbel Saghro massif: not a peak (peak_overrides.yaml)
    assert "Q19286540" in qids     # its summit, Amalou n'Mansour
    lekst = [p for p in index["peaks"] if p["source_ids"]["geonames"] == 2543355]
    assert len(lekst) == 1 and lekst[0]["source_ids"]["ne"] == 1159105361  # Natural Earth's "Jebel Lkst"
    for p in index["peaks"]:
        for h in p["facts"].get("height_m", []):
            assert h["value"] >= peaks.MIN_HEIGHT_M
        assert p["range"] is not None  # every kept peak lies inside the region's outlines
        assert math.isfinite(p["min_zoom"])
