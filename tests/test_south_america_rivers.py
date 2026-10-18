"""South America's rivers (ADR 0012, stage 3): Natural Earth's lines checked one by one (wrong links,
lines running on into another river), and the rivers traced from HydroRIVERS. The checks against real
files skip when the data is not fetched or the map not built."""

from __future__ import annotations

import json

import geopandas as gpd
import pytest
import shapely

from pipeline.config import OUT, load_region
from pipeline.features import rivers
from pipeline.features.peaks import raw_file

SOURCES = rivers.manifest()
SOUTH_AMERICA = load_region("south_america")


def fetched(*sources: str) -> bool:
    return all(raw_file(SOURCES[s]).exists() for s in sources)


NE_FETCHED = fetched("ne_10m_rivers", "ne_10m_admin_0_countries", "ne_10m_admin_1", "gmba_v2_standard")


@pytest.fixture(scope="module")
def lines():
    if not NE_FETCHED:
        pytest.skip("Natural Earth or GMBA not fetched")
    return rivers.in_region([SOURCES[i] for i in rivers.natural_earth_ids(SOUTH_AMERICA["rivers"])], SOUTH_AMERICA)


def test_wrongly_linked_lines_are_relinked(lines):
    whole = lines[lines["piece_of"] == 0]
    linked = {int(n): q for n, q in zip(whole["ne_id"], whole["wikidataid"]) if not isinstance(q, float)}
    assert linked[1159109999] == "Q738745"    # "Rapel" is the Aconcagua
    assert linked[1159121723] == "Q745263"    # "Jamanxim" is the Teles Pires
    assert linked[1159109833] == "Q5286238"   # "Teles Pires" is the Do Sangue
    assert linked[1159109807] == "Q685475"    # "Santiago" is the Pastaza
    assert linked[1159121287] == "Q2166295"   # "Tumbes" is the Chira
    assert linked[1159121829] == "Q2091306"   # "Amapari" is the Araguari
    assert linked[1159118169] == "Q179396"    # the bot-linked "Paraná" carries the Paraguay
    assert linked[1159116483] == "Q270569"    # Pilcomayo, not a one-sitelink bot item
    assert linked[1159116437] == "Q1807293"   # the unlinked "Paraiba" is the Paraíba do Sul
    assert linked[1159112101] == "Q142148"    # "Indaiá" is the upper São Francisco


def test_lines_from_other_continents_are_gone(lines):
    ids = set(lines["ne_id"].astype(int))
    # The United States' Colorado (linked to Argentina's) and Mexico's Río Verde rows (linked through a
    # Brazilian row) are no longer pulled onto the map, and the lake centreline across Colhué Huapí is
    # dropped.
    assert not ids & {1159112855, 1159126271, 1159128913, 1159117149, 1159124755}
    assert lines.geometry.total_bounds[0] > -112


def test_pieces_go_to_their_rivers(lines):
    pieces = lines[lines["piece_of"] > 0]
    got = {}
    for q, g in zip(pieces["wikidataid"], pieces.geometry):
        got[q] = got.get(q, 0) + rivers.length_km(g)
    # The Ucayali line's head is the Tambo, Ene and Apurímac; the Paraguay's line starts up the
    # Cuiabá and runs on down the lower Paraná; the Tapajós's runs up the Juruena.
    for q in ["Q1480564", "Q934733", "Q214921", "Q998087", "Q127892", "Q472816", "Q3357334", "Q142604"]:
        assert got.get(q, 0) > 100, q
    # Cuiabá: cut where its water meets the Paraguay, not at Corumbá, 163 km lower (stage 10).
    assert 650 < got["Q998087"] < 700
    assert 1100 < got["Q127892"] < 1200        # lower Paraná and a delta channel
    # The Araguaia line's 24 km below the Araguaia's mouth is the Tocantins (stage 10).
    assert 20 < got["Q156054"] < 30


def test_a_traced_stretch_joins_its_natural_earth_line():
    ne_line = shapely.LineString([(0, 0), (0, 1)])
    river = {"geometry": ne_line, "provenance": "natural_earth"}
    stretch = {"geometry": shapely.LineString([(0.5, 2), (0.01, 1)]), "ne_name": "toy", "hyriv": {"mouth": 7, "segments": 3},
               "checked": "2026-10-06", "checked_by": "claude", "note": None}
    rivers.join_trace(river, stretch)            # 1.1 km apart: joined
    assert river["geometry"].geom_type == "LineString" and river["geometry"].coords[-1] in {(0, 0), (0.5, 2)}
    assert river["provenance"] == "natural_earth+hydrorivers" and river["hyriv"]["mouth"] == 7
    far = {**stretch, "geometry": shapely.LineString([(0.5, 2), (0.05, 1)])}   # 5.6 km apart
    with pytest.raises(ValueError, match="km from its Natural Earth line"):
        rivers.join_trace({"geometry": ne_line}, far)


