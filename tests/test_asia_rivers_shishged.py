"""Natural Earth's Shishged line, linked to a Wikidata redirect, is the Little Yenisey's upper course
(ADR 0010, stage 9)."""

from __future__ import annotations

import pytest

from pipeline.features import rivers
from pipeline.features.peaks import raw_file

SOURCES = rivers.manifest()


@pytest.mark.skipif(not raw_file(SOURCES["ne_10m_rivers"]).exists(), reason="Natural Earth not fetched")
def test_shishged_joins_the_little_yenisey():
    ne = rivers.read_natural_earth(SOURCES["ne_10m_rivers"])
    linked = dict(zip(ne["ne_id"].astype(int), ne["wikidataid"]))
    assert linked[1159110725] == linked[1159110715] == "Q1511505"
    assert "Q15277375" not in set(ne["wikidataid"].dropna())
