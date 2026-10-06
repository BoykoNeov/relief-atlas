"""The pieces added for the Europe map (ADR 0011): countries' far-off pieces cut off, Russia replaced by
its European provinces, East Thrace from Turkey's provinces, gap-fill rivers by the land their mouth
is on. Synthetic data where possible; the checks against real files skip when the data is not fetched."""

from __future__ import annotations

import geopandas as gpd
import pytest
import shapely

from pipeline.config import load_region
from pipeline.features import gmba, rivers
from pipeline.features.peaks import raw_file

SOURCES = rivers.manifest()
EUROPE = load_region("europe")


def fetched(*sources: str) -> bool:
    return all(raw_file(SOURCES[s]).exists() for s in sources)


# --- gap-fill rivers by the land their mouth is on ------------------------------------------------

def test_mouths_on_land_keeps_rivers_whose_mouth_is_on_the_focus_land(monkeypatch):
    land = shapely.box(0, 0, 10, 10)
    monkeypatch.setattr(rivers, "focus", lambda region: land)
    segs = gpd.GeoSeries({1: shapely.LineString([(5, 5), (5, 6)]),          # inland
                          2: shapely.LineString([(10.02, 5), (10.04, 5)]),  # at the coast, sources differ
                          3: shapely.LineString([(12, 5), (13, 5)])})       # another continent's
    entries = [{"mouth": 1}, {"mouth": 2}, {"mouth": 3}]
    assert rivers.mouths_on_land(entries, segs, {"id": "x"}) == entries[:2]
    # A river on a line between continents can be named for another map too (the Kara).
    shared = [{"mouth": 3, "also_on": ["x"]}, {"mouth": 3, "also_on": ["y"]}]
    assert rivers.mouths_on_land(shared, segs, {"id": "x"}) == shared[:1]
    monkeypatch.setattr(rivers, "focus", lambda region: None)
    assert rivers.mouths_on_land(entries, segs, {"id": "x"}) == entries   # no focus land: the extent decides


# --- the region's settings ------------------------------------------------------------------------

@pytest.mark.skipif(not fetched("gmba_v2_standard"), reason="GMBA not fetched")
def test_europe_roots_take_the_urals_and_caucasus_and_leave_cyprus():
    attrs = gmba.read_attributes()
    inside = set(gmba.subtree(attrs, gmba.roots(EUROPE))["gmba_id"])
    assert {12031, 12686, 11419, 11966, 14266} <= inside   # Urals, Caucasus, Iceland, Svalbard, Azores
    assert 12887 in inside and set(EUROPE["gmba_exclude"]) == {12887}   # Cyprus, left to Asia
    assert not inside & {11592, 14267}                                  # Madeira, Canaries: Africa's


# --- real data --------------------------------------------------------------------------------------

@pytest.mark.skipif(not fetched("ne_10m_admin_0_countries", "ne_10m_admin_1", "gmba_v2_standard"),
                    reason="Natural Earth countries or GMBA not fetched")
def test_europe_focus_land():
    from pipeline.features.focus import focus

    land = focus(EUROPE)
    on = lambda lon, lat: shapely.dwithin(land, shapely.Point(lon, lat), 0.02)  # noqa: E731
    # European Russia (Crimea included, as Natural Earth files it), East Thrace, islands filed elsewhere.
    for place in [(37.6, 55.75), (20.5, 54.7), (56.23, 58.0), (55.1, 51.77), (33.52, 44.6), (42.44, 43.35),
                  (26.56, 41.68), (28.95, 41.01), (26.67, 40.41), (-21.9, 64.14), (-6.77, 62.01),
                  (15.63, 78.22), (-8.3, 71.0), (52.8, 80.25), (55.0, 73.5), (-25.67, 37.74), (24.08, 34.84)]:
        assert on(*place), place
    # Asian Russia, Istanbul's and Çanakkale's Asian sides, Gökçeada, Madeira, the Canaries, France's,
    # the Netherlands' and Norway's overseas pieces, Cyprus, the Caucasus countries.
    for place in [(60.6, 56.84), (29.02, 41.02), (26.41, 40.15), (25.85, 40.18), (-16.91, 32.65),
                  (-15.42, 28.12), (-52.33, 4.93), (55.45, -20.88), (-68.93, 12.11), (3.4, -54.42),
                  (33.36, 35.17), (44.8, 41.7), (49.87, 40.4)]:
        assert not on(*place), place


