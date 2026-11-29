"""SOIUSA (ARPA Piemonte) snapshot: codes, keys, merged units, and the reviewed match to GMBA (ADR 0018, stage 1)."""

from __future__ import annotations

import pytest

from pipeline.features import gmba, soiusa

needs_snapshot = pytest.mark.skipif(not soiusa.SNAPSHOT.exists(),
                                    reason="SOIUSA not fetched (pipeline/sources/fetch.py soiusa_arpa)")


@pytest.mark.parametrize("raw, text, sub, sg", [
    ("II/C-31.III-A.1", "II/C-31.III-A.1", "II/C-31.III", "II/C-31.III-A"),
    ("I/B-7.II.-F.15", "I/B-7.II-F.15", "I/B-7.II", "I/B-7.II-F"),          # stray dot
    ("II/A-17.III.A.1", "II/A-17.III-A.1", "II/A-17.III", "II/A-17.III-A"),  # dot for the dash
    ("II/B-21.V-A.1\r\nII/B-21.V-A.", "II/B-21.V-A.1", "II/B-21.V", "II/B-21.V-A"),  # written twice
    ("II/B-27.III-B.", "II/B-27.III-B.", "II/B-27.III", "II/B-27.III-B"),    # no group number
    ("II/A-19.I-", "II/A-19.I-", "II/A-19.I", None),                         # Klagenfurt, ARPA's
])
def test_codes_as_arpa_writes_them(raw, text, sub, sg):
    c = soiusa.parse_code(raw)
    assert (c.text, c.subsection, c.supergroup) == (text, sub, sg)


def test_unreadable_code_stops():
    with pytest.raises(ValueError):
        soiusa.parse_code("Gruppo di Sella")


@pytest.fixture(scope="module")
def groups():
    return soiusa.read()


@needs_snapshot
def test_groups_keys_and_levels(groups):
    assert len(groups) == 873
    assert groups["key"].is_unique
    named = set(groups.loc[groups["key"].str.contains(" "), "key"])
    assert named == {
        "II/A-19.I Bruckberg-Lippekogel", "II/A-19.I Sattnitz", "II/A-19.II Frankenberg-Wallersberg",
        "II/B-27.III-B Kalkwienerwald",
        "II/C-34.I-E.9 Gruppo Pokljuka-Mežakla", "II/C-34.I-E.9 Gruppo del Tricorno",
    }
    assert set(soiusa.klagenfurt(groups)["group_name"]) == {"Sattnitz", "Bruckberg-Lippekogel",
                                                            "Frankenberg-Wallersberg"}
    sg = soiusa.merged(groups, "supergroup")
    assert (len(sg), len(soiusa.merged(groups, "subsection")), len(soiusa.merged(groups, "section_no"))) \
        == (335, 132, 36)
    assert sg.loc["II/C-31.III-A", "name"] == "Dolomiti di Gardena"
    assert sg.loc["II/B-24.IV-A", "name"] == "Monti di Tennen"  # most groups' spelling
    assert set(soiusa.name_variants()) == {"II/B-24.IV-A", "II/C-28.III-A"}


@needs_snapshot
def test_no_groups_overlap(groups):
    assert soiusa.overlaps(groups.set_index("key")) == []


@pytest.fixture(scope="module")
def measured(groups):
    return soiusa.merged(groups, "subsection"), soiusa.gmba_alps()


@needs_snapshot
@pytest.mark.skipif(not gmba.SHP.exists(), reason="GMBA not downloaded")
def test_links_fit_the_measured_match(measured):
    subs, ranges = measured
    links = soiusa.load_links()
    assert soiusa.check_links(subs, ranges, links) == []
    held = {k for k, e in links.items() if e["gmba"] is None}
    assert held == {"I/B-8.IV", "I/A-5.I"}
    decided = [e["gmba"] for e in links.values() if e["gmba"] is not None]
    assert len(decided) == len(set(decided)) == 130
    # every finest GMBA range of the Alps is some subsection's, or a held proposal's
    proposed = {g for e in links.values() if e["gmba"] is None for g in e["proposal"].values()}
    assert set(ranges.index[ranges["leaf"]]) == set(decided) | proposed


@needs_snapshot
@pytest.mark.skipif(not gmba.SHP.exists(), reason="GMBA not downloaded")
def test_a_moved_link_stops(measured):
    subs, ranges = measured
    links = soiusa.load_links()
    links["II/C-31.III"] = {**links["II/C-31.III"], "gmba": links["II/C-31.I"]["gmba"]}
    del links["II/C-31.V"]
    problems = soiusa.check_links(subs, ranges, links)
    assert any(p.startswith("II/C-31.III:") for p in problems)
    assert "II/C-31.V: no entry in soiusa_links.yaml" in problems
