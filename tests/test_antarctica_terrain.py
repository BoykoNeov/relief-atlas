"""Antarctica's plains, plateaus and deserts reviewed by hand (ADR 0016, stage 3). Checked on the built
terrain file by Wikidata ID (no feature IDs asserted); skips when the map's terrain is not built."""

from __future__ import annotations

import json

import pytest

from pipeline.config import OUT

TERRAIN_OUT = OUT / "antarctica" / "terrain.json"

# Not plains, plateaus or deserts, by their own articles: beaches and a point of Cape Shirreff, a beach of
# the Langhovde Hills, two headlands, a piedmont glacier, hills, summits, a nunatak, a ridge, mountain areas.
DROPPED = {
    "Q21476053", "Q21476049", "Q21476044", "Q21476041", "Q21476040", "Q21476039", "Q21476508", "Q21476034",
    "Q21476030", "Q21476028", "Q21476025", "Q21476024", "Q21476022", "Q21476020", "Q21476009", "Q21476008",
    "Q21476021",                                    # Punta Del Medio
    "Q2913029",                                     # Koke Strand
    "Q2563675", "Q21474658",                        # Skarvsnes Foreland, West Foreland
    "Q15223503",                                    # Heirtzler Ice Piedmont
    "Q21471669", "Q21471843", "Q21472587", "Q21472726", "Q21474899", "Q21486866", "Q21479538", "Q21472897",
    "Q21474429", "Q21474468", "Q21474431", "Q21477408", "Q21475631", "Q21477085",
    "Q21489948", "Q16867189", "Q5395951",           # Woodman Highlands, Sostra Heights, Erul Heights
}

# Plateaus by name and article that Wikidata classes as plains.
TO_PLATEAU = {
    "Q14864340", "Q21474294", "Q21475732", "Q4828398", "Q21488530", "Q21489776", "Q21476138", "Q21485283",
    "Q21477604", "Q7227396", "Q6485436", "Q25379999", "Q25380001", "Q6121709", "Q21476466", "Q4364592",
    "Q21489344", "Q21489587", "Q21489833", "Q5367498", "Q21471826", "Q7713264", "Q7734883", "Q21486774",
    "Q21474252",
}


@pytest.fixture(scope="module")
def by_wd():
    if not TERRAIN_OUT.exists():
        pytest.skip("Antarctica terrain not built")
    with TERRAIN_OUT.open(encoding="utf-8") as f:
        feats = json.load(f)["features"]
    out = {}
    for f in feats:
        out.setdefault(f["source_ids"]["wikidata"], []).append(f)
    return out


def test_not_terrain_features_are_dropped(by_wd):
    assert not DROPPED & by_wd.keys()
    # Real plains of the same islands stay: Nordwestplattform (Fildes Peninsula), Cemetery Flats (Signy Island).
    assert by_wd["Q21470563"][0]["type"] == "plain" and by_wd["Q21475874"][0]["type"] == "plain"


def test_plateaus_classed_as_plains_are_plateaus(by_wd):
    for q in TO_PLATEAU:
        [f] = by_wd[q]
        assert f["type"] == "plateau", f["name"]
        assert "Wikidata classes it as a plain" in f["note"]
    # Named Flat, Terrace, -sletta or -flya: still plains, as Wikidata classes them.
    for q in ("Q5642826", "Q21474994", "Q21476144", "Q21486527", "Q21473816", "Q21489254"):
        assert by_wd[q][0]["type"] == "plain"
    # Nils Plain is an ice plain (English Wikipedia), not a plateau.
    [nils] = by_wd["Q15262348"]
    assert nils["type"] == "plain" and "classes it as a plateau" in nils["note"]


def test_names_and_points(by_wd):
    assert by_wd["Q21490401"][0]["name"] == "Mizuho Plateau"
    assert by_wd["Q21485283"][0]["name"] == "Plateau Fritz Loewe"
    # Else Platform: at the north end of Jetty Peninsula (GeoNames), not in the Aramis Range 73 km west.
    [el] = by_wd["Q5367498"]
    assert el["label"] == [68.75806, -70.39389] and "GeoNames 6632703" in el["note"]


def test_held_for_the_owner_are_unchanged(by_wd):
    # The ice domes stay plateaus; the subglacial basin and plain, Ellsworth Land, Thorshavnheiane and the
    # table mountains stay as built until the owner decides.
    for q in ("Q593197", "Q3045552", "Q2007598", "Q7680307"):
        [f] = by_wd[q]
        assert f["outline"] and f["type"] == "plateau"
    for q in ("Q7499628", "Q4126470", "Q1134547", "Q6884793", "Q21475693", "Q5687082", "Q1157651"):
        assert q in by_wd
    # 113 features: 8 outlines and 105 points.
    assert sum(len(v) for v in by_wd.values()) == 113
