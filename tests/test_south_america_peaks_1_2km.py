"""South America's peaks drawn 1 to 2 km from their Wikidata point (clean-up 2026-10-06): reviewed
placements in peak_overrides.yaml, checked on the built peaks.json. No ID numbers are asserted."""

from __future__ import annotations

import json

import pytest

from pipeline.config import OUT

PEAKS_OUT = OUT / "south_america" / "peaks.json"
pytestmark = pytest.mark.skipif(not PEAKS_OUT.exists(), reason="South America peaks not built")


@pytest.fixture(scope="module")
def by_wd():
    with PEAKS_OUT.open(encoding="utf-8") as f:
        index = json.load(f)
    out = {}
    for p in index["peaks"]:
        out.setdefault(p["source_ids"]["wikidata"], []).append(p)
    return out


def test_drawn_at_wikidata_point_where_it_is_on_the_summit(by_wd):
    # Pedra da Mina: GeoNames' point, rounded to whole minutes, is about 300 m below its summit.
    [mina] = by_wd["Q2328821"]
    assert mina["coord"] == [-44.84305, -22.42825] and mina["source_ids"]["geonames"] == 7324707
    # Qala Phusa stays joined to GeoNames' Nevado Cololo (decided by held-peaks: Cololo is another name of Qala Phusa),
    # drawn on the summit.
    [qala] = by_wd["Q1110295"]
    assert qala["coord"] == [-69.115, -14.88667] and qala["source_ids"]["geonames"] == 3919816


def test_off_at_both_points_drawn_at_the_nearer(by_wd):
    [humboldt] = by_wd["Q1188034"]
    assert humboldt["coord"] == [-70.99614, 8.54966]
    # Volcán Wolf: Wikidata's point is rounded to whole minutes; GeoNames' is 700 m below the summit.
    [wolf] = by_wd["Q1376373"]
    assert wolf["coord"] == [-91.33333, 0.03333]


def test_no_height_drawn_by_the_slope_rule(by_wd):
    [negro] = by_wd["Q21839967"]
    assert negro["coord"] == [-64.7567, -23.45] and "height_m" not in negro["facts"]


def test_left_where_the_rules_do_not_move_them(by_wd):
    # Jirishanca: Wikidata's point is on Yerupajá Chico, which stays a peak of its own.
    [jiri] = by_wd["Q119078"]
    [chico] = by_wd["Q8052685"]
    assert jiri["coord"] == [-76.90525, -10.23716] and chico["coord"] == [-76.90278, -10.25222]
    # Pukintika: off at both points; Wikidata's point, rounded, is only 73 m nearer the stated height.
    [puk] = by_wd["Q75624"]
    assert puk["coord"] == [-68.98053, -18.74273]
    # Two items sharing one Wikidata point and one GeoNames point: the point looks copied, not used.
    [khell] = by_wd["Q23642229"]
    [camp] = by_wd["Q21805129"]
    assert khell["coord"] == camp["coord"] == [-68.85, -18.83333]
