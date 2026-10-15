"""Duplicates among North America's lesser peaks (ADR 0014, stage 12): reviewed merges, records kept apart,
drops, placements, names and heights in peak_overrides.yaml, checked on the built peaks.json. No ID numbers
are asserted."""

from __future__ import annotations

import json

import pytest

from pipeline.config import OUT

PEAKS_OUT = OUT / "north_america" / "peaks.json"
pytestmark = pytest.mark.skipif(not PEAKS_OUT.exists(), reason="North America peaks not built")


@pytest.fixture(scope="module")
def peaks():
    with PEAKS_OUT.open(encoding="utf-8") as f:
        index = json.load(f)
    by_wd, by_gn = {}, {}
    for p in index["peaks"]:
        by_wd.setdefault(p["source_ids"]["wikidata"], []).append(p)
        by_gn.setdefault(p["source_ids"]["geonames"], []).append(p)
    return index, by_wd, by_gn


def heights(p):
    return [h["value"] for h in p["facts"].get("height_m", [])]


def test_border_peak_listed_by_both_provinces_is_one(peaks):
    _, by_wd, by_gn = peaks
    # Boom Mountain on the Alberta-British Columbia divide: Alberta's record (no height) is gone into British
    # Columbia's, which carries the mountain's item and height.
    [boom] = by_wd["Q4943430"]
    assert boom["name"] == "Boom Mountain" and heights(boom)[0] == 2760
    assert 5905705 not in by_gn
    # Bastion Peak is drawn at its Wikidata item's point, on the summit, not at a provincial record below it.
    [bastion] = by_wd["Q4868352"]
    assert bastion["coord"] == [-118.34472, 52.70889]


def test_spellings_and_renamed_peaks_merged(peaks):
    _, by_wd, by_gn = peaks
    # "Mastedon Peak" and Mastodon Peak, one point: one peak under the right spelling.
    [mastodon] = by_gn[5371032]
    assert mastodon["name"] == "Mastodon Peak" and 5371042 not in by_gn
    # Mount Cerberus, renamed Mount Young in 2022, and the new item: one peak.
    [young] = by_wd["Q116232092"]
    assert young["name"] == "Mount Young" and young["source_ids"]["geonames"] == 4045872


def test_ridge_at_its_knob_named_after_the_ridge(peaks):
    _, by_wd, by_gn = peaks
    # Walnut Mountain (the ridge) listed at Firescald Knob's point and height: one peak, the ridge's name
    # (owner's ridge decision of stage 8).
    [walnut] = by_gn[4622163]
    assert walnut["name"] == "Walnut Mountain" and 4665699 not in by_gn
    # North Fork Mountain's item, which stood at Pike Knob with Kile Knob's height, is joined to Kile Knob.
    [nfm] = by_wd["Q7055412"]
    assert nfm["source_ids"]["geonames"] == 4810918 and heights(nfm)[0] == 1398
    index, _, _ = peaks
    assert not any(p["name"] == "Kile Knob" for p in index["peaks"])


def test_heights_shown_after_merges(peaks):
    _, by_wd, by_gn = peaks
    # Turner Peak, listed by Arizona (2,795 m, off the summit) and New Mexico (2,874 m): New Mexico's height.
    [turner] = by_gn[5495559]
    assert heights(turner)[0] == 2874
    # Rendezvous Mountain and its summit Rendezvous Peak: the summit's 3,331 m, not the mountain item's 3,185 m.
    [rendezvous] = by_wd["Q7312826"]
    assert heights(rendezvous)[0] == 3331 and "Q7312830" not in by_wd


def test_kept_apart(peaks):
    _, _, by_gn = peaks
    # Bluff Mountain listed by North Carolina and Tennessee 900 m apart, each record on its own top (54 m col).
    assert len(by_gn[4456476]) == 1 and len(by_gn[4607427]) == 1
    assert by_gn[4456476][0] is not by_gn[4607427][0]
    # Qualified names at one spot: Big and Little John Dick Mountain.
    assert by_gn[4182967][0] is not by_gn[4206158][0]
    # Twin Peaks of Arizona and New Mexico: two tops 2.8 km apart.
    assert by_gn[5318734][0] is not by_gn[5495670][0]


def test_non_peaks_dropped(peaks):
    _, by_wd, by_gn = peaks
    # The Minarets (a group of pinnacles), the Conway Group, a range record.
    for g in (5373362, 5927059, 5927060, 6153295):
        assert g not in by_gn, g
    assert "Q21544561" not in by_wd  # Bouillante Chain, a chain of vents


def test_held_pairs_decided_by_the_owner(peaks):
    """The owner's decisions on the held pairs (2026-10-15): merges under the English name, the ridge rule,
    passes dropped, and stage 13's four held peaks."""
    index, by_wd, by_gn = peaks
    names = {p["name"] for p in index["peaks"]}
    # An Indigenous-named item merged into the English-named peak beside it.
    assert "Than Nàthà'ai" not in names and "Lone Mountain" in names
    [vetter] = by_gn[6185048]
    assert vetter["name"] == "Vetter Peak"
    # The ridge rule: Cohutta Mountain into Bald Mountain (more articles), Bald Peak into Long Hill (the ridge).
    assert 4188674 not in by_gn and by_gn[4180856][0]["name"] == "Bald Mountain"
    assert by_gn[5233411][0]["name"] == "Long Hill"
    # Hall Mountain, Hall Top and Stone Mountain at one point: one peak.
    assert by_gn[4627169][0]["name"] == "Hall Mountain" and 4627179 not in by_gn and 4660273 not in by_gn
    # Passes dropped; the Roland Summit on a top stays.
    for g in (5587180, 5605751, 5701394, 5785038, 5799075):
        assert g not in by_gn, g
    assert 5605752 in by_gn
    # Stage 13's held peaks: Brodie with "Beoadic", Cartoona Peak at its summit; Brown Mountain unchanged.
    assert "Beoadic Mountain" not in names and "Brodie Mountain" in names
    [cartoona] = by_wd["Q5047422"]
    assert cartoona["coord"] == [-130.615, 57.6067]