@pytest.mark.skipif(not fetched("ne_10m_admin_0_countries", "ne_10m_admin_1", "gmba_v2_standard"),
                    reason="Natural Earth countries or GMBA not fetched")
def test_europe_and_asia_share_only_east_thrace():
    from pipeline.features.focus import focus

    # Ceuta and Melilla, Spain's towns on the Moroccan coast, are on the Africa map too.
    africa = focus(load_region("africa"))
    for town in [(-5.32, 35.89), (-2.94, 35.29)]:
        assert shapely.contains(africa, shapely.Point(town)) and shapely.contains(focus(EUROPE), shapely.Point(town))
    both = shapely.intersection(focus(EUROPE), focus(load_region("asia")))
    thrace = shapely.box(25.5, 40.0, 29.2, 42.2)
    # Russia's seam: shared borders, and slivers of about 0.01 km2 on the Georgian and Azerbaijani
    # borders, where Natural Earth's countries and provinces differ a little.
    assert shapely.difference(both, thrace).area < 1e-5
    assert shapely.intersection(both, thrace).area > 2.4  # square degrees; East Thrace is about 2.5


# --- reviewed peak pairs of other regions -----------------------------------------------------------

def test_a_reviewed_pair_found_in_part_stops_the_build_only_near_the_ranges():
    import pandas as pd

    from pipeline.features import peaks

    row = {c: "" for c in peaks.GEONAMES_COLS}
    gn = pd.DataFrame([{**row, "geonameid": "1", "name": "Roque", "asciiname": "Roque", "fclass": "T",
                        "fcode": "PK", "lon": "-16.27", "lat": "28.57", "elevation": "", "dem": ""}]).set_index("geonameid")
    gn["lon"], gn["lat"] = gn["lon"].astype(float), gn["lat"].astype(float)
    gn["elevation"], gn["dem"] = float("nan"), float("nan")
    ne = gpd.GeoDataFrame({"ne_id": [], "wikidataid": []}, geometry=[], crs="EPSG:4326")
    overrides = {"same_peak": [[("geonames", "1"), ("wikidata", "Q5")]], "not_a_peak": set(), "name": {}}
    # The Wikidata half is in no snapshot this region reads: far from its ranges, the pair is skipped...
    recs, _ = peaks.merge(gn, [], ne, overrides, near=lambda xy: False)
    assert [r["keys"] for r in recs] == [[("geonames", "1")]]
    # ...near them it is a likely typo, as before.
    with pytest.raises(ValueError, match="not found in the sources"):
        peaks.merge(gn, [], ne, overrides, near=lambda xy: True)


# --- stage 2: Crimea, canals, names, the Terek -------------------------------------------------------

def test_crimea_replaces_a_country_named_only_for_its_crimean_part(monkeypatch):
    from pipeline.features import naming

    crimea = shapely.box(0, 0, 10, 10)
    monkeypatch.setattr(naming, "crimea", lambda: crimea)
    monkeypatch.setattr(naming, "outside_crimea", lambda: {"Russia": shapely.box(10, 0, 20, 10),
                                                           "Ukraine": shapely.box(0, 10, 10, 20)})
    inside = shapely.box(2, 2, 4, 4)
    assert naming.countries(["UKR"], inside) == ["Crimea"]                         # GMBA's codes
    assert naming.countries(["Ukraine", "Russia"], inside) == ["Crimea"]           # Wikidata's labels, once
    assert naming.countries(["Ukraine", "Russia"], shapely.Point(3, 3)) == ["Crimea"]
    # Also in Russia outside Crimea: Russia stays; Ukraine, named only for Crimea, does not.
    across = shapely.box(5, 2, 15, 4)
    assert naming.countries(["Russia", "Kazakhstan", "Ukraine"], across) == ["Russia", "Kazakhstan", "Crimea"]
    # A sliver over the line (sources' coasts differ) does not count: 11 m by 220 km, 2.5 km2.
    assert naming.countries(["Russia"], shapely.box(2, 2, 10.0001, 4)) == ["Crimea"]
    # Not in Crimea, or naming neither country: unchanged, nothing added.
    assert naming.countries(["Ukraine"], shapely.box(2, 12, 4, 14)) == ["Ukraine"]
    assert naming.countries(["Georgia"], inside) == ["Georgia"] and naming.countries([], inside) == []
    assert naming.countries(["UKR"], None) == ["UKR"]


