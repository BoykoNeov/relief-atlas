"""Africa and Asia, owner's decisions of 2026-10-18 (ADR 0009, ADR 0010; item 3 also ADR 0011): shown heights
of well-known summits where two records agree, playa outlines linked under Natural Earth's names, historical
states left out of the Countries line, the Yarlung Tsangpo under the Brahmaputra, the Aras's upper course
traced and joined. Asserts on source IDs only."""

from __future__ import annotations

import json

import pytest
from pyproj import Geod
from shapely.geometry import shape

from pipeline.config import OUT
from pipeline.features import naming, rivers, terrain

GEOD = Geod(ellps="WGS84")
HISTORICAL = {"Soviet Union", "Russian Empire", "French Mandate for Syria and the Lebanon",
              "Lands of the Bohemian Crown", "Kingdom of Poland"}


def load(region, layer):
    path = OUT / region / f"{layer}.json"
    if not path.exists():
        pytest.skip(f"{region} {layer} not built")
    with path.open(encoding="utf-8") as f:
        d = json.load(f)
    return d.get("features") or d.get(layer) or d.get("peaks")


# --- Historical states (item 3) ---------------------------------------------------------------------

def test_countries_drops_historical_states():
    assert naming.HISTORICAL == HISTORICAL
    assert naming.countries(["Soviet Union", "Russia", "Russian Empire"], None) == ["Russia"]
    assert naming.countries(["Lands of the Bohemian Crown", "Kingdom of Poland", "Germany", "Poland"], None) \
        == ["Germany", "Poland"]
    assert naming.countries(["Syria", "Israel"], None) == ["Syria", "Israel"]


@pytest.mark.parametrize("region,layer", [("asia", "rivers"), ("asia", "terrain"),
                                          ("europe", "rivers"), ("europe", "terrain")])
def test_no_historical_state_in_countries_line(region, layer):
    feats = load(region, layer)
    assert not [f["name"] for f in feats if HISTORICAL & set(f.get("countries") or [])]
    by_wd = {f["source_ids"]["wikidata"]: f for f in feats}
    expected = {("asia", "rivers"): {"Q1054311": ["Russia"]},                       # Upper Angara
                ("asia", "terrain"): {"Q83210": ["Syria", "Israel"],                 # Golan Heights
                                      "Q1358976": ["Kazakhstan", "Russia"]},         # Ryn Desert
                ("europe", "rivers"): {"Q2324221": ["Russia"]},                      # Pshish
                ("europe", "terrain"): {"Q653732": ["Germany", "Poland"]}}           # Lubusz Land
    for qid, countries in expected[(region, layer)].items():
        assert by_wd[qid]["countries"] == countries, qid


# --- The Yarlung Tsangpo and the Aras (items 4 and 5) -----------------------------------------------

def test_override_and_gapfill_entries():
    [yarlung] = [e for e in rivers.read_overrides()["wikidata"].values() if e["wikidata"] == "Q3244259"]
    assert yarlung["flows_into"] == "Q45403"
    [aras] = [e for e in rivers.read_gapfill() if e["wikidata"] == "Q179751"]
    assert aras["joins"] == "natural_earth" and aras["mouth"] == 20611621 and aras["checked"]
    assert aras["source"] == [41.32823, 39.33792]          # Wikidata's source point (P625, river source)


@pytest.mark.skipif(not (OUT / "asia" / "rivers.json").exists(), reason="Asia rivers not built")
def test_asia_rivers_built():
    index = {r["source_ids"]["wikidata"]: r for r in load("asia", "rivers")}
    with (OUT / "asia" / "rivers.geojson").open(encoding="utf-8") as f:
        geoms = {g["properties"]["id"]: shape(g["geometry"]) for g in json.load(f)["features"]}
    assert index["Q3244259"]["parent"] == index["Q45403"]["id"]
    aras = index["Q179751"]
    assert aras["geometry_source"] == "natural_earth+hydrorivers" and aras["source_ids"]["hyriv"] == 20611621
    g = geoms[aras["id"]]
    assert g.geom_type == "LineString"
    assert 850 < GEOD.geometry_length(g) / 1000 < 875
    # It starts in the Bingöl Mountains, by Wikidata's source point, and passes the Çobandede Bridge
    # (Q6471500) at Köprüköy.
    head = g.coords[0]
    assert GEOD.inv(*head, 41.32823, 39.33792)[2] < 5000
    assert g.distance(shape({"type": "Point", "coordinates": [41.88863, 39.96985]})) < 0.01
    # The Akhurian still ends on it, and still nests under it.
    assert index["Q1996981"]["parent"] == aras["id"]
    assert g.distance(shape({"type": "Point", "coordinates": geoms[index["Q1996981"]["id"]].coords[-1]})) < 1e-6


