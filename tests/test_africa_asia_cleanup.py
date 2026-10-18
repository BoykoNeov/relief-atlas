"""Africa and Asia clean-up (2026-10-17): open items of ADR 0009 and ADR 0010 fixed under existing
rules, checked on the built peaks.json and rivers.json. Asserts on source IDs only."""

from __future__ import annotations

import json

import pytest
from pyproj import Geod
from shapely.geometry import shape

from pipeline.config import OUT

AFRICA = OUT / "africa"
ASIA = OUT / "asia"
GEOD = Geod(ellps="WGS84")


def load_peaks(path):
    with path.open(encoding="utf-8") as f:
        peaks = json.load(f)["peaks"]
    by_wd, by_gn = {}, {}
    for p in peaks:
        by_wd.setdefault(p["source_ids"]["wikidata"], []).append(p)
        by_gn.setdefault(p["source_ids"]["geonames"], []).append(p)
    return peaks, by_wd, by_gn


@pytest.fixture(scope="module")
def africa_peaks():
    if not (AFRICA / "peaks.json").exists():
        pytest.skip("Africa peaks not built")
    return load_peaks(AFRICA / "peaks.json")


@pytest.fixture(scope="module")
def asia_peaks():
    if not (ASIA / "peaks.json").exists():
        pytest.skip("Asia peaks not built")
    return load_peaks(ASIA / "peaks.json")


def shown(p):
    return p["facts"]["height_m"][0]["value"]


def test_stage3_pairs_merged_and_drawn_at_wikidata(africa_peaks):
    _, by_wd, by_gn = africa_peaks
    # Each Wikidata item and the GeoNames record ADR 0009 stage 3 took out are one peak, drawn at
    # Wikidata's point, on the summit.
    pairs = {"Q6919937": (342633, [38.2178, 13.2439]),      # Mount Bwahit, Bauhit
             "Q3049274": (2425533, [17.399, 20.8125]),      # Ehi Sunni, Ehi Soni
             "Q3196490": (157786, [33.78333, -9.23333]),    # Kyejo, Kiejo
             "Q3294585": (1060064, [49.7325, -14.449]),     # Marojejy, Marojezy
             "Q3322154": (2280437, [-7.637, 7.454])}        # Mont Tonkoui
    for qid, (gid, coord) in pairs.items():
        [p] = by_wd[qid]
        assert p["source_ids"]["geonames"] == gid, qid
        assert p["coord"] == coord, qid
        assert gid not in by_gn or by_gn[gid] == [p]
    # The other Mont Tonkoui, in another range, stays a peak of its own.
    assert by_gn[2280438][0]["source_ids"]["wikidata"] != "Q3322154"


def test_far_namesake_links_cut(africa_peaks):
    _, by_wd, by_gn = africa_peaks
    # Montaña del Cuervo (Lanzarote) is no longer drawn on Tenerife; GeoNames' Tenerife record is a
    # peak of its own.
    [tenerife] = by_gn[2519024]
    assert tenerife["source_ids"]["wikidata"] is None
    for p in by_wd.get("Q23987170", []):
        assert p["coord"][0] > -14.5          # on Lanzarote, if within a range at all
    # Mount Goma: the item is not drawn at South Kivu's Mont Goma.
    [goma] = by_gn[216280]
    assert goma["source_ids"]["wikidata"] is None
    # Omavanda: the item is drawn at its own point; GeoNames' record (now Omaheva) is apart.
    [omavanda] = by_wd["Q31783070"]
    assert omavanda["source_ids"]["geonames"] is None
    assert omavanda["coord"] == [13.0208, -17.2008]
    assert by_gn[3354519][0]["source_ids"]["wikidata"] is None


def test_shown_heights_africa(africa_peaks):
    _, by_wd, by_gn = africa_peaks
    # Dimitile: drawn on GeoNames' Le Dimitile, whose 1,800 m Copernicus confirms (1,814 m); not 2,200 m.
    [dimitile] = by_wd["Q3028104"]
    assert shown(dimitile) == 1800
    assert shown(by_gn[201759][0]) == 2588       # Mushabarara (Burundi)
    assert shown(by_gn[3368573][0]) == 1137                            # The Dome (Western Cape)
    assert shown(by_gn[340494][0]) == 1324                             # Asavyo
    # Held for the owner, unchanged: Mount Baker shows 4,844 m. Mount Cameroon shows 4,040 m since the
    # owner's decision of 2026-10-18 (two records agree on it; tests/test_africa_asia_decisions.py).
    assert shown(by_wd["Q253593"][0]) == 4844
    assert shown(by_wd["Q190562"][0]) == 4040


def test_shown_heights_asia(asia_peaks):
    _, by_wd, by_gn = asia_peaks
    assert shown(by_gn[34504][0]) == 2922        # Kūh-e Mūl Kūh
    assert shown(by_wd["Q485550"][0]) == 2695    # Anamudi, not Wikidata's 2,236 m
    assert shown(by_gn[611252][0]) == 3268       # Utviri, not 4,618 m
    # Held: Tambora keeps Wikidata's 2,850 m.
    assert shown(by_wd["Q168714"][0]) == 2850


def river_lines(region):
    with (OUT / region / "rivers.json").open(encoding="utf-8") as f:
        rivers = json.load(f)["rivers"]
    with (OUT / region / "rivers.geojson").open(encoding="utf-8") as f:
        geoms = {g["properties"]["id"]: shape(g["geometry"]) for g in json.load(f)["features"]}
    return {r["source_ids"]["wikidata"]: (r, geoms.get(r["id"])) for r in rivers}


def km(geom):
    return GEOD.geometry_length(geom) / 1000


@pytest.mark.skipif(not (AFRICA / "rivers.json").exists(), reason="Africa rivers not built")
def test_africa_rivers():
    rivers = river_lines("africa")
    # The Auob no longer runs on down the lower Nossob: it ends at its mouth at Twee Rivieren.
    auob, g = rivers["Q31857611"]
    assert 600 < km(g) < 620
    assert min(pt[1] for line in getattr(g, "geoms", [g]) for pt in line.coords) > -26.5
    # Natural Earth lines linked to their items (they had none).
    for qid, ne_id in {"Q9201098": 1159113949, "Q23938824": 1159113693, "Q12958300": 1159116551,
                       "Q65329720": 1159128749, "Q59993206": 1159128969, "Q4786422": 1159110173}.items():
        r, _ = rivers[qid]
        assert ne_id in r["source_ids"]["ne"], qid
    assert rivers["Q59993206"][0]["name"] == "Ligonha River"
    # Delta channels nest under no river.
    assert rivers["Q9201098"][0]["parent"] is None and rivers["Q23938824"][0]["parent"] is None


@pytest.mark.skipif(not (ASIA / "rivers.json").exists(), reason="Asia rivers not built")
def test_asia_rivers():
    rivers = river_lines("asia")
    # The Kelkit ends at its mouth on the Yeşilırmak; the Aras starts at the Akhurian's mouth.
    _, kelkit = rivers["Q3045328"]
    assert 325 < km(kelkit) < 345
    # Its own upper course above the Akhurian's mouth is traced and joined since the owner's decision
    # of 2026-10-18 (tests/test_africa_asia_decisions.py), so it no longer starts there.
    _, aras = rivers["Q179751"]
    assert 850 < km(aras) < 875
    assert min(pt[0] for line in getattr(aras, "geoms", [aras]) for pt in line.coords) > 41.2