def test_only_joins_entries_may_trace_a_natural_earth_river():
    net = rivers.Network(gpd.GeoDataFrame(
        {"HYRIV_ID": [1], "NEXT_DOWN": [0], "UPLAND_SKM": [10]},
        geometry=[shapely.LineString([(0, 1), (0, 0)])], crs="EPSG:4326").set_index("HYRIV_ID", drop=False))
    entry = {"wikidata": "Q1", "name": "toy", "mouth": 1, "checked": "2026-10-06"}
    with pytest.raises(ValueError, match="is in Natural Earth"):
        rivers.gapfill_rivers([entry], net, {"Q1"})
    with pytest.raises(ValueError, match="Natural Earth has no line"):
        rivers.gapfill_rivers([entry | {"joins": "natural_earth"}], net, set())
    traced, joins, unchecked = rivers.gapfill_rivers([entry | {"joins": "natural_earth"}], net, {"Q1"})
    assert not traced and len(joins) == 1 and not unchecked
    joins_entries = [e for e in rivers.read_gapfill() if e.get("joins")]
    # The Paraguay, the St. Lawrence (below its line; ADR 0014, stage 11), the Kagera, the Aras (owner's
    # decision, 2026-10-18) (owner's choices)
    assert sorted(e["wikidata"] for e in joins_entries) == ["Q134750", "Q179396", "Q179751", "Q2750140"]


@pytest.mark.skipif(not (OUT / "south_america" / "rivers.json").exists(), reason="South America rivers not built")
def test_built_map():
    index = json.loads((OUT / "south_america" / "rivers.json").read_text(encoding="utf-8"))
    by_q = {r["source_ids"]["wikidata"]: r for r in index["rivers"] if r["source_ids"]["wikidata"]}
    paraguay = by_q["Q179396"]
    assert by_q["Q270569"]["parent"] == paraguay["id"]          # Pilcomayo
    assert paraguay["parent"] == by_q["Q127892"]["id"]          # into the Paraná
    assert by_q["Q998087"]["parent"] == paraguay["id"]          # Cuiabá
    # The Paraguay is drawn from its source, its upper course traced and joined (stage 10).
    assert paraguay["geometry_source"] == "natural_earth+hydrorivers" and paraguay["source_ids"]["hyriv"] == 61256537
    assert index["attribution"]["hydrosheds"]
    geo = json.loads((OUT / "south_america" / "rivers.geojson").read_text(encoding="utf-8"))
    lines = {f["properties"]["id"]: shapely.geometry.shape(f["geometry"]) for f in geo["features"]}
    assert lines[paraguay["id"]].geom_type == "LineString" and rivers.length_km(lines[paraguay["id"]]) > 2000
    assert rivers.distance_km(lines[paraguay["id"]], (-57.68, -16.07)) < 5                # Cáceres
    # The Tocantins has no gap at Marabá: each part's end meets another within 1 km.
    parts = list(lines[by_q["Q156054"]["id"]].geoms)
    for p in parts:
        assert min(rivers.GEOD.inv(*p.coords[e], *q.coords[f])[2] for q in parts if q is not p
                   for e in (0, -1) for f in (0, -1)) < 1000
    w, s, e, n = SOUTH_AMERICA["bbox"]
    for f in geo["features"]:
        b = shapely.geometry.shape(f["geometry"]).bounds
        assert w <= b[0] and b[2] <= e and s <= b[1] and b[3] <= n, f["properties"]["id"]


def test_stage_3_gapfill_entries_are_checked_and_unique():
    entries = [e for e in rivers.read_gapfill() if str(e.get("mouth", "")).startswith("6")]
    assert len(entries) > 150
    assert all(e.get("checked") and e.get("checked_by") == "claude" for e in entries)
    qids = [e["wikidata"] for e in entries]
    assert len(qids) == len(set(qids))
    # Rivers Natural Earth draws (relinked instead) are not traced, nor is the Desaguadero, drawn from
    # an unnamed Natural Earth line (stage 11).
    assert not set(qids) & {"Q1047596", "Q1121956", "Q1948210", "Q2598070", "Q1308798", "Q1860767", "Q1343322"}