@pytest.mark.skipif(not fetched("ne_10m_admin_0_countries", "ne_10m_admin_1"), reason="Natural Earth not fetched")
def test_crimea_is_natural_earths_crimea_and_sevastopol():
    from pipeline.features import naming

    land = naming.crimea()
    for town in [(33.52, 44.6), (34.1, 44.95), (36.47, 45.36), (33.37, 45.19)]:  # Sevastopol, Simferopol, Kerch, Yevpatoria
        assert shapely.contains(land, shapely.Point(town)), town
    for town in [(32.62, 46.64), (36.72, 45.3), (35.38, 47.84)]:                 # Kherson, the Taman side, Zaporizhzhia
        assert not shapely.intersects(land, shapely.Point(town)), town
    assert not shapely.intersects(naming.outside_crimea()["Russia"], shapely.Point(34.1, 44.95))
    assert shapely.contains(naming.outside_crimea()["Russia"], shapely.Point(37.6, 55.75))


@pytest.mark.skipif(not fetched("ne_10m_rivers", "ne_10m_admin_0_countries", "ne_10m_admin_1", "gmba_v2_standard"),
                    reason="Natural Earth or GMBA not fetched")
def test_europe_canals_dropped_and_unlinked_lines_named():
    ne = rivers.in_region([SOURCES[i] for i in rivers.natural_earth_ids(EUROPE["rivers"])], EUROPE)
    ids = set(ne["ne_id"].astype(int))
    canals = {1159128857, 1159117717, 1729992327, 1729992329, 1159126025, 1729992337}
    assert not ids & canals
    linked = dict(zip(ne["ne_id"].astype(int), ne["wikidataid"]))
    assert {n: linked[n] for n in [1159120291, 1159120307, 1159123705, 1159122925, 1159128935, 1159116727]} == {
        1159120291: "Q857676", 1159120307: "Q857676", 1159123705: "Q857676",   # Lule älv, one river
        1159122925: "Q121538", 1159128935: "Q187834",                          # Torne älv, Saône
        1159116727: "Q207136"}                                                 # "Drau", the upper Þjórsá


@pytest.mark.skipif(not fetched("hydrorivers_eu", "ne_10m_admin_0_countries", "ne_10m_admin_1", "gmba_v2_standard"),
                    reason="HydroRIVERS or Natural Earth not fetched")
def test_terek_is_on_the_europe_map_only():
    terek = [e for e in rivers.read_gapfill() if e["wikidata"] == "Q82776"]
    assert len(terek) == 1 and terek[0].get("checked")
    assert rivers.gapfill_in(EUROPE, SOURCES, terek) == terek
    assert rivers.gapfill_in(load_region("asia"), SOURCES, terek) == []


def test_peak_overrides_never_merge_a_dropped_record():
    from pipeline.features import peaks

    o = peaks.read_overrides()
    merged = {k for keys in o["same_peak"] for k in keys}
    assert not merged & o["not_a_peak"]                 # the merge would silently not happen
    # Europe's review (ADR 0011, stage 2): the climbing route Wikidata gives Mont Blanc's height, and
    # Mount Yamantau's GeoNames record 66 km from the summit.
    assert {("wikidata", "Q102174232"), ("geonames", "873774")} <= o["not_a_peak"]




# --- stage 3: peaks drawn far from their summit, names in another script ---------------------------

