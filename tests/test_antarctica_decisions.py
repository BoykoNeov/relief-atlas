"""The owner's decisions of 2026-10-18 on the Antarctica map's held items (ADR 0016, stages 2 and 3): three
peaks, the ice domes' own type, the features under the ice, two regions not drawn and the table mountains.
Checked on the built files by source ID (no feature IDs asserted); skips when the map is not built."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from pipeline.config import OUT

PEAKS_OUT = OUT / "antarctica" / "peaks.json"
TERRAIN_OUT = OUT / "antarctica" / "terrain.json"
DATA_TS = Path(__file__).resolve().parents[1] / "app" / "src" / "data.ts"


@pytest.fixture(scope="module")
def peaks():
    if not PEAKS_OUT.exists():
        pytest.skip("Antarctica peaks not built")
    with PEAKS_OUT.open(encoding="utf-8") as f:
        index = json.load(f)
    by = {}
    for p in index["peaks"]:
        for s, v in p["source_ids"].items():
            if v is not None:
                by.setdefault(f"{s}:{v}", []).append(p)
    return by


@pytest.fixture(scope="module")
def terrain():
    if not TERRAIN_OUT.exists():
        pytest.skip("Antarctica terrain not built")
    with TERRAIN_OUT.open(encoding="utf-8") as f:
        feats = json.load(f)["features"]
    by = {}
    for t in feats:
        by.setdefault(t["source_ids"]["wikidata"], []).append(t)
    return by


def test_teall_nunatak_at_wikidata_point(peaks):
    # GeoNames' 74°30' S put it 37 km north on a 2,630 m mountain; drawn at Wikidata's 74°50' S.
    [p] = peaks["wikidata:Q7691398"]
    assert p["coord"] == [162.55, -74.8333]
    assert p["facts"]["height_m"][0]["value"] == 1190  # fits neither point; kept as stated


def test_campbell_peak_off_mawson_peak(peaks):
    [p] = peaks["wikidata:Q5028131"]
    assert p["coord"] == [73.5333, -53.1]
    [mawson] = peaks["wikidata:Q2114101"]
    assert mawson["id"] != p["id"] and mawson["coord"] != p["coord"]


def test_vystrel_and_storebusen_are_one_peak(peaks):
    [p] = peaks["wikidata:Q7757072"]
    assert "wikidata:Q21472981" not in peaks and "geonames:6626113" not in peaks  # merged under Vystrel
    assert p["name"] == "Vystrel Mountain" and p["source_ids"]["geonames"] == 6627671
    assert p["facts"]["height_m"][0] == {"value": 1995, "source": "geonames", "note": "GeoNames 6627671, elevation"}
    assert p["coord"] == [15.06667, -71.61667]  # Vystrel's record


def test_misty_mountain_and_mont_des_brumes_stay_apart(peaks):
    [misty] = peaks["wikidata:Q109313394"]
    [brumes] = peaks["wikidata:Q31605571"]
    assert misty["id"] != brumes["id"]


def test_ice_domes(terrain):
    for q in ("Q593197", "Q3045552", "Q2007598", "Q7680307"):  # Domes A, C, F, Talos Dome
        [t] = terrain[q]
        assert t["type"] == "ice_dome" and t["outline"], t["name"]
        assert "Shown as an ice dome" in t["note"] and "Natural Earth classes it as a plateau" in t["note"]
    assert "Wikidata as a landform" in terrain["Q7680307"][0]["note"]


def test_under_the_ice(terrain):
    [shmidt] = terrain["Q7499628"]
    assert shmidt["type"] == "basin" and "under the ice sheet" in shmidt["note"]
    [vostochnaja] = terrain["Q4126470"]
    assert vostochnaja["type"] == "plain" and "under the ice sheet" in vostochnaja["note"]


def test_regions_not_drawn(terrain):
    assert "Q1134547" not in terrain  # Ellsworth Land
    assert "Q6884793" not in terrain  # Thorshavnheiane
    assert "Q21490401" in terrain  # the Mizuho Plateau, which Thorshavnheiane duplicates, stays


def test_table_mountains_are_plateaus(terrain):
    for q in ("Q21475687", "Q21475693", "Q21475694", "Q21475695", "Q21475755", "Q7138347", "Q7194947", "Q5687082"):
        [t] = terrain[q]
        assert t["type"] == "plateau" and "Wikidata classes it as a plain" in t["note"], t["name"]
    assert terrain["Q1157651"][0]["type"] == "plateau"  # Dais, a plateau in Wikidata


def test_terrain_count(terrain):
    # 113 after stage 3, less Ellsworth Land and Thorshavnheiane.
    assert sum(len(v) for v in terrain.values()) == 111


def test_every_built_terrain_type_has_an_app_label():
    """Every type in a built terrain file is a key of the app's TERRAIN_KINDS (app/src/data.ts)."""
    src = DATA_TS.read_text(encoding="utf-8")
    block = re.search(r"TERRAIN_KINDS: Record<TerrainType, string> = \{(.*?)\};", src, re.S).group(1)
    kinds = set(re.findall(r"^\s*(\w+):", block, re.M))
    union = re.search(r"export type TerrainType = ([^;]+);", src).group(1)
    assert kinds == set(re.findall(r'"(\w+)"', union))
    built = set()
    for path in OUT.glob("*/terrain.json"):
        with path.open(encoding="utf-8") as f:
            built |= {t["type"] for t in json.load(f)["features"]}
    if not built:
        pytest.skip("no terrain built")
    assert built <= kinds, built - kinds