def test_stage_3_lines_found_by_tracing(lines):
    whole = lines[lines["piece_of"] == 0]
    linked = {int(n): q for n, q in zip(whole["ne_id"], whole["wikidataid"]) if not isinstance(q, float)}
    assert linked[1159121959] == "Q1047596"   # "Guainía" row: the Guaviare
    assert linked[1159109755] == "Q1121956"   # unnamed line: the Caura
    assert linked[1159127657] == "Q1860767"   # "Yapacaní": the Ichilo
    pieces = set(lines.loc[lines["piece_of"] > 0, "wikidataid"])
    assert {"Q3458640", "Q2749258", "Q2008077", "Q2029465"} <= pieces   # Guayabero, Manú, Pelotas, Jorquera


# --- stage 11: the river questions held since stage 3 ----------------------------------------------

def test_display_names_come_from_labels():
    item = {"labels": {"fr": "río Gualjaina"}}
    for name in ("Gualjaina", "Gualjaina River", "río Gualjaina"):
        assert rivers.checked_display_name(name, item, "toy") == name
    for made_up in ("Gualjaina Creek", "Tecka River", "Río Gualjaina River"):
        with pytest.raises(ValueError, match="not a name its Wikidata labels give"):
            rivers.checked_display_name(made_up, item, "toy")
    # " River" is added only to a label that had a leading word for river.
    with pytest.raises(ValueError):
        rivers.checked_display_name("Itonomas River River", {"labels": {"en": "Itonomas River"}}, "toy")


def test_a_rank_may_only_make_a_line_less_important():
    assert rivers.lower_rank({"ne_id": 1, "name": "toy", "rank": 7}, 2, "split") == (7, 6.0)
    for rank in (2, 1, 10):
        with pytest.raises(ValueError, match=r"higher \(less important\)"):
            rivers.lower_rank({"ne_id": 1, "name": "toy", "rank": rank}, 2, "split")


def test_stage_11_lines(lines):
    whole = lines[lines["piece_of"] == 0]
    linked = {int(n): q for n, q in zip(whole["ne_id"], whole["wikidataid"]) if not isinstance(q, float)}
    assert linked[1159123049] == "Q1343322"                       # unnamed line: the Desaguadero of Bolivia
    rank = {q: r for q, r in zip(lines["wikidataid"], lines["scalerank"]) if isinstance(q, str)}
    # The Ucayali and its upper course take the Marañón's rank; the Cuiabá, a side river, its own.
    assert rank["Q200952"] == rank["Q200174"] == 5
    for q in ("Q1480564", "Q934733", "Q214921"):                   # Tambo, Ene, Apurímac
        assert rank[q] == 5, q
    assert rank["Q998087"] == 7
    # Every other piece is its line's upper course and keeps the line's rank (owner's choice).
    ranked = [e for es in rivers.read_overrides()["split"].values() for e in es if e.get("rank") is not None]
    assert [e["wikidata"] for e in ranked] == ["Q998087"]


@pytest.mark.skipif(not (OUT / "south_america" / "rivers.json").exists(), reason="South America rivers not built")
def test_built_map_stage_11():
    index = json.loads((OUT / "south_america" / "rivers.json").read_text(encoding="utf-8"))
    by_q = {r["source_ids"]["wikidata"]: r for r in index["rivers"] if r["source_ids"]["wikidata"]}
    amazon = by_q["Q3783"]
    for q in ("Q26271", "Q5138059", "Q253986"):                   # Purus, Coari, Tefé: mouth the Solimões
        assert by_q[q]["parent"] == amazon["id"], q
        assert by_q[q]["mouth"][0] == {"wikidata": "Q2844812", "name": "Solimões", "id": amazon["id"]}
    desaguadero = by_q["Q1343322"]
    assert desaguadero["name"] == "Desaguadero River" and desaguadero["geometry_source"] == "natural_earth"
    assert by_q["Q378214"]["parent"] == desaguadero["id"]         # Mauri
    tuira, chucunaque = by_q["Q2516761"], by_q["Q1364359"]
    assert chucunaque["parent"] == tuira["id"] and tuira["parent"] is None
    assert {tuira["countries"][0], chucunaque["countries"][0]} == {"Panama"}
    names = {q: by_q[q]["name"] for q in ("Q3648711", "Q73940", "Q21849812", "Q21840184", "Q1451369")}
    assert names == {"Q3648711": "Illapel River", "Q73940": "Apaporis River", "Q21849812": "Arias River",
                     "Q21840184": "Gualjaina River", "Q1451369": "Itonomas River"}
    assert by_q["Q200952"]["min_zoom"] == by_q["Q200174"]["min_zoom"] > amazon["min_zoom"] == 0
    assert by_q["Q214921"]["min_zoom"] == by_q["Q200952"]["min_zoom"]