def _gn(rows):
    import pandas as pd
    from pipeline.features import peaks

    blank = {c: "" for c in peaks.GEONAMES_COLS}
    gn = pd.DataFrame([{**blank, "fclass": "T", "fcode": "MT", **r} for r in rows],
                      columns=peaks.GEONAMES_COLS).set_index("geonameid")
    gn["lon"], gn["lat"] = gn["lon"].astype(float), gn["lat"].astype(float)
    gn["elevation"] = pd.to_numeric(gn["elevation"], errors="coerce")
    gn["dem"] = float("nan")
    return gn


def _wd(qid, coords, geonames=(), labels=None, heights=(), sitelinks=5):
    return {"qid": qid, "coords": coords, "geonames": list(geonames), "labels": labels or {"en": qid},
            "heights_m": list(heights), "sitelinks": sitelinks, "classes": ["Q8502"]}


def _overrides(**kw):
    return {"same_peak": [], "not_same_peak": [], "not_a_peak": set(), "draw_at": set(), "name": {}, **kw}


NO_NE = gpd.GeoDataFrame({"ne_id": [], "wikidataid": []}, geometry=[], crs="EPSG:4326")


def test_not_same_peak_keeps_a_wrongly_linked_mountain_apart():
    from pipeline.features import peaks

    # Wikidata's Puig de les Bruixes (Mallorca) links GeoNames' one in the Pyrenees, 313 km away.
    gn = _gn([{"geonameid": "1", "name": "Puig de les Bruixes", "lon": "2.55", "lat": "42.32", "elevation": "1391"}])
    wd = [_wd("Q5", [[2.90, 39.52]], geonames=["1"], heights=[352])]
    joined, _ = peaks.merge(gn, wd, NO_NE, _overrides())
    assert [r["keys"] for r in joined] == [[("geonames", "1"), ("wikidata", "Q5")]]
    assert joined[0]["coord"] == [2.55, 42.32]                         # drawn at GeoNames' point
    apart, _ = peaks.merge(gn, wd, NO_NE, _overrides(not_same_peak=[[("wikidata", "Q5"), ("geonames", "1")]]))
    by_key = {tuple(r["keys"]): r for r in apart}
    assert by_key[(("wikidata", "Q5"),)]["coord"] == [2.90, 39.52]
    assert by_key[(("geonames", "1"),)]["heights"][0]["value"] == 1391


def test_not_same_peak_stops_when_other_records_still_join_the_pair():
    from pipeline.features import peaks

    gn = _gn([{"geonameid": "1", "name": "A", "lon": "0", "lat": "0", "elevation": ""}])
    wd = [_wd("Q5", [[1, 1]], geonames=["1"]), _wd("Q6", [[0, 0]], geonames=["1"])]
    o = _overrides(not_same_peak=[[("wikidata", "Q5"), ("geonames", "1")]],
                   same_peak=[[("wikidata", "Q5"), ("wikidata", "Q6")]])
    with pytest.raises(ValueError, match="still one peak"):
        peaks.merge(gn, wd, NO_NE, o)


def test_draw_at_puts_the_peak_at_the_named_record():
    from pipeline.features import peaks

    # Viglen: GeoNames' point rounded to whole minutes, Wikidata's on the summit.
    gn = _gn([{"geonameid": "1", "name": "Vigelen", "lon": "12.0", "lat": "62.55", "elevation": ""}])
    wd = [_wd("Q5", [[12.06008, 62.53864]], geonames=["1"], heights=[1561])]
    recs, _ = peaks.merge(gn, wd, NO_NE, _overrides(draw_at={("wikidata", "Q5")}))
    assert recs[0]["coord"] == [12.06008, 62.53864]
    assert recs[0]["source_ids"]["geonames"] == 1                      # the record is kept, only moved


