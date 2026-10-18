"""Wikipedia's qualifiers in peak names on every map (owner's decision, 2026-10-18; ADR 0011): a record's
bare name where one gives it, else a label without its qualifier (`trim`); qualifiers that tell summits
apart or are part of the name are kept. Checked on the built outputs and the fix file; no internal ID
is asserted."""

from __future__ import annotations

import json

import pytest
import yaml

from pipeline.config import OUT
from pipeline.features.peaks import capitalised, transliterated, without_qualifier

FIXES = OUT.parents[1] / "pipeline" / "features"
REGIONS = ("atlas", "africa", "asia", "europe", "south_america", "north_america", "oceania", "antarctica")


@pytest.fixture(scope="module")
def peaks():
    out = {}
    for region in REGIONS:
        path = OUT / region / "peaks.json"
        if not path.exists():
            pytest.skip(f"{region} peaks not built")
        by_wd, by_gn = {}, {}
        with path.open(encoding="utf-8") as f:
            for p in json.load(f)["peaks"]:
                by_wd.setdefault(p["source_ids"]["wikidata"], []).append(p)
                by_gn.setdefault(p["source_ids"]["geonames"], []).append(p)
        out[region] = (by_wd, by_gn)
    return out


@pytest.mark.parametrize("region, source, sid, name", [
    ("atlas", "geonames", 2470907, "Djebel Ghorra"),             # "Djebel Ghorra (Jendouba)", GeoNames' name
    ("africa", "geonames", 3357445, "Gamsberg"),                 # "Gamsberg (Namibia)"
    ("asia", "wikidata", "Q7801416", "Tiger Hill"),              # "Tiger Hill, Kargil", the item's own label
    ("antarctica", "geonames", 6631750, "Mount D'Urville"),      # "Mount D'Urville, Antarctica"
    ("africa", "wikidata", "Q138514656", "Los Morretes"),        # trimmed: "Los Morretes, Tías (Lanzarote)"
    ("asia", "wikidata", "Q26877245", "Mount Zarrin"),            # trimmed: "Mount Zarrin (Damavand County)"
    ("europe", "wikidata", "Q2908938", "Bois Noirs"),            # trimmed: only "bois Noirs" was given
    ("south_america", "wikidata", "Q13189573", "Ichocollo"),      # trimmed: "Ichocollo (Bolivia-Peru)"
    ("asia", "wikidata", "Q4092497", "Bolshoy"),                  # Russian label trimmed and transliterated,
    ("asia", "wikidata", "Q4287517", "Medvezhy"),                 # not "Big (volcano)", "Bear (volcano in Kamchatka)"
])
def test_qualifiers_left_out(peaks, region, source, sid, name):
    by_wd, by_gn = peaks[region]
    [p] = (by_gn if source == "geonames" else by_wd)[sid]
    assert p["name"] == name


def test_qualifiers_that_tell_summits_apart_are_kept(peaks):
    names = {p["name"] for by_wd, _ in peaks.values() for ps in by_wd.values() for p in ps}
    for kept in ("Jabal Harf Tila (major)", "Jabal Harf Tila (minor)", "Mount Currie (NW summit)",
                 "Skålnatten,store", "Peak 11,272", "Beck, Mount"):
        assert kept in names


def test_trim_entries_drop_only_a_qualifier():
    entries = yaml.safe_load((FIXES / "peak_overrides.yaml").read_text(encoding="utf-8"))["name"]
    trimmed = [e for e in entries if e.get("trim")]
    assert len(trimmed) == 534
    assert len({e["key"] for e in entries}) == len(entries)
    for e in trimmed:
        label = e["why"].split('"')[1]   # the label the entry cuts, quoted in its note
        assert capitalised(without_qualifier(label)) == e["name"], e


def test_transliterate_entries_give_a_russian_label_in_the_latin_script():
    entries = yaml.safe_load((FIXES / "peak_overrides.yaml").read_text(encoding="utf-8"))["name"]
    spelt = [e for e in entries if e.get("transliterate")]
    assert len(spelt) == 7
    for e in spelt:
        label = e["why"].split('"')[1]   # the Russian label, quoted first in its note
        assert capitalised(transliterated(without_qualifier(label))) == e["name"], e
