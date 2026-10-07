"""Europe's lesser peaks reviewed for duplicates at Africa's stage-3 reach (clean-up of 2026-10-06): the
reviewed entries in peak_overrides.yaml, and what the built map shows for a few of them."""

from __future__ import annotations

import json

import pytest

from pipeline.config import OUT
from pipeline.features import peaks


def test_lesser_peak_overrides():
    o = peaks.read_overrides()
    dropped = o["not_a_peak"]
    for keys in o["same_peak"] + o["not_same_peak"]:
        assert not set(keys) & dropped
    assert not o["draw_at"] & dropped
    # One name listed twice; and Russian and Azerbaijani forms of one name.
    assert [("geonames", "6935008"), ("geonames", "11997915")] in o["same_peak"]   # Grünhorn
    assert [("geonames", "148583"), ("geonames", "11803086")] in o["same_peak"]    # Gora Allakaya
    # The merged Mrzla gora is drawn at the record on its summit, not at a point rounded to whole minutes.
    assert ("geonames", "3333399") in o["draw_at"]
    # Ranges filed as peaks beside their summits are dropped (the Cambunian mountains beside Kamvounia).
    for k in (("wikidata", "Q3565330"), ("wikidata", "Q6127959"), ("geonames", "3189854"), ("geonames", "3194007")):
        assert k in dropped


def test_lesser_peaks_built():
    path = OUT / "europe" / "peaks.json"
    if not path.exists():
        pytest.skip("Europe peaks not built")
    pk = json.loads(path.read_text(encoding="utf-8"))["peaks"]
    by_gn = {}
    for p in pk:
        if p["source_ids"]["geonames"]:
            by_gn.setdefault(p["source_ids"]["geonames"], []).append(p)
    near = lambda p, lon, lat: abs(p["coord"][0] - lon) < 0.002 and abs(p["coord"][1] - lat) < 0.002  # noqa: E731
    # Grünhorn's two GeoNames records are one peak.
    assert 6935008 not in by_gn and by_gn[11997915][0]["facts"]["height_m"][0]["value"] == 4043
    # Mrzla gora is drawn on its summit.
    assert near(by_gn[3194701][0], 14.5786, 46.3772)
    # A name entry drops Wikipedia's disambiguation from the label.
    assert by_gn[12808875][0]["name"] == "Puig Pelat"
    # Held in stage 7, decided since (held-peaks, 2026-10-07): Søre and Store Kongsnuten are one peak (one letter
    # apart at one point); Gaulis and Austre Gaulis stay two (two tops, a 73 m col).
    assert [p["source_ids"]["wikidata"] for p in by_gn[9133611]] == ["Q11251125"]
    assert 3155929 in by_gn and 3155930 in by_gn
    assert by_gn[3155929][0]["id"] != by_gn[3155930][0]["id"]
    # The Cambunian mountains are no longer drawn as a peak.
    assert not any(p["source_ids"]["wikidata"] == "Q3565330" for p in pk)