def test_apart_records_are_filed_anew_and_the_first_key_keeps_its_id(tmp_path):
    from pipeline.features import peaks
    from pipeline.features.ids import assign_linked, read_ids

    path = tmp_path / "ids.csv"
    # First build: Wikidata's Tagweidkopf (Lechtal Alps), GeoNames' (Bavaria) and the Bavarian one's
    # own Wikidata item, all one feature through the wrong link.
    assert assign_linked([[("geonames", "1"), ("wikidata", "Q5"), ("wikidata", "Q6")]], path) == ["f000001"]
    recs = [{"keys": [("wikidata", "Q5")]}, {"keys": [("geonames", "1"), ("wikidata", "Q6")]}]
    moved = peaks.apart_keys(recs, [[("wikidata", "Q5"), ("geonames", "1")]], read_ids(path))
    assert moved == {("geonames", "1"), ("wikidata", "Q6")}
    keys = [[peaks.id_key(k, moved) for k in r["keys"]] for r in recs]
    for _ in range(2):                                                 # the same on every run
        assert assign_linked(keys, path) == ["f000001", "f000002"]
    assert read_ids(path)[("geonames_apart", "1")] == "f000002"


def test_name_skips_wikimedia_labels_and_prefers_the_latin_script():
    from pipeline.features import peaks

    gn = _gn([])
    wd = {"Q1": _wd("Q1", [[0, 0]], labels={"zh": "賴夫山", "de": "Reifhorn", "fr": "Reifhorn"}),
          "Q2": _wd("Q2", [[0, 0]], labels={"en": "Category:Seespitz (Koralpe)", "de": "Seespitz"}),
          "Q3": _wd("Q3", [[0, 0]], labels={"es": "punta Baja", "fr": "Hèche de Bounèu"}),
          "Q4": _wd("Q4", [[0, 0]], labels={"ru": "Баба"}),
          "Q5": _wd("Q5", [[0, 0]], labels={"es": "punta Baja"}),
          "Q6": _wd("Q6", [[0, 0]], labels={"en": "eMpumalanga"})}
    name = lambda q: peaks.describe([("wikidata", q)], gn, wd, {})["name"]  # noqa: E731
    assert name("Q1") == "Reifhorn"
    assert name("Q2") == "Seespitz" and "en" not in peaks.describe([("wikidata", "Q2")], gn, wd, {})["names"]
    # The first Latin label in the order en, fr, de, es..., not in the order Wikidata lists them.
    assert name("Q3") == "Hèche de Bounèu"
    assert name("Q5") == "Punta Baja"                                  # map names start with a capital
    assert name("Q6") == "eMpumalanga"                                 # unless the second letter is one
    assert name("Q4") == "Баба"                                        # nothing is transliterated


def test_stage_3_overrides():
    from pipeline.features import peaks

    o = peaks.read_overrides()
    dropped = o["not_a_peak"]
    for keys in o["not_same_peak"]:
        assert not set(keys) & dropped
    assert not o["draw_at"] & dropped
    # Mytikas is kept apart from the two hills near Athens that Wikidata links, and joins Mount Olympus.
    assert [("wikidata", "Q545768"), ("geonames", "256874"), ("geonames", "10972722")] in o["not_same_peak"]
    assert any({("geonames", "734890"), ("wikidata", "Q545768")} <= set(k) for k in o["same_peak"])


# --- stage 4: lesser peaks drawn far from their summit --------------------------------------------

def test_a_record_kept_apart_that_had_its_own_id_keeps_it(tmp_path):
    from pipeline.features import peaks
    from pipeline.features.ids import assign_linked, read_ids

    path = tmp_path / "ids.csv"
    # Elferkogel (Q5, linked to GeoNames 1) and Zwölferkogel (Q6), two features from the first build.
    assert assign_linked([[("geonames", "1"), ("wikidata", "Q5")], [("wikidata", "Q6")]], path) == \
        ["f000001", "f000002"]
    # Q5 is cut from GeoNames 1, and Zwölferkogel is kept apart from it: only GeoNames 1 is filed anew.
    recs = [{"keys": [("wikidata", "Q5")]}, {"keys": [("geonames", "1")]}, {"keys": [("wikidata", "Q6")]}]
    apart = [[("wikidata", "Q5"), ("geonames", "1")], [("wikidata", "Q5"), ("wikidata", "Q6")]]
    moved = peaks.apart_keys(recs, apart, read_ids(path))
    assert moved == {("geonames", "1")}
    keys = [[peaks.id_key(k, moved) for k in r["keys"]] for r in recs]
    assert assign_linked(keys, path) == ["f000001", "f000003", "f000002"]


