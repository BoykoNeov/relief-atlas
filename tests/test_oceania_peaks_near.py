"""Oceania's peaks drawn 100 m to 1 km from their Wikidata point (ADR 0015, stage 5): placements in
peak_overrides.yaml, checked on the built peaks.json by source ID (no feature IDs asserted), and the
section's entries checked against the rules they were written by."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
import yaml

from pipeline.config import OUT

PEAKS_OUT = OUT / "oceania" / "peaks.json"
OVERRIDES = Path(__file__).resolve().parents[1] / "pipeline" / "features" / "peak_overrides.yaml"
HEADER = "# Oceania, peaks within 1 km of Wikidata's point (ADR 0015, stage 5)"


@pytest.fixture(scope="module")
def peaks():
    if not PEAKS_OUT.exists():
        pytest.skip("Oceania peaks not built")
    with PEAKS_OUT.open(encoding="utf-8") as f:
        index = json.load(f)
    by = {}
    for p in index["peaks"]:
        for s, v in p["source_ids"].items():
            if v is not None:
                by.setdefault(f"{s}:{v}", []).append(p)
    return index, by


def section() -> list[dict]:
    """This stage's draw_at entries: those between its header and the next section or key."""
    text = OVERRIDES.read_text(encoding="utf-8")
    start = text.index(HEADER, text.index("\ndraw_at:"))
    end = min(i for i in (text.find("\n  # ", start + 1), text.find("\n# ", start + 1)) if i > 0)
    return yaml.safe_load("draw_at:\n" + text[start:end])["draw_at"]


def test_section_entries():
    entries = section()
    assert len(entries) == 1045
    keys = [e["key"] for e in entries]
    assert len(set(keys)) == len(keys) and all(k.startswith("wikidata:") for k in keys)
    # every entry cites the rule it follows, with Copernicus heights
    rules = {"slope": 0, "nearer": 0, "summit": 0}
    for e in entries:
        why = " ".join(e["why"].split())
        assert "Copernicus GLO-30" in why
        if "The slope rule" in why:
            rules["slope"] += 1
            assert "(no stated height)" in why
        elif "ADR 0010, stage 8" in why:
            rules["nearer"] += 1
        else:
            rules["summit"] += 1
            assert re.search(r"on a top of [\d,]+ m within 400 m", why)
    assert rules == {"slope": 488, "nearer": 56, "summit": 501}
    # an item's second point where only it is on the summit
    assert {e["key"] for e in entries if e.get("point") == 2} >= {"wikidata:Q31647730", "wikidata:Q16895470"}


def test_drawn_on_the_summit(peaks):
    _, by = peaks
    # GeoNames' point rounded to whole minutes, 700 to 900 m below and off the summit; Wikidata's on it.
    assert by["wikidata:Q2122141"][0]["coord"] == [146.697, -41.6539]          # Quamby Bluff
    assert by["wikidata:Q83060"][0]["coord"] == [175.63194, -39.15694]         # Mount Ngauruhoe (nearer rule)
    # The slope rule: no stated height, GeoNames' rounded point on a slope, Wikidata's on a higher top.
    assert by["wikidata:Q21922604"][0]["coord"] == [144.4783, -14.3125]        # Abbey Peak
    # Mount Richmond: its item's second point is the one on the summit.
    assert by["wikidata:Q31647730"][0]["coord"] == [168.111, -45.233]
    # Pieries Peak: drawn at the point of its second item (Pieres Peak, 985 m), on the top.
    [pieries] = by["wikidata:Q21941915"]
    assert pieries["coord"] == [151.3043, -32.2097] and by["geonames:8167453"] == [pieries]


def test_left_where_no_rule_moves_them(peaks):
    _, by = peaks
    # kunanyi / Mount Wellington: GeoNames' precise point is on the summit already.
    assert by["wikidata:Q204552"][0]["coord"] == [147.23662, -42.8959]
    # Tara Tama: Wikidata's point is rounded, GeoNames' precise one on a top above the stated height
    # (ADR 0012, stage 9).
    assert by["wikidata:Q31664586"][0]["coord"] == [171.41416, -42.8196]
    # Moves held: they would land within 150 m of another peak's record (Pago by Witori, which the owner
    # keeps apart; Kamakou by Uapa).
    assert by["wikidata:Q1165152"][0]["coord"] == [150.51984, -5.57252]
    assert by["wikidata:Q6355310"][0]["coord"] == [-156.87194, 21.11058]
    # Glenlee North and South shared one rounded GeoNames point; North is now on its own top.
    assert by["wikidata:Q31696871"][0]["coord"] == [173.635, -41.817]
    assert by["wikidata:Q31696852"][0]["coord"] == [173.63333, -41.81667]


def test_east_peak_is_mount_earnslaws_summit(peaks):
    _, by = peaks
    [earnslaw] = by["wikidata:Q6920530"]
    # East Peak's item and GeoNames record are no peak of their own: the item's height is Earnslaw's.
    assert "wikidata:Q31480651" not in by and "geonames:2191472" not in by
    assert any(h["note"].startswith("Q31480651,") for h in earnslaw["facts"]["height_m"])
    assert earnslaw["name"] == "Mount Earnslaw / Pikirakatahi" and earnslaw["coord"] == [168.41054, -44.62243]


def test_ranges_after_moving(peaks):
    index, by = peaks
    # Tuggeranong Hill's summit lies outside every range: it leaves the map.
    assert "wikidata:Q7851639" not in by and "geonames:2145934" not in by
    # Mount Spence, now on its summit, is inside the Neumann Range and its highest point.
    [spence] = by["wikidata:Q31667256"]
    assert index["ranges"][spence["range"]]["highest_point"] == spence["id"]
