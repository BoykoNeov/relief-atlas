"""Clean-up of 2026-10-06 (europe-terrain): Wikidata rivers with 20 to 29 sitelinks whose mouth is on
Europe's land and that neither Natural Earth file draws, traced from HydroRIVERS by the method of
ADR 0011 stage 6, and the Natural Earth lines found to carry some of them. The checks against real
files skip when the data is not fetched."""

from __future__ import annotations

import pytest
import yaml

from pipeline.config import load_region
from pipeline.features import rivers
from pipeline.features.peaks import raw_file

SOURCES = rivers.manifest()
EUROPE = load_region("europe")
HEADER = "  # Clean-up 2026-10-06, europe-terrain: "
NEXT = "  # Europe, ADR 0011 stage 9 (2026-10-07)"


def fetched(*sources: str) -> bool:
    return all(raw_file(SOURCES[s]).exists() for s in sources)


def block() -> list[dict]:
    """The entries under this clean-up's comment line at the end of river_gapfill.yaml."""
    text = rivers.GAPFILL.read_text(encoding="utf-8")
    text = text[text.index(HEADER):]
    end = text.find(NEXT)                                   # the next block (ADR 0011 stage 9)
    return yaml.safe_load("rivers:\n" + (text[:end] if end >= 0 else text))["rivers"]


def by_qid() -> dict[str, dict]:
    return {e["wikidata"]: e for e in rivers.read_gapfill()}


def test_band_entries_checked_once_each():
    entries = block()
    assert len(entries) == 458
    assert all(str(e["checked"]) == "2026-10-06" and e["checked_by"] == "claude" for e in entries)
    qids = [e["wikidata"] for e in rivers.read_gapfill()]
    assert len(qids) == len(set(qids))
    mouths = [e["mouth"] for e in entries]
    assert len(mouths) == len(set(mouths))   # no two traces end on the same segment (the Ilisos did)


def test_left_out_and_held_rivers_are_not_traced():
    qids = set(by_qid())
    # Delta channels, distributaries, city channels and straits (as the Nieuwe Maas in stage 6).
    assert not {"Q701695", "Q937294", "Q1551989", "Q957787", "Q1899552", "Q27780", "Q980095",
                "Q1543131", "Q1479784", "Q222028"} & qids
    # Not found in HydroRIVERS with confidence: the Ilisos (the Cephissus's mouth), the Crasna (joined
    # to the Someș), the Mrežnica (joined to the Dobra). The Angrapa and the Vorkuta, held here, are
    # traced since stage 9 (tests/test_owner_decisions_2026_10_07.py).
    assert not {"Q1658567", "Q1088466", "Q1951488"} & qids


def test_sources_decided_by_hand():
    e = by_qid()
    # The Samara (stage 6) ran up the Vovcha, now traced itself; it takes its own branch.
    assert e["Q1047677"]["source_by_hand"] and e["Q1047677"]["source"] == [37.2042, 48.4562]
    assert "Q2993908" in e
    # Wikidata's source points of the Vefsna and the Verzasca are not on the river's main stem.
    assert "source_not_used" in e["Q180550"] and "source" not in e["Q180550"]
    assert "source_not_used" in e["Q601671"] and "source" not in e["Q601671"]
    # The Würm starts at the outflow of Lake Starnberg (Wikidata's point for its beginning).
    assert e["Q258243"]["source"] == [11.3564, 47.9978] and e["Q258243"]["source_by_hand"]
    # Items with no English label get their own label as the entry name.
    assert e["Q1066352"]["name"] == "Topľa" and e["Q138595"]["name"] == "Odra"


@pytest.mark.skipif(not fetched("ne_10m_rivers", "ne_10m_rivers_europe"), reason="Natural Earth not fetched")
def test_natural_earth_lines_that_carry_band_rivers():
    ne = rivers.read_natural_earth([SOURCES["ne_10m_rivers"], SOURCES["ne_10m_rivers_europe"]])
    linked = set(ne["wikidataid"].dropna())
    # Parts moved to the river they are: Gudbrandsdalslågen (Vorma line), Ruza (Moskva line),
    # Drammenselva (Begna line), Vytegra (Kovzha line), Österdal River (Dalälven lines), Bolva (Desna
    # line); the Europe file's "Narcea" line is the Nalón.
    assert {"Q927499", "Q2088218", "Q537889", "Q2492910", "Q298372", "Q891677", "Q14516"} <= linked
    assert set(ne.loc[ne["ne_id"] == 1159108099, "wikidataid"]) == {"Q14516"}
    # None of the traced rivers is drawn by a Natural Earth line as well.
    assert not linked & {e["wikidata"] for e in block()}


@pytest.mark.skipif(not fetched("hydrorivers_eu", "ne_10m_admin_0_countries", "ne_10m_admin_1", "gmba_v2_standard"),
                    reason="sources not fetched")
def test_band_rivers_are_on_the_europe_map_only():
    entries = block()
    assert rivers.gapfill_in(EUROPE, SOURCES, entries) == entries
    assert rivers.gapfill_in(load_region("asia"), SOURCES, entries) == []