def test_stage_4_overrides():
    from pipeline.features import peaks

    o = peaks.read_overrides()
    dropped = o["not_a_peak"]
    for keys in o["same_peak"] + o["not_same_peak"]:
        assert not set(keys) & dropped
    assert not o["draw_at"] & dropped
    # The two Birehubel items' GeoNames links are swapped.
    for q, near, far in [("Q22550571", "6936468", "6935077"), ("Q22550562", "6935077", "6936468")]:
        assert [("wikidata", q), ("geonames", far)] in o["not_same_peak"]
        assert [("wikidata", q), ("geonames", near)] in o["same_peak"]
    # The Simplon's Wasenhorn joins its own record, not the Wasenhorn 26 km north.
    assert [("wikidata", "Q673978"), ("geonames", "6934699")] in o["not_same_peak"]
    assert [("wikidata", "Q673978"), ("geonames", "6933044")] in o["same_peak"]
    # Mislkopf's copy one degree south is dropped, and the peak drawn at Wikidata's point.
    assert ("geonames", "6932419") in dropped and ("wikidata", "Q21866052") in o["draw_at"]


def test_europe_far_peaks_fixed():
    import json
    from pipeline.config import OUT

    path = OUT / "europe" / "peaks.json"
    if not path.exists():
        pytest.skip("Europe peaks not built")
    by_id = {p["id"]: p for p in json.loads(path.read_text(encoding="utf-8"))["peaks"]}
    # Malyovitsa is drawn on its summit (Wikidata's point is 28 m away), not 14 km west.
    mal = by_id["f170509"]
    assert mal["source_ids"]["wikidata"] == "Q210004"
    assert abs(mal["coord"][0] - 23.363) < 0.003 and abs(mal["coord"][1] - 42.174) < 0.003
    # The Wasenhorn above the Simplon (3,246 m) is no longer drawn with the northern one's height.
    was = [p for p in by_id.values() if p["source_ids"]["wikidata"] == "Q673978"]
    assert len(was) == 1 and was[0]["facts"]["height_m"][0]["value"] == 3246
    # Zwölferkogel keeps its ID, kept apart from Elferkogel.
    assert by_id["f203420"]["source_ids"]["wikidata"] == "Q21879162"
    # Großer Hochkasten is drawn on its summit, not 2 km off on Feuertalberg's slope.
    hk = by_id["f182789"]
    assert abs(hk["coord"][0] - 14.0471) < 0.001 and abs(hk["coord"][1] - 47.6733) < 0.001


# --- stage 5: peaks drawn 2 to 3 km from their Wikidata point --------------------------------------

def test_stage_5_overrides():
    from pipeline.features import peaks

    o = peaks.read_overrides()
    dropped = o["not_a_peak"]
    for keys in o["same_peak"] + o["not_same_peak"]:
        assert not set(keys) & dropped
    assert not o["draw_at"] & dropped
    # Ringstindane joins the record on its summit and is cut from the eastern top Wikidata links.
    assert [("wikidata", "Q3443367"), ("geonames", "8504820")] in o["same_peak"]
    assert [("wikidata", "Q3443367"), ("geonames", "8504822")] in o["not_same_peak"]
    # Moved onto their summits, the Marchenthorns are kept from joining their neighbours by name.
    for g in ("2774150", "2777717"):
        assert [("wikidata", "Q131430242"), ("geonames", g)] in o["not_same_peak"]
    # GeoNames' "Croix de Chamrousse" on le Grand Van's summit is dropped, not given to either.
    assert ("geonames", "3022357") in dropped


