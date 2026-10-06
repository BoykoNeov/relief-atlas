"""Europe's peaks drawn 1 to 2 km from their Wikidata point (clean-up of 2026-10-06): the reviewed entries in
peak_overrides.yaml, and where the built map draws a few of them."""

from __future__ import annotations

import json

import pytest

from pipeline.config import OUT
from pipeline.features import peaks


def test_1_2km_overrides():
    o = peaks.read_overrides()
    # Drawn at Wikidata's point on the summit (GeoNames' point down the slope).
    assert ("wikidata", "Q2828834") in o["draw_at"]                                  # Aizkorri
    # Cut from a GeoNames record of another top with its own height: Kukurtlu from Gora Kukurtli-Kolbashi.
    assert [("wikidata", "Q1744081"), ("geonames", "869100")] in o["not_same_peak"]
    # Cut from a record under another name, and joined to the record at Wikidata's point (its French name).
    assert [("wikidata", "Q1806404"), ("geonames", "2972460")] in o["not_same_peak"]
    assert [("wikidata", "Q1806404"), ("geonames", "6931244")] in o["same_peak"]
    # GeoNames' Sonntagsbühel stands on Dammeggernock's summit with its height: cut and given to Dammeggernock.
    assert [("wikidata", "Q21865823"), ("geonames", "2764879")] in o["not_same_peak"]
    assert [("wikidata", "Q21873070"), ("geonames", "2764879")] in o["same_peak"]
    # A name join prevented: Seeköpfl stays apart from Seekopf once Seekopf is drawn on its summit.
    assert [("wikidata", "Q4863770"), ("geonames", "2765253")] in o["not_same_peak"]


def test_1_2km_peaks_built():
    path = OUT / "europe" / "peaks.json"
    if not path.exists():
        pytest.skip("Europe peaks not built")
    by_id = {p["id"]: p for p in json.loads(path.read_text(encoding="utf-8"))["peaks"]}
    near = lambda p, lon, lat: abs(p["coord"][0] - lon) < 0.002 and abs(p["coord"][1] - lat) < 0.002  # noqa: E731
    assert near(by_id["f189023"], -2.3253, 42.9514)                       # Aizkorri on its summit
    assert near(by_id["f046351"], 42.4061, 43.3414)                       # Kukurtlu at its own point
    kk = next(p for p in by_id.values() if p["source_ids"]["geonames"] == 869100)
    assert kk["name"] == "Gora Kukurtli-Kolbashi" and kk["facts"]["height_m"][0]["value"] == 4624
    assert near(by_id["f185492"], 7.6533, 43.9761)                        # Monte Toraggio with Mont Torrage
    assert near(by_id["f195388"], 13.9652, 46.9859)                       # Dammeggernock on its summit
    assert near(by_id["f180913"], 13.9852, 46.9893)                       # Sonntagsbühel on its own
    assert by_id["f255876"]["name"] == "Seeköpfl" and by_id["f180969"]["name"] == "Seekopf"