# --- Playa outlines linked under Natural Earth's names (item 2) ---------------------------------------

LINKED = {1159110935: ("Q6559285", "Kavir-e Namak"), 1159111165: ("Q110471991", "Hamun-i-Mashkel"),
          1159111299: ("Q596768", "Daqq-e Patergan"), 1159111535: ("Q33244087", "Hamun-e Saberi"),
          1159111877: ("Q9171586", "Biger Nuur"), 1159111923: ("Q28809433", "Gaxun Nur")}
UNLINKED = {1159111423: "Hamun Lake", 1159111731: "Haj Aligholi Salt Lake",
            1159111835: "Kavīr-e Namak-e Sīrjān", 1159111857: "Hamun-i-Lora"}


def test_natural_earth_name_entries_are_checked(tmp_path):
    def entries(text):
        p = tmp_path / "o.yaml"
        p.write_text(text, encoding="utf-8")
        return terrain.read_overrides(p)
    link = "wikidata:\n  - ne_id: 1\n    wikidata: Q1\n"
    assert entries(link + "name:\n  - ne_id: 1\n    natural_earth_name: true\n")
    for bad in ("name:\n  - ne_id: 2\n    natural_earth_name: true\n",              # outline not linked
                "name:\n  - ne_id: 1\n    natural_earth_name: true\n    name: X\n",  # a typed name too
                "name:\n  - wikidata: Q1\n    natural_earth_name: true\n"):          # not keyed on the outline
        with pytest.raises(ValueError, match="natural_earth_name"):
            entries(link + bad)


def test_asia_playas_built():
    feats = load("asia", "terrain")
    by_ne = {f["source_ids"]["ne"]: f for f in feats if f["source_ids"].get("ne")}
    for ne_id, (qid, name) in LINKED.items():
        f = by_ne[ne_id]
        assert (f["source_ids"]["wikidata"], f["name"]) == (qid, name), ne_id
    assert by_ne[1159111877]["type"] == "salt_lake" and by_ne[1159111535]["type"] == "seasonal_lake"
    for ne_id in (1159110935, 1159111165, 1159111299, 1159111923):
        assert by_ne[ne_id]["type"] == "chott"
    for ne_id, name in UNLINKED.items():
        assert by_ne[ne_id]["source_ids"]["wikidata"] is None and by_ne[ne_id]["name"] == name
    # None of the linked items is drawn a second time as a point.
    qids = [f["source_ids"]["wikidata"] for f in feats]
    assert all(qids.count(q) == 1 for q, _ in LINKED.values())


# --- Shown heights of well-known summits (item 1) -----------------------------------------------------

def peaks_by_wd(region):
    out = {}
    for p in load(region, "peaks"):
        out.setdefault(p["source_ids"]["wikidata"], []).append(p)
    return out


def first(p):
    h = p["facts"]["height_m"][0]
    return h["value"], h["note"]


def test_shown_heights_where_two_records_agree():
    africa, asia, europe = peaks_by_wd("africa"), peaks_by_wd("asia"), peaks_by_wd("europe")
    assert first(africa["Q190562"][0]) == (4040, "GeoNames 2233386, elevation")               # Mount Cameroon
    assert first(asia["Q1261892"][0]) == (3000, "Natural Earth elevation point 1159105659")   # Jabal Sawda
    # Held with one fitting record only: unchanged. Khimsa (Asia and Europe) too: its 3,033 m is the shown
    # item's own second value, beside its 3,138 m, so not a second record that agrees.
    for m in (asia, europe):
        assert first(m["Q3196177"][0])[0] == 3138
    assert first(africa["Q253593"][0])[0] == 4844      # Mount Baker
    assert first(asia["Q168714"][0])[0] == 2850        # Tambora
    assert first(asia["Q680161"][0])[0] == 808         # Mount Nebo
    assert first(asia["Q7495310"][0])[0] == 7380       # Sherpi Kangri
