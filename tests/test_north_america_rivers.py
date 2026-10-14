"""North America's rivers: Natural Earth's lines checked one by one (a canal, wrong and missing links,
lines running on into another river or across a lake, unnamed lines that are rivers). The checks
against real files skip when the data is not fetched or the map not built."""

from __future__ import annotations

import json

import pytest

from pipeline.config import OUT, load_region
from pipeline.features import rivers
from pipeline.features.peaks import raw_file

SOURCES = rivers.manifest()
NORTH_AMERICA = load_region("north_america")


def fetched(*sources: str) -> bool:
    return all(raw_file(SOURCES[s]).exists() for s in sources)


@pytest.fixture(scope="module")
def lines():
    if not fetched("ne_10m_rivers", "ne_10m_admin_0_countries", "ne_10m_admin_1"):
        pytest.skip("Natural Earth not fetched")
    return rivers.in_region([SOURCES[i] for i in rivers.natural_earth_ids(NORTH_AMERICA["rivers"])], NORTH_AMERICA)


def test_no_canal_and_no_lake_crossings(lines):
    ids = set(lines["ne_id"].astype(int))
    assert "Q7350" not in set(lines["wikidataid"].dropna())          # the Panama Canal
    # Lake centrelines across Lake Winnipeg (Red River of the North), Lake Pend Oreille (Clark Fork),
    # Lac Saint-Jean (Saguenay), Lake Nicaragua (San Juan) and Upper Klamath Lake are dropped.
    assert not ids & {1159114277, 1159114297, 1159119473, 1159122021, 1159125971, 1159112699, 1159113143}


def test_unlinked_and_wrongly_linked_lines(lines):
    whole = lines[lines["piece_of"] == 0]
    linked = {int(n): q for n, q in zip(whole["ne_id"], whole["wikidataid"]) if isinstance(q, str)}
    assert linked[1159113823] == "Q60974"      # "R. des Outaouais" is the Ottawa
    assert linked[1159128653] == "Q203862"     # "St.-Maurice"
    assert linked[1159122135] == "Q2419404"    # "Ula" is the Ulúa
    assert linked[1159126257] == "Q516248"     # "Atengo" is the Bolaños
    assert linked[1159119493] == "Q156006"     # the Red River of the North, not of the South
    assert linked[1159126931] == "Q1542859"    # Michigan's Grand River, not Ontario's
    assert linked[1159127455] == "Q422487"     # a "Cowpasture" row is the James
    assert linked[1159126241] == "Q2179140"    # the Moctezuma, not a canal item
    assert linked[1159124433] == "Q1542874"    # the San Juan of the Colorado Plateau
    assert linked[1159125861] == "Q18621114"   # and of Nuevo León, not one empty item for both
    assert linked[1159124321] == "Q104437"     # an unnamed line through Whitehorse is the Yukon
    assert 1159126271 in set(whole["ne_id"].astype(int)) and 1159126271 not in linked  # Chihuahua's "Verde"


def test_pieces_go_to_their_rivers(lines):
    pieces = lines[lines["piece_of"] > 0]
    got = {}
    for q, g in zip(pieces["wikidataid"], pieces.geometry):
        got[q] = got.get(q, 0) + rivers.length_km(g)
    assert 300 < got["Q1129913"] < 350          # the Alabama line's head is the Coosa
    assert 50 < got["Q1084490"] < 75            # and its foot the Mobile
    assert 480 < got["Q895385"] < 560           # the South Saskatchewan's head is the Bow
    assert 100 < got["Q1520726"] < 160          # the Pee Dee's head is the Yadkin
    assert 120 < got["Q617414"] < 135           # the Chattahoochee's foot is the Apalachicola


def test_built_map():
    path = OUT / "north_america" / "rivers.json"
    if not path.exists():
        pytest.skip("North America's rivers not built")
    index = json.loads(path.read_text(encoding="utf-8"))
    by_q = {r["source_ids"]["wikidata"]: r for r in index["rivers"] if r["source_ids"]["wikidata"]}
    assert "Q7350" not in by_q
    assert by_q["Q60974"]["name"] == "Ottawa River" and 1159113823 in by_q["Q60974"]["source_ids"]["ne"]
    assert by_q["Q156006"]["name"] == "Red River of the North"
    red = next(f["value"] for f in by_q["Q156032"]["facts"]["length_km"] if f["source"] == "computed")
    assert red < 1500                            # the Red River of the South alone
    assert by_q["Q203862"]["name"] == "Saint-Maurice River"


def test_traced_rivers():
    """HydroRIVERS gap-fill (2026-10-14): rivers with articles in 10 or more Wikipedias, checked one by one."""
    region = load_region("north_america")
    assert set(rivers.hydrorivers_ids(region["rivers"])) >= {"hydrorivers_na", "hydrorivers_ar"}
    path = OUT / "north_america" / "rivers.json"
    if not path.exists():
        pytest.skip("North America's rivers not built")
    index = json.loads(path.read_text(encoding="utf-8"))
    by_q = {r["source_ids"]["wikidata"]: r for r in index["rivers"] if r["source_ids"]["wikidata"]}
    assert index["stats"]["hydrorivers"] > 245
    for q in ["Q318435", "Q2262", "Q1152278", "Q1428859"]:     # Detroit, Kootenay, Little Colorado, Flint
        assert by_q[q]["geometry_source"] == "hydrorivers", q
    # The Tuira and Chucunaque, whose mouths are in Panama, are drawn here and on South America's map.
    assert by_q["Q1364359"]["parent"] == by_q["Q2516761"]["id"]
    # Not drawn (owner's decision, stage 11): the Chicago (a 5 km stub), the D and Roe (under 200 m).
    assert not {"Q643284", "Q1156321", "Q1410560"} & set(by_q)
