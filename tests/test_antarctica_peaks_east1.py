"""Antarctica's first hand review of peaks (ADR 0016, stage 2), east sector 1: longitudes 20 W to 75 E
(Queen Maud Land, Enderby Land, Bouvet, the Prince Edward Islands, Crozet, Kerguelen, Heard and McDonald).
Duplicate peaks, ranges filed as peaks, and peaks drawn away from their summit. Checked on the built
outputs by source ID (no feature IDs asserted); skips when not built."""

from __future__ import annotations

import json

import pytest

from pipeline.config import OUT

PEAKS_OUT = OUT / "antarctica" / "peaks.json"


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


def one(peaks, *keys):
    """The one peak the given records are part of: each key found names it, or is not a primary source ID
    of any peak (merged into it under another record)."""
    found = {p["id"]: p for k in keys for p in peaks.get(k, [])}
    assert len(found) == 1, (keys, [p["name"] for p in found.values()])
    return next(iter(found.values()))


def height(p):
    return p["facts"]["height_m"][0]["value"]


def test_mountains_merged_with_their_summits(peaks):
    # Mascarin Peak was State President Swart Peak until 2003; drawn at the Swart record, nearer the top.
    mascarin = one(peaks, "wikidata:Q4281547", "geonames:9180857", "wikidata:Q31537258")
    assert mascarin["name"] == "Mascarin Peak" and height(mascarin) == 1230 and mascarin["coord"] == [37.70823, -46.9041]
    # Mont Ross and Grand Ross, its summit; Petit Ross stays.
    ross = one(peaks, "wikidata:Q1945447", "geonames:1546685", "wikidata:Q31604904")
    assert ross["name"] == "Mont Ross" and height(ross) == 1850
    assert peaks["wikidata:Q31603506"][0]["id"] != ross["id"]
    # Mount Ruhnke, the summit of Festninga Mountain, drawn at Ruhnke's record.
    ruhnke = one(peaks, "geonames:6624489", "geonames:6633054", "wikidata:Q5445857")
    assert ruhnke["coord"] == [3.63333, -72.08333] and height(ruhnke) in (2533, 2535)
    # Gessner Peak, Storkvarvet's highest; Jøkulhest Dome, Jøkulkyrkja's summit; Terningen and Terningskarvet;
    # Kamskaya Peak and Dekefjellet.
    gessner = one(peaks, "wikidata:Q7484832", "wikidata:Q7620076", "geonames:6626125")
    assert gessner["coord"] == [6.9, -71.76667] and height(gessner) == 3020
    jokul = one(peaks, "wikidata:Q4588424", "wikidata:Q6321430", "geonames:6635749")
    assert jokul["coord"] == [6.66667, -71.88333] and height(jokul) == 3148
    terningen = one(peaks, "wikidata:Q7702949", "wikidata:Q7702951", "geonames:6626576")
    assert terningen["coord"] == [2.75, -72.18333] and height(terningen) == 2678
    kamskaya = one(peaks, "wikidata:Q6359735", "wikidata:Q5252790", "geonames:6631982")
    assert kamskaya["coord"] == [13.43333, -71.95833] and height(kamskaya) == 2690
    # Mount Rukhin and "Ruhina, gora", its Russian name.
    rukhin = one(peaks, "wikidata:Q6923349", "wikidata:Q21472737", "geonames:6624488")
    assert rukhin["name"] == "Mount Rukhin"


def test_ranges_and_sites_dropped(peaks):
    for key in ("geonames:6636354", "wikidata:Q1435644", "geonames:6627487", "wikidata:Q21474916",
                "geonames:6623619", "geonames:6625708", "geonames:6633404", "geonames:6634515",
                "wikidata:Q5651051", "wikidata:Q1387121"):
        assert key not in peaks, key


def test_heard_island_peaks_unstacked(peaks):
    # Mawson Peak at Wikidata's point, on the summit; Fremantle Peak, Mount Olsen and Hayter Peak off the
    # rounded points they shared with the Dome and Gilchrist Aiguilles.
    assert peaks["wikidata:Q2114101"][0]["coord"] == [73.51778, -53.10444]
    assert peaks["wikidata:Q5501498"][0]["coord"] == [73.51569, -53.08389]
    assert peaks["wikidata:Q6580766"][0]["coord"] == [73.34069, -53.01131]
    assert peaks["wikidata:Q5687290"][0]["coord"] == [73.33431, -53.01125]
    assert peaks["wikidata:Q25267321"][0]["coord"] == [73.5, -53.08333]          # the Dome stays
    assert peaks["geonames:10787527"][0]["coord"] == [73.33333, -53.01667]       # Gilchrist Aiguilles stays


def test_peaks_drawn_on_their_summit(peaks):
    for qid, coord in (("Q6920782", [11.2833, -71.7833]), ("Q5612118", [-2.78333, -72.05]),
                       ("Q7534030", [11.61667, -71.81667]), ("Q7336782", [13.352, -71.404]),
                       ("Q6580653", [73.50981, -53.06769]), ("Q21489834", [25.71084, -72.23]),
                       ("Q31602539", [50.21, -46.098]), ("Q7540164", [6.91667, -71.75]),
                       ("Q6419436", [-3.75, -72.9333]),
                       # the same rule where both points read near the height (owner's decision, 2026-10-17)
                       ("Q6419620", [-5.7, -73.95]), ("Q6294612", [-0.28333, -72.0667]),
                       ("Q6583706", [66.0667, -68.05]), ("Q6420734", [7.61667, -72.0333]),
                       ("Q6583465", [65.45, -70.4333]),
                       # the slope rule, no stated height
                       ("Q6584161", [61.6333, -73.4833]), ("Q21471754", [2.20667, -72.24667]),
                       ("Q5935624", [6.08333, -72.0])):
        assert peaks[f"wikidata:{qid}"][0]["coord"] == coord, qid


def test_shown_heights(peaks):
    # GeoNames' heights, which Copernicus supports at the drawn point, not Wikidata's.
    assert height(peaks["geonames:6637047"][0]) == 2188     # Bamse Mountain, not 2,500 m
    assert height(peaks["geonames:6628071"][0]) == 2994     # Mount Widerøe, not 3,180 m


def test_names_at_one_point_stay_apart(peaks):
    # Different names at one rounded GeoNames point are different peaks unless a source links them.
    ids = {peaks[k][0]["id"] for k in ("geonames:6631948", "geonames:6633797", "geonames:6634042")}  # Anders, Gerova, Goreva
    assert len(ids) == 3
    assert peaks["geonames:6624505"][0]["id"] != peaks["geonames:6630122"][0]["id"]   # Rumdoodle, South Doodle
    assert peaks["geonames:6627022"][0]["id"] != peaks["geonames:6623844"][0]["id"]   # Trollslottet, Rakebosten Ridge
