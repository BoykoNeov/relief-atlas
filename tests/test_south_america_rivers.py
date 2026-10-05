"""South America's rivers (ADR 0012, stage 3): Natural Earth's lines checked one by one (wrong links,
lines running on into another river), and the rivers traced from HydroRIVERS. The checks against real
files skip when the data is not fetched or the map not built."""

from __future__ import annotations

import json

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
    assert 800 < got["Q998087"] < 900          # Cuiabá
    assert 1100 < got["Q127892"] < 1200        # lower Paraná and a delta channel


@pytest.mark.skipif(not (OUT / "south_america" / "rivers.json").exists(), reason="South America rivers not built")
def test_built_map():
    index = json.loads((OUT / "south_america" / "rivers.json").read_text(encoding="utf-8"))
    by_q = {r["source_ids"]["wikidata"]: r for r in index["rivers"] if r["source_ids"]["wikidata"]}
    paraguay = by_q["Q179396"]
    assert by_q["Q270569"]["parent"] == paraguay["id"]          # Pilcomayo
    assert paraguay["parent"] == by_q["Q127892"]["id"]          # into the Paraná
    geo = json.loads((OUT / "south_america" / "rivers.geojson").read_text(encoding="utf-8"))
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
    # Rivers Natural Earth draws (relinked instead) are not traced, nor is the held Desaguadero.
    assert not set(qids) & {"Q1047596", "Q1121956", "Q1948210", "Q2598070", "Q1308798", "Q1860767", "Q1343322"}


def test_stage_3_lines_found_by_tracing(lines):
    whole = lines[lines["piece_of"] == 0]
    linked = {int(n): q for n, q in zip(whole["ne_id"], whole["wikidataid"]) if not isinstance(q, float)}
    assert linked[1159121959] == "Q1047596"   # "Guainía" row: the Guaviare
    assert linked[1159109755] == "Q1121956"   # unnamed line: the Caura
    assert linked[1159127657] == "Q1860767"   # "Yapacaní": the Ichilo
    pieces = set(lines.loc[lines["piece_of"] > 0, "wikidataid"])
    assert {"Q3458640", "Q2749258", "Q2008077", "Q2029465"} <= pieces   # Guayabero, Manú, Pelotas, Jorquera
