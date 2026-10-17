"""Oceania's rivers traced from HydroRIVERS outside Australia (ADR 0015, stage 4): New Zealand, New Guinea
and the Pacific islands. The checks against real files skip when the data is not fetched or the map not
built. Keyed on Wikidata IDs and HydroRIVERS mouth segments, never on internal IDs."""

from __future__ import annotations

import json

import pytest
import shapely

from pipeline.config import OUT, load_region
from pipeline.features import rivers
from pipeline.features.peaks import raw_file

SOURCES = rivers.manifest()
OCEANIA = load_region("oceania")

# Wikidata item: HydroRIVERS mouth segment, for every checked trace of the stage.
TRACED = {
    "Q1633207": 50497293,   # Rewa
    "Q1496618": 50497707,   # Sigatoka
    "Q779872": 50487189,    # Ba
    "Q2078399": 50498660,   # Navua
    "Q3715295": 50476723,   # Dreketi
    "Q742926": 50423481,    # Merauke (Maro)
    "Q694188": 50342431,    # Pulau (Eilanden)
    "Q2095309": 50404088,   # Strickland, at Everill Junction
    "Q1900767": 50377460,   # Markham
    "Q1741220": 50402026,   # Kikori
    "Q2074564": 50399698,   # Turama
    "Q2017009": 50359794,   # Ok Tedi
    "Q349382": 50433662,    # Matanikau
    "Q349460": 50433505,    # Lunga
}
HELD = {"Q1548977", "Q791289"}   # the Undir (Lorentz) and the Avon / Ōtakaro: not drawn
BALIEM, PULAU, FLY = "Q7942747", "Q694188", "Q739751"


def entries() -> dict:
    return {e["wikidata"]: e for e in rivers.read_gapfill() if str(e["mouth"]).startswith("50")}


def test_entries():
    got = entries()
    for q, mouth in TRACED.items():
        assert got[q]["mouth"] == mouth and got[q].get("checked"), q
    for q in HELD:
        assert q in got and not got[q].get("checked"), q
    # The Markham starts at GeoNames' Umi River point, not up the Watut (the larger branch).
    assert got["Q1900767"]["source_by_hand"] and got["Q1900767"]["source"] == [146.18328, -6.23259]


def test_baliem_fixes():
    o = rivers.read_overrides()
    assert o["wikidata"][1159122407]["flows_into"] == PULAU
    (cut,) = [e for e in o["split"][1159122407]]
    assert cut["wikidata"] is None          # the Pulau's lower course, which its trace draws


def test_baliem_line_ends_at_its_mouth():
    if not all(raw_file(SOURCES[s]).exists() for s in ("ne_10m_rivers", "ne_10m_admin_0_countries", "ne_10m_admin_1")):
        pytest.skip("Natural Earth not fetched")
    lines = rivers.in_region([SOURCES[i] for i in rivers.natural_earth_ids(OCEANIA["rivers"])], OCEANIA)
    baliem = lines[lines["ne_id"].astype(int) == 1159122407]
    assert len(baliem) == 1 and 310 < rivers.length_km(baliem.geometry.iloc[0]) < 335
    assert not (lines["piece_of"] == 1159122407).any()
    assert rivers.distance_km(baliem.geometry.iloc[0], (138.363, -5.679)) > 30   # no longer reaches the coast


@pytest.fixture(scope="module")
def built():
    path = OUT / "oceania" / "rivers.json"
    if not path.exists():
        pytest.skip("Oceania's rivers not built")
    index = json.loads(path.read_text(encoding="utf-8"))
    geo = json.loads((OUT / "oceania" / "rivers.geojson").read_text(encoding="utf-8"))
    shapes = {f["properties"]["id"]: shapely.geometry.shape(f["geometry"]) for f in geo["features"]}
    by_q = {r["source_ids"]["wikidata"]: r | {"shape": shapes[r["id"]]} for r in index["rivers"] if r["source_ids"]["wikidata"]}
    return index, by_q


def test_traced_rivers_drawn(built):
    index, by_q = built
    for q, mouth in TRACED.items():
        assert by_q[q]["geometry_source"] == "hydrorivers" and by_q[q]["source_ids"]["hyriv"] == mouth, q
    assert not HELD & set(by_q)
    assert {"Undir River", "Avon River / Ōtakaro"} <= set(index["stats"]["unchecked"])


def test_nesting(built):
    _, by_q = built
    ids = {r["id"]: q for q, r in by_q.items()}
    assert ids[by_q["Q2017009"]["parent"]] == FLY        # Ok Tedi
    assert ids[by_q["Q2095309"]["parent"]] == FLY        # Strickland
    assert ids[by_q[BALIEM]["parent"]] == PULAU


def test_shapes(built):
    _, by_q = built
    # The Markham stays in its valley: up the Watut it reached 7.49 S near Bulolo.
    assert by_q["Q1900767"]["shape"].bounds[1] > -6.8
    # The Strickland reaches up the Lagaip past the Porgera's mouth (GeoNames 2088141).
    assert rivers.distance_km(by_q["Q2095309"]["shape"], (143.04907, -5.26483)) < 2
    # The Pulau carries its lower course to the delta, which the Baliem no longer does.
    assert rivers.distance_km(by_q[PULAU]["shape"], (138.423, -5.656)) < 1
    assert rivers.distance_km(by_q[BALIEM]["shape"], (138.423, -5.656)) > 30
