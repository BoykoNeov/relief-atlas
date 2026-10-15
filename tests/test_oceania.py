"""The pieces added for the Oceania map (ADR 0015): GMBA's five Oceania groups and New Guinea as roots,
New Guinea whole with its Indonesian half, Hawaii and the US Pacific atolls added by province, Easter
Island on the South America map too, Kita-Iō-jima on the Asia map too, Heard Island left out. The checks
against real files skip when the data is not fetched or built."""

from __future__ import annotations

import json

import pytest
import shapely

from pipeline.config import OUT, load_region
from pipeline.features import gmba, rivers
from pipeline.features.peaks import raw_file

SOURCES = rivers.manifest()
OCEANIA = load_region("oceania")


def fetched(*sources: str) -> bool:
    return all(raw_file(SOURCES[s]).exists() for s in sources)


@pytest.mark.skipif(not fetched("gmba_v2_standard"), reason="GMBA not fetched")
def test_roots_take_oceania_and_new_guinea():
    attrs = gmba.read_attributes()
    inside = set(gmba.subtree(attrs, gmba.roots(OCEANIA))["gmba_id"])
    # Australia, New Guinea, Melanesia, New Zealand, Polynesia with Hawaii and Easter Island, Micronesia
    # with Kita-Iō-jima ("Ogasawara Islands").
    assert {12156, 12755, 18831, 12532, 12892, 12885, 18782, 18830, 18941} <= inside
    # Heard and McDonald Islands, Kerguelen (Indian Ocean), the Kuril Islands, the Andes are not.
    assert not inside & {14283, 14282, 19168, 12120}
    # New Guinea stays off the Asia map; Kita-Iō-jima is on it, Easter Island on South America's.
    asia = set(gmba.subtree(attrs, gmba.roots(load_region("asia")))["gmba_id"])
    assert 18941 in asia and 12755 in load_region("asia")["gmba_exclude"]
    assert 18782 in set(gmba.subtree(attrs, gmba.roots(load_region("south_america")))["gmba_id"])
    # Hawaii is under none of North America's roots.
    assert 12885 not in set(gmba.subtree(attrs, gmba.roots(load_region("north_america")))["gmba_id"])


@pytest.mark.skipif(not fetched("ne_10m_admin_0_countries", "ne_10m_admin_1", "gmba_v2_standard"),
                    reason="Natural Earth countries or GMBA not fetched")
def test_oceania_focus_land():
    from pipeline.features.focus import focus

    land = focus(OCEANIA)
    on = lambda lon, lat: shapely.dwithin(land, shapely.Point(lon, lat), 0.03)  # noqa: E731
    # Sydney, Hobart, Macquarie Island, Auckland, Campbell Island, Port Moresby, Jayapura, Puncak Jaya,
    # Waigeo (Raja Ampat), Honolulu, Midway, Wake, Hanga Roa, Kita-Iō-jima, Guam, Suva, Nouméa, Papeete,
    # Apia, Bougainville, Darwin.
    for place in [(151.2, -33.87), (147.33, -42.88), (158.86, -54.62), (174.76, -36.85), (169.15, -52.54),
                  (147.18, -9.44), (140.7, -2.53), (137.16, -4.08), (130.9, -0.2), (-157.86, 21.31),
                  (-177.37, 28.21), (166.63, 19.29), (-109.43, -27.15), (141.285, 25.43), (144.79, 13.47),
                  (178.44, -18.14), (166.45, -22.27), (-149.57, -17.54), (-171.76, -13.83), (155.5, -6.2),
                  (130.84, -12.46)]:
        assert on(*place), place
    # Heard Island, Dili, Ambon, Tokyo, Santiago, Navassa, Christmas Island.
    for place in [(73.5, -53.1), (125.57, -8.56), (128.18, -3.69), (139.69, 35.69), (-70.65, -33.45),
                  (-75.03, 18.4), (105.6, -10.5)]:
        assert not on(*place), place


@pytest.mark.skipif(not (OUT / "oceania" / "mountains.json").exists(), reason="Oceania ranges not built")
def test_six_groups_under_one_top():
    with (OUT / "oceania" / "mountains.json").open(encoding="utf-8") as f:
        index = json.load(f)
    by_id = {f["id"]: f for f in index["features"]}
    top = by_id[index["root"]]
    assert top["name"] == "Oceania" and "New Guinea is shown whole" in top["note"]
    assert [by_id[c]["name"] for c in top["children"]] == [
        "New Guinea", "Australia", "New Zealand", "Melanesia", "Polynesia", "Micronesia"]
    # The opening view frames the main land, not Hawaii and Easter Island too (owner's choice, ADR 0015).
    assert [by_id[c]["name"] for c in top["frame"]] == ["New Guinea", "Australia", "New Zealand", "Melanesia"]


def test_top_frame_only_names_some_of_several_roots():
    with pytest.raises(ValueError, match="top_frame"):
        gmba.build({**OCEANIA, "top_frame": [12156, 12120]})
    with pytest.raises(ValueError, match="top_frame"):
        gmba.build({**load_region("north_america"), "top_frame": [12159]})


@pytest.mark.skipif(not all((OUT / r / "peaks.json").exists() for r in ("oceania", "south_america")),
                    reason="Oceania or South America peaks not built")
def test_easter_island_the_same_on_both_maps():
    """Easter Island's range has one ID on both maps, and holds the same peaks on both."""
    oc, sa = ({p["id"]: p for p in json.loads((OUT / r / "peaks.json").read_text(encoding="utf-8"))["peaks"]}
              for r in ("oceania", "south_america"))
    ranges = [{m["id"]: m for m in json.loads((OUT / r / "mountains.json").read_text(encoding="utf-8"))["features"]}
              for r in ("oceania", "south_america")]
    [easter] = [i for i, m in ranges[0].items() if m["source_ids"]["gmba"] == 18782]
    assert easter in ranges[1]
    on_oc, on_sa = ({i for i, p in peaks.items() if p["range"] == easter} for peaks in (oc, sa))
    assert on_oc and on_oc == on_sa
    assert "Terevaka" in {oc[i]["name"] for i in on_oc}
