"""The pieces added for the North America map (ADR 0014): a focus land clipped by two boxes, one across the
180th meridian; the Commander Islands on the Asia map too; the sliver GMBA's Hispaniola outlines share; the
note on a single root; the US peak query box by box; the notes on Belize, Navassa, Denali and
the Gulf of Mexico. Synthetic data where possible; the checks against real files skip when the data is
not fetched or built."""

from __future__ import annotations

import json

import geopandas as gpd
import pandas as pd
import pytest
import shapely

from pipeline.config import OUT, load_region
from pipeline.features import gmba, naming, rivers
from pipeline.features.focus import clipped
from pipeline.features.peaks import raw_file

SOURCES = rivers.manifest()
NORTH_AMERICA = load_region("north_america")


def fetched(*sources: str) -> bool:
    return all(raw_file(SOURCES[s]).exists() for s in sources)


# --- the region's settings ------------------------------------------------------------------------

@pytest.mark.skipif(not fetched("gmba_v2_standard"), reason="GMBA not fetched")
def test_roots_take_the_continent_and_not_hawaii():
    attrs = gmba.read_attributes()
    inside = set(gmba.subtree(attrs, gmba.roots(NORTH_AMERICA))["gmba_id"])
    # Rocky Mountains, Greenland, Darién (also on South America's map), Trinidad and Tobago, the
    # Commander Islands (also on Asia's), Hispaniola's Cordillera Central.
    assert {12105, 11366, 17783, 14610, 14609, 15795, 11241} <= inside
    # Hawaii and Mauna Kea, the Andes are not under GMBA's North America.
    assert not inside & {12885, 11610, 12120}
    # Asia takes the Commander Islands and their two islands, not the Aleutian arc above them.
    asia = set(gmba.subtree(attrs, gmba.roots(load_region("asia")))["gmba_id"])
    assert {15795, 19200, 19201} <= asia and not asia & {11118, 15793}


def test_clip_by_two_boxes_one_across_180():
    world = shapely.box(-180, -90, 180, 90)
    land = clipped(world, [[164.0, 45.0, -10.0, 90.0], [-140.0, 4.0, -10.0, 46.0]])
    inside = lambda lon, lat: land.covers(shapely.Point(lon, lat))  # noqa: E731
    assert inside(173.2, 52.9) and inside(-176.6, 51.9)            # Attu, Adak: both sides of 180
    assert inside(-100, 40) and inside(-40, 70)                    # the continent, Greenland
    assert not inside(-157.9, 21.3) and not inside(-177.4, 28.2)   # Honolulu, Midway
    assert not inside(166.6, 19.3) and not inside(0, 50)           # Wake, Europe
    # One box that does not cross 180 clips as before.
    assert clipped(world, [-32.0, 34.0, 180.0, 90.0]).equals(shapely.box(-32, 34, 180, 90))


# --- real data --------------------------------------------------------------------------------------

@pytest.mark.skipif(not fetched("ne_10m_admin_0_countries", "ne_10m_admin_1", "gmba_v2_standard"),
                    reason="Natural Earth countries or GMBA not fetched")
def test_north_america_focus_land():
    from pipeline.features.focus import focus

    land = focus(NORTH_AMERICA)
    on = lambda lon, lat: shapely.dwithin(land, shapely.Point(lon, lat), 0.02)  # noqa: E731
    # Attu, Adak, Nuuk, Hamilton (Bermuda), Pointe-à-Pitre, Fort-de-France, Kralendijk, Saba, Sint
    # Eustatius, Port of Spain, Panama City, Yaviza, Cocos Island, Navassa, Havana, Socorro (Revillagigedo),
    # Guadalupe Island, Little Diomede.
    for place in [(173.2, 52.9), (-176.65, 51.88), (-51.72, 64.18), (-64.78, 32.29), (-61.53, 16.24),
                  (-61.07, 14.6), (-68.27, 12.15), (-63.233, 17.63), (-62.98, 17.48), (-61.51, 10.66),
                  (-79.52, 8.98), (-77.69, 8.16), (-87.06, 5.53), (-75.01, 18.40), (-82.37, 23.11),
                  (-110.95, 18.78), (-118.29, 29.03), (-168.95, 65.76)]:
        assert on(*place), place
    # Honolulu, Midway, Wake, Clipperton, Bogotá, San Andrés, Nikolskoye (Bering Island, Asia's land),
    # Reykjavík.
    for place in [(-157.86, 21.31), (-177.37, 28.21), (166.63, 19.29), (-109.21, 10.30), (-74.07, 4.71),
                  (-81.70, 12.58), (165.99, 55.2), (-21.9, 64.1)]:
        assert not on(*place), place


