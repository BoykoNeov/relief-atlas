"""Europe and the Americas, owner's decisions of 2026-10-18 (ADR 0011, 0012 and 0014): the Echo Peaks as
one peak, Wikipedia's disambiguators left out of peak names, wrong one-language labels dropped from
Wikidata's labels too (`drop_langs`), and North America's "... Hills" group records dropped. Checked on
the built outputs and the fix files; no internal ID is asserted."""

from __future__ import annotations

import json
import math

import pytest
import yaml

from pipeline.config import OUT
from pipeline.features import terrain

FIXES = OUT.parents[1] / "pipeline" / "features"
ECHO_ITEMS = ["Q121069182", "Q121069144", "Q121069204", "Q121069235", "Q120731257", "Q121069293",
              "Q121069320", "Q121069422", "Q121069443", "Q121069464", "Q121069480"]   # Echo Peak #0 to #9


def _load(region: str, layer: str):
    path = OUT / region / f"{layer}.json"
    if not path.exists():
        pytest.skip(f"{region} {layer} not built")
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def _m(a, b) -> float:
    lat = math.radians((a[1] + b[1]) / 2)
    return math.hypot((a[0] - b[0]) * math.cos(lat), a[1] - b[1]) * 111320


@pytest.fixture(scope="module")
def peaks():
    out = {}
    for region in ("europe", "south_america", "north_america"):
        by_wd, by_gn, notes = {}, {}, {}
        index = _load(region, "peaks")
        for p in index["peaks"]:
            by_wd.setdefault(p["source_ids"]["wikidata"], []).append(p)
            by_gn.setdefault(p["source_ids"]["geonames"], []).append(p)
            for h in p["facts"].get("height_m", []):
                notes.setdefault(h["note"].split(",")[0], []).append(p)
        out[region] = (by_wd, by_gn, notes, index)
    return out


# --- 1. Echo Peaks ----------------------------------------------------------------------------------------

def test_echo_peaks_are_one_peak_drawn_at_number_0(peaks):
    by_wd, by_gn, notes, _ = peaks["north_america"]
    found = {id(p): p for q in ECHO_ITEMS for p in notes.get(q, [])}
    found |= {id(p): p for p in by_gn.get(5345290, [])}
    [echo] = found.values()
    assert echo["name"] == "Echo Peaks"
    assert echo["source_ids"]["geonames"] == 5345290
    assert echo["facts"]["height_m"][0]["value"] == 3367
    assert echo["facts"]["height_m"][0]["note"].startswith("Q121069182")
    assert _m(echo["coord"], [-119.402526, 37.833694]) < 5      # Echo Peak #0's point
    assert {h["note"].split(",")[0] for h in echo["facts"]["height_m"]} >= set(ECHO_ITEMS)


# --- 2. Disambiguators --------------------------------------------------------------------------------------

@pytest.mark.parametrize("region, source, sid, name", [
    ("europe", "geonames", 12902730, "Okolchitsa"),              # "Okolchitsa (peak)"
    ("europe", "geonames", 3302853, "Croaghaun"),                # "Croaghaun, County Carlow"
    ("europe", "geonames", 3187966, "Veliki Vrh"),               # "Veliki vrh (Veža)", GeoNames' spelling
    ("europe", "wikidata", "Q11943369", "Puig Estela"),          # bare name from the item's own labels
    ("europe", "wikidata", "Q3113145", "Gradina"),               # "Gradina, Zlatibor", no GeoNames record
    ("south_america", "geonames", 3921825, "Q'asiri"),
    ("south_america", "geonames", 3877418, "Cerro Pan de Azúcar"),
    ("south_america", "wikidata", "Q17777889", "Pucasaya"),
    ("north_america", "geonames", 5577088, "Flagstaff Mountain"),  # "Flagstaff Mountain, Boulder, Colorado"
    ("north_america", "geonames", 5654852, "Mount Gould"),
    ("north_america", "geonames", 3559479, "El Yunque"),
    ("north_america", "wikidata", "Q5645440", "Cerro Rabón"),    # "Cerro rabón, Oaxaca"
])
def test_disambiguators_left_out(peaks, region, source, sid, name):
    by_wd, by_gn, _, _ = peaks[region]
    [p] = (by_gn if source == "geonames" else by_wd)[sid]
    assert p["name"] == name


