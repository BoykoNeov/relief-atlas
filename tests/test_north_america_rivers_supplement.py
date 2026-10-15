"""Natural Earth's North America river supplement on the North America map (ADR 0014, stage 14): rows keyed
once (shared and repeated IDs, rows without geometry), lines checked one by one (drops, cuts, relinks),
lines along a traced river held out of the map, and no river drawn twice. The checks against real files
skip when the data is not fetched or the map not built."""

from __future__ import annotations

import json

import geopandas as gpd
import pandas as pd
import pytest
import shapely

from pipeline.config import OUT, load_region
from pipeline.features import rivers
from pipeline.features.peaks import raw_file

SOURCES = rivers.manifest()
NORTH_AMERICA = load_region("north_america")


def fetched(*sources: str) -> bool:
    return all(raw_file(SOURCES[s]).exists() for s in sources)


@pytest.fixture(scope="module")
def lines():
    if not fetched("ne_10m_rivers", "ne_10m_rivers_north_america", "ne_10m_admin_0_countries", "ne_10m_admin_1"):
        pytest.skip("Natural Earth not fetched")
    return rivers.in_region([SOURCES[i] for i in rivers.natural_earth_ids(NORTH_AMERICA["rivers"])], NORTH_AMERICA)


@pytest.fixture(scope="module")
def built():
    path = OUT / "north_america" / "rivers.json"
    if not path.exists():
        pytest.skip("North America rivers not built")
    with path.open(encoding="utf-8") as f:
        index = json.load(f)
    with path.with_suffix(".geojson").open(encoding="utf-8") as f:
        geo = json.load(f)
    return index, {ft["properties"]["id"]: shapely.geometry.shape(ft["geometry"]) for ft in geo["features"]}


def test_the_region_reads_the_supplement():
    assert rivers.natural_earth_ids(NORTH_AMERICA["rivers"]) == ["ne_10m_rivers", "ne_10m_rivers_north_america"]


def test_rows_are_keyed_once(lines):
    whole = lines[lines["piece_of"] == 0]
    ids = whole["ne_id"].astype("int64")
    sup = whole[ids >= 10**12]
    # The supplement's repeated IDs are numbered (ID x 1000 + order), so each of its rows has one key...
    assert len(sup) > 1000 and not sup["ne_id"].duplicated().any()
    # ...the two IDs it shares with the main file stay the main file's (the Thelon's head is relinked there),
    assert set(whole.loc[whole["ne_id"] == 1730008699, "wikidataid"]) == {"Q2416760"}
    # and no row is without geometry.
    assert not (lines.geometry.isna() | lines.geometry.is_empty).any()


def test_numbering_and_shared_ids(tmp_path, monkeypatch):
    """A later file's row with an earlier file's ID is left out; repeated IDs are numbered in file order;
    rows without geometry are left out; unlinked touching rows of one name in a supplement are one river."""
    def write(name, rows, geoms):
        df = gpd.GeoDataFrame(pd.DataFrame(rows), geometry=geoms, crs="EPSG:4326")
        path = tmp_path / f"{name}.shp"
        df.to_file(path)
        return {"path": path}
    cols = lambda n, names, q: {"ne_id": n, "name": names, "wikidataid": q, "featurecla": ["River"] * len(n),
                                "scalerank": [10] * len(n), "min_zoom": [6.0] * len(n), "rivernum": list(range(len(n))),
                                **{f"name_{lang}": [None] * len(n) for lang in rivers.LANGS}}
    line = lambda y, x0=0, x1=1: shapely.LineString([(x0, y), (x1, y)])
    main = write("main", cols([1, 2], [None, "A"], [None, "Q1"]), [line(0), line(1)])
    sup = write("sup", cols([1, 5, 5, 6, 7], [None, "B", "B", "C", "D"], [None] * 5),
                [line(2), line(3, 0, 1), line(3, 1, 2), line(4), None])
    monkeypatch.setattr(rivers, "ne_path", lambda s: s["path"])
    none = {"wikidata": {}, "drop": {}, "split": {}, "drawn_as": {}}
    ne = rivers.read_natural_earth([main, sup], overrides=none)
    assert sorted(ne["ne_id"].astype("int64")) == [1, 2, 6, 5001, 5002]
    groups = rivers.natural_earth_rivers(ne)
    b = [g for g in groups if g["ne_name"] == "B"]
    assert len(b) == 1 and sorted(b[0]["ne_ids"]) == [5001, 5002]     # one river, though its rows' numbers differ


def test_drops(lines):
    ids = set(lines["ne_id"].astype("int64"))
    # Lake centrelines beyond a mouth or above a source: Lake Champlain from the Winooski, Lake Nipigon
    # from the Gull, Great Bear Lake from the Haldane, Kusawa Lake above the Takhini, Iliamna Lake from
    # the Newhalen.
    assert not ids & {1159140499002, 1159127417002, 1159135145002, 1159143555, 1159141385002}
    # Rows linked to a river they are not: the Chaudière above Lac Mégantic, a second "Kazan" course east
    # of the Kazan, the Du Sable above its source.
    assert not ids & {1159112825, 1159133747001, 1159113805}