def test_europe_band_peaks_fixed():
    import json
    from pipeline.config import OUT

    path = OUT / "europe" / "peaks.json"
    if not path.exists():
        pytest.skip("Europe peaks not built")
    by_id = {p["id"]: p for p in json.loads(path.read_text(encoding="utf-8"))["peaks"]}
    near = lambda p, lon, lat: abs(p["coord"][0] - lon) < 0.002 and abs(p["coord"][1] - lat) < 0.002  # noqa: E731
    # Newtontoppen, Spitsbergen's highest, is drawn at Wikidata's point on its summit.
    assert near(by_id["f179617"], 17.4908, 79.0106)
    # Huetstock is one peak with Wild Geissberg, on the summit GeoNames gives both.
    hu = by_id["f178074"]
    assert near(hu, 8.3319, 46.8116) and hu["facts"]["height_m"][0]["value"] == 2676
    # Sadnig is drawn at its Wikidata point, with the misnamed GeoNames copy there joined to it.
    assert near(by_id["f181233"], 12.9892, 46.9410)
    assert not any(p["source_ids"]["geonames"] == 2764391 and p["id"] != "f181233" for p in by_id.values())
    # Piz da las Trais Linguas shows the height most of its records give, not a one-article item's.
    assert by_id["f178112"]["facts"]["height_m"][0]["value"] == 2843


# --- stage 6: Natural Earth's Europe supplement, rivers with 30 or more sitelinks -------------------

def test_natural_earth_ids_takes_one_file_or_a_list():
    assert rivers.natural_earth_ids({"natural_earth": "ne_10m_rivers"}) == ["ne_10m_rivers"]
    assert rivers.natural_earth_ids(EUROPE["rivers"]) == ["ne_10m_rivers", "ne_10m_rivers_europe"]
    for name in ("atlas", "africa", "asia"):   # the other maps read the main file only
        assert rivers.natural_earth_ids(load_region(name)["rivers"]) == ["ne_10m_rivers"]


@pytest.mark.skipif(not fetched("ne_10m_rivers", "ne_10m_rivers_europe"), reason="Natural Earth not fetched")
def test_europe_supplement_read_with_its_fixes():
    ne = rivers.read_natural_earth([SOURCES["ne_10m_rivers"], SOURCES["ne_10m_rivers_europe"]])
    by_id = ne.groupby("ne_id")["wikidataid"].first()
    # The supplement spells intermittent rivers its own way; they are read, not skipped.
    assert "Intermittent River" in set(ne["featurecla"])
    # It links lines by river system: the "Adige" line (the Eisack and the Rienz) and the four
    # "Oka" lines (the Ugra and others) are dropped, the "Belaya" line is the Ufa.
    for n in (1159110655, 1159107657, 1159107671, 1159107685, 1159107697):
        assert n not in by_id.index
    assert by_id[1159108935] == "Q210870"
    # The "Vrbas" line was linked to an item with no English label.
    assert by_id[1159114745] == "Q126712"
    # Pieces of main-file lines that are other rivers: the Tara above Šćepan Polje, the Werra above
    # Hann. Münden; the Breg, cut off the Danube, is dropped and traced.
    pieces = ne[ne["piece_of"] > 0]
    assert set(pieces.loc[pieces["piece_of"] == 1159128273, "wikidataid"]) == {"Q730378"}
    assert set(pieces.loc[pieces["piece_of"] == 1159122705, "wikidataid"]) == {"Q6424"}
    assert not (pieces["piece_of"] == 1159118769).any()


def test_europe_traced_rivers_checked_and_not_in_natural_earth():
    europe = [e for e in rivers.read_gapfill() if e.get("checked") and str(e["checked"]) == "2026-10-01"]
    assert len(europe) >= 190
    assert all(e.get("checked_by") == "claude" for e in europe)
    qids = [e["wikidata"] for e in rivers.read_gapfill()]
    assert len(qids) == len(set(qids))
    # City channels and a delta channel are left out (owner's rule, as in Asia).
    assert not {"Q590237", "Q590269", "Q1362309"} & set(qids)   # Fontanka, Moyka, Nieuwe Maas
    if fetched("ne_10m_rivers", "ne_10m_rivers_europe"):
        ne = rivers.read_natural_earth([SOURCES["ne_10m_rivers"], SOURCES["ne_10m_rivers_europe"]])
        assert not set(ne["wikidataid"].dropna()) & {e["wikidata"] for e in europe}