def test_qualifiers_and_other_spellings_are_not_stripped(peaks):
    _, by_gn, _, _ = peaks["europe"]
    by_wd = peaks["europe"][0]
    # GeoNames' inverted "store" (Store Skålnatten) is part of the name, not a disambiguator.
    assert by_gn[3139408][0]["name"] == "Skålnatten,store"
    # Only a French label gives "Rosskopf", another spelling: the label's qualifier is cut off instead
    # (`trim`, owner's decision of 2026-10-18; tests/test_peak_qualifiers.py).
    assert by_wd["Q1735799"][0]["name"] == "Roßkopf"


def test_disambiguator_entries_are_one_section_keyed_on_records():
    entries = yaml.safe_load((FIXES / "peak_overrides.yaml").read_text(encoding="utf-8"))["name"]
    mine = [e for e in entries if "Owner's decision (2026-10-18): all such names" in e["why"]]
    assert len(mine) == 181
    assert len({e["key"] for e in mine}) == len(mine)
    assert all(e["key"].split(":")[0] in ("geonames", "wikidata") for e in mine)
    assert not any("(" in e["name"] or "," in e["name"] for e in mine)


# --- 3. drop_langs filters Wikidata's labels too ------------------------------------------------------------

def test_kept_names_drops_the_listed_languages_whatever_the_source():
    names = {"en": "Sechura Desert", "es": "Desierto de Sechura", "pt": "Deserto de Nazca"}
    assert terrain.kept_names(names, {"drop_langs": ["pt"]}) == {"en": "Sechura Desert", "es": "Desierto de Sechura"}
    assert terrain.kept_names(names, None) == names
    assert terrain.kept_names(names, {"name": "Sechura"}) == names


def test_sechura_loses_its_portuguese_nazca_label():
    feats = {f["source_ids"]["wikidata"]: f for f in _load("south_america", "terrain")["features"]}
    sechura = feats["Q939994"]
    assert "pt" not in sechura["names"]
    assert sechura["names"]["es"] == "Desierto de Sechura" and sechura["names"]["fr"] == "Désert de Sechura"
    assert sechura["name"] == "Sechura Desert"


def test_chihuahuan_desert_loses_its_spanish_monterrey_name():
    feats = {f["source_ids"]["ne"]: f for f in _load("north_america", "terrain")["features"]}
    desert = feats[1159103641]
    assert desert["source_ids"]["wikidata"] == "Q855658"
    assert "es" not in desert["names"]
    assert desert["names"]["pt"] == "Deserto de Chihuahua" and desert["names"]["en"] == "Chihuahuan Desert"


# --- 4. "... Hills" group records ---------------------------------------------------------------------------

def test_hills_group_records_are_not_drawn(peaks):
    by_wd, by_gn, notes, index = peaks["north_america"]
    for gid in (4780448, 5676805, 5744726, 5285275, 5876976):   # Prospect, Scratchgravel, Painted,
        assert gid not in by_gn and f"GeoNames {gid}" not in notes  # Black and Twin Hills
    for q in ("Q49064240", "Q7438852", "Q5978455"):                # their items, dropped with them
        assert q not in by_wd and q not in notes
    left = [p["name"] for p in index["peaks"] if (p["name"] or "").endswith("Hills") and "height_m" in p["facts"]]
    assert sorted(left) == ["Old Man of the Hills", "Steamboat Hills"]   # a summit; held for the owner


def test_old_man_of_the_hills_stays(peaks):
    _, by_gn, _, _ = peaks["north_america"]
    [p] = by_gn[5669928]
    assert p["name"] == "Old Man of the Hills" and p["source_ids"]["wikidata"] == "Q49058484"