def test_relinks(lines):
    whole = lines[lines["piece_of"] == 0]
    linked = {int(n): q for n, q in zip(whole["ne_id"], whole["wikidataid"]) if isinstance(q, str)}
    assert linked[1159139567] == "Q2054792"      # the "York" row is the Pamunkey
    assert linked[1159107225] == "Q7057844"      # a "Cape Fear" row is the Northeast Cape Fear
    assert linked[1159138819] == "Q123246573"    # "North Wichita", linked to the Wichita
    assert linked[1159130017001] == "Q72673"     # the Manitoba Hayes, linked to the Nunavut Hayes
    assert linked[1159129445001] == "Q15124871"  # the Pipestone of Ontario, linked to the Winisk
    assert linked[1159138111] == "Q7335319"      # a "Sabinas" linked to an empty item
    assert 1159110205 not in linked              # the Laja's empty item: drawn under Natural Earth's name


def test_cuts(lines):
    pieces = lines[lines["piece_of"] > 0]
    got = {}
    for q, g in zip(pieces["wikidataid"], pieces.geometry):
        got[q] = got.get(q, 0) + rivers.length_km(g)
    assert got.get("Q1138366", 0) > 15          # the Mohican's line below its mouth is the Walhonding
    assert got.get("Q4920789", 0) > 10          # and above its source the Black Fork
    assert got.get("Q35325071", 0) > 5          # the Wichita's line above its source: the South Wichita
    assert got.get("Q3312631", 0) > 20          # the Teedriinjik's: the Ch'idriinjik


def test_held_rows_decided():
    """The owner decided the held rows (2026-10-15): none is held; the lines along traced rivers are
    dropped and the traces kept."""
    import yaml
    with rivers.OVERRIDES.open(encoding="utf-8") as f:
        o = yaml.safe_load(f)
    assert not [e for s in o.values() if isinstance(s, list) for e in s if isinstance(e, dict) and e.get("held")]
    kept = [e for e in o["drop"] if "the trace is kept" in " ".join(e["why"].split())]
    assert len(kept) >= 477
    beluga = next(e for e in o["wikidata"] if e["ne_id"] == 1159141477)
    assert beluga["wikidata"] is None


def supplement_ids():
    import pyogrio
    from pipeline.features.rivers import ne_path
    raw = set(pyogrio.read_dataframe(ne_path(SOURCES["ne_10m_rivers_north_america"]), columns=["ne_id"],
                                     read_geometry=False)["ne_id"].astype("int64"))
    main = set(pyogrio.read_dataframe(ne_path(SOURCES["ne_10m_rivers"]), columns=["ne_id"],
                                      read_geometry=False)["ne_id"].astype("int64"))
    return raw - main


def from_supplement(r, sup) -> bool:
    return any(n >= 10**12 or n in sup for n in r["source_ids"]["ne"])


def test_no_river_drawn_twice_along_a_trace(built):
    """Supplement lines along a traced river are held out: no feature made of supplement rows lies along
    a traced line for more than half its length (the Cheboygan, the Kuzkwa and two Delta bayous meet
    their neighbours only where they join)."""
    if not fetched("ne_10m_rivers", "ne_10m_rivers_north_america"):
        pytest.skip("Natural Earth not fetched")
    sup = supplement_ids()
    index, geoms = built
    traced = [r for r in index["rivers"] if r["geometry_source"] == "hydrorivers"]
    tg = shapely.STRtree([geoms[r["id"]] for r in traced])
    checked = 0
    for r in index["rivers"]:
        if r["geometry_source"] != "natural_earth" or not from_supplement(r, sup):
            continue
        g = geoms[r["id"]]
        pts = [g.interpolate(i / 20, normalized=True) for i in range(21)]
        near = [any(geoms[traced[k]["id"]].distance(p) < 0.02 for k in tg.query(p.buffer(0.02))) for p in pts]
        assert sum(near) / len(near) <= 0.5, r["name"]
        checked += 1
    assert checked > 1000


def test_traced_rivers_keep_their_lines(built):
    index, _ = built
    by_q = {r["source_ids"]["wikidata"]: r for r in index["rivers"] if r["source_ids"]["wikidata"]}
    # Rivers the supplement draws too stay traced (owner's decision; Colorado of Texas, Kootenay).
    for q in ["Q847785", "Q2262", "Q1468723"]:
        assert by_q[q]["geometry_source"] == "hydrorivers" and not by_q[q]["source_ids"]["ne"], q
    # The St. Lawrence keeps its line: no supplement row joins it.
    assert all(n < 10**12 for n in by_q["Q134750"]["source_ids"]["ne"])
    # Ontario's Mississippi is drawn from the supplement, from Mackavoy Lake to the Ottawa.
    assert set(by_q["Q1503538"]["source_ids"]["ne"]) == {1159125519, 1159125551}
    # The Beluga at Cook Inlet is drawn unlinked, under Natural Earth's name.
    beluga = [r for r in index["rivers"] if 1159141477 in (r["source_ids"]["ne"] or [])]
    assert len(beluga) == 1 and not beluga[0]["source_ids"]["wikidata"] and beluga[0]["name"].startswith("Beluga")


def test_unlinked_pieces_of_one_name_are_one_river(built):
    if not fetched("ne_10m_rivers", "ne_10m_rivers_north_america"):
        pytest.skip("Natural Earth not fetched")
    sup = supplement_ids()
    index, geoms = built
    unlinked = [r for r in index["rivers"] if not r["source_ids"]["wikidata"]
                and all(n >= 10**12 or n in sup for n in r["source_ids"]["ne"])]
    by_name = {}
    for r in unlinked:
        by_name.setdefault(r["name"], []).append(geoms[r["id"]])
    for name, gs in by_name.items():
        for i, a in enumerate(gs):
            for b in gs[i + 1:]:
                assert a.distance(b) > 0.001, name