# --- GMBA ---------------------------------------------------------------------------------------------

def test_a_listed_sliver_is_cut_and_any_other_overlap_stops(monkeypatch):
    a = shapely.box(0, 0, 1, 1)
    b = shapely.Polygon([(1 - 2e-6, 0), (2, 0), (2, 1), (1 + 2e-6, 1)])  # crosses a's edge by a sliver
    inside = pd.DataFrame({"gmba_id": [1, 2], "Hier_Lvl": [3, 3]})
    outlines = gpd.GeoDataFrame(geometry=[a, b], index=[1, 2])
    monkeypatch.setattr(gmba, "SLIVERS", {})
    with pytest.raises(ValueError, match="overlap"):
        gmba.simplified(inside, outlines, [0.01])
    monkeypatch.setattr(gmba, "SLIVERS", {2: [1]})
    out = gmba.simplified(inside, outlines, [0.01])
    assert shapely.intersection(out[1], out[2]).area == 0


MOUNTAINS = OUT / "north_america" / "mountains.json"


@pytest.mark.skipif(not MOUNTAINS.exists(), reason="North America ranges not built")
def test_one_root_is_the_top_and_carries_the_note():
    with MOUNTAINS.open(encoding="utf-8") as f:
        index = json.load(f)
    by_id = {m["id"]: m for m in index["features"]}
    top = by_id[index["root"]]
    assert top["source_ids"]["gmba"] == 12159 and top["parent"] is None and len(top["children"]) == 6
    assert "Hawaii" in top["note"] and "Commander Islands" in top["note"]
    assert not any("note" in m for m in index["features"] if m is not top)


PEAKS = {r: OUT / r / "peaks.json" for r in ("north_america", "south_america")}


@pytest.mark.skipif(not all(p.exists() for p in PEAKS.values()), reason="peaks not built for both Americas")
def test_darien_peaks_on_both_maps_with_one_id():
    """The ranges on both maps (the Darién, Trinidad, Tobago) hold the same peaks: this map reads Colombia's
    sources for the Darién."""
    na, sa = ({p["id"]: p for p in json.loads(PEAKS[r].read_text(encoding="utf-8"))["peaks"]} for r in PEAKS)
    shared = set.intersection(*({m["id"] for m in json.loads((OUT / r / "mountains.json").read_text(
        encoding="utf-8"))["features"]} for r in PEAKS))
    on_na, on_sa = ({i for i, p in peaks.items() if p["range"] in shared} for peaks in (na, sa))
    assert len(on_na) > 100
    assert on_na == on_sa
    assert {"Cerro Gandí", "Alto Limón", "Cerro Turcandí"} <= {na[i]["name"] for i in on_na}


# --- Wikidata: the US box by box ----------------------------------------------------------------------

def test_boxes_one_query_each(monkeypatch):
    from pipeline.sources import wikidata

    asked = []
    monkeypatch.setattr(wikidata, "query", lambda sparql: asked.append(sparql) or [])
    wikidata.items_rows("Q8502", "Q30", [[164, 4, 180, 84], [-180, 4, -150, 84]])
    assert len(asked) == 2
    assert '"Point(164 4)"' in asked[0] and '"Point(180 84)"' in asked[0]
    assert '"Point(-180 4)"' in asked[1] and '"Point(-150 84)"' in asked[1]
    asked.clear()
    wikidata.items_rows("Q8502", "Q96", None)
    assert len(asked) == 1 and "wikibase:box" not in asked[0]


# --- claimed land and other names (docs/naming.md) ----------------------------------------------------

@pytest.mark.skipif(not fetched("ne_10m_admin_0_disputed_areas"), reason="Natural Earth disputed areas not fetched")
def test_belize_and_navassa_claims():
    belize, navassa = naming.CLAIMS["Belize"], naming.CLAIMS["Navassa I."]
    assert naming.claims(shapely.Point(-88.9, 16.5)) == [belize]          # the Maya Mountains
    assert naming.claims(shapely.Point(-75.01, 18.40)) == [navassa]
    for town in [(-88.20, 17.50), (-88.77, 17.25), (-90.51, 14.63)]:      # Belize City, Belmopan, Guatemala City
        assert naming.claims(shapely.Point(town)) == [], town


def test_name_notes():
    assert naming.name_notes(["Q130018"]) == [naming.NAME_NOTES["Q130018"]]
    assert naming.name_notes(["Q12630", "Q1", "Q12630"]) == [naming.NAME_NOTES["Q12630"]]
    assert naming.name_notes([None]) == []
