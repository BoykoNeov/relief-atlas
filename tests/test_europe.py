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
    ne = rivers.in_region(SOURCES[EUROPE["rivers"]["natural_earth"]], EUROPE)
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
