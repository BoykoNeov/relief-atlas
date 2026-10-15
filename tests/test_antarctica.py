"""The pieces added for the Antarctica map (ADR 0016): Natural Earth's range outlines where GMBA has none,
the sub-Antarctic islands' GMBA ranges, the ice shelves as land, the map's edge at 85.05 S (Web Mercator's)
while the data go on to the pole, and the claims rule of docs/naming.md. The checks against real files skip
when the data is not fetched or built."""

from __future__ import annotations

import json

import pytest
import shapely

from pipeline.config import DRAW_MAX_LAT, MERCATOR_MAX_LAT, OUT, drawable, load_region
from pipeline.features import gmba, naming, ne_ranges, rivers
from pipeline.features.peaks import raw_file
from pipeline.raster.basemap import tile_range

SOURCES = rivers.manifest()
ANTARCTICA = load_region("antarctica")


def fetched(*sources: str) -> bool:
    return all(raw_file(SOURCES[s]).exists() for s in sources)


def test_drawable_cuts_at_the_map_edge_and_leaves_the_rest_alone():
    inside = shapely.box(-10, -80, 10, -60)
    assert drawable(inside) is inside
    cut = drawable(shapely.box(-10, -90, 10, -80))
    assert cut.bounds[1] == pytest.approx(-DRAW_MAX_LAT)
    # The tile rows end at the world's last row, however the rounding at 85.05 S falls.
    for z in range(1, 7):
        assert tile_range((-180, -MERCATOR_MAX_LAT, 180, -44), z)[3] == 2 ** z - 1


@pytest.mark.skipif(not fetched("ne_10m_admin_0_countries", "gmba_v2_standard", "ne_10m_antarctic_ice_shelves"),
                    reason="Natural Earth countries, ice shelves or GMBA not fetched")
def test_antarctica_focus_land():
    from pipeline.features.focus import focus

    land = focus(ANTARCTICA)
    on = lambda lon, lat: shapely.dwithin(land, shapely.Point(lon, lat), 0.02)  # noqa: E731
    # The South Pole, McMurdo, Vostok, King George Island, Peter I Island, the Balleny Islands, the South
    # Orkneys, Marion Island, Crozet, Kerguelen, Heard Island, Bouvet Island; the Ross and Ronne ice shelves.
    for place in [(0, -89.99), (166.67, -77.85), (106.84, -78.46), (-58.4, -62.1), (-90.6, -68.8),
                  (162.45, -66.42), (-44.7, -60.75), (37.75, -46.9), (51.75, -46.4), (69.5, -49.3),
                  (73.5, -53.1), (3.4, -54.42), (180, -81), (-60, -78)]:
        assert on(*place), place
    # Amsterdam Island, Europa Island (France's Scattered Islands), South Georgia, Macquarie and Campbell
    # Islands, Ushuaia, Cape Town, Oslo.
    for place in [(77.55, -37.83), (40.36, -22.37), (-36.5, -54.3), (158.9, -54.6), (169.1, -52.55),
                  (-68.3, -54.8), (18.4, -33.9), (10.7, 59.9)]:
        assert not on(*place), place


@pytest.mark.skipif(not fetched("ne_10m_regions_polys", "ne_10m_admin_0_countries", "gmba_v2_standard",
                                "ne_10m_antarctic_ice_shelves"), reason="Natural Earth or GMBA not fetched")
def test_natural_earth_ranges():
    from pipeline.features.focus import focus

    ranges = ne_ranges.read(ANTARCTICA, focus(ANTARCTICA), ANTARCTICA["equal_area"])
    by = {r.name: r for r in ranges}
    # One range each, though Natural Earth cuts both at the 180th meridian; "Queen Maude" is NAME's spelling.
    assert len(by) == len(ranges) and "Queen Maude Mountains" not in by
    assert by["Queen Maud Mountains"].ne_ids == [1159104493, 1730074691]
    tam = by["Transantarctic Mountains"]
    assert tam.geometry.bounds[0] == pytest.approx(-180, abs=1e-3) and tam.geometry.bounds[2] == pytest.approx(180, abs=1e-3)
    assert sorted(ranges[c].name for c in tam.children) == [
        "Admiralty Mountains", "Pensacola Mountains", "Prince Albert Mountains", "Queen Alexandra Range",
        "Queen Maud Mountains"]
    # The Admiralty Mountains reach 6% beyond the Transantarctic Mountains' outline: cut to it.
    assert tam.geometry.buffer(1e-6).contains(by["Admiralty Mountains"].geometry)
    assert by["Ellsworth Mountains"].parent is None and not by["Ellsworth Mountains"].children


@pytest.mark.skipif(not fetched("ne_10m_antarctic_claims"), reason="Natural Earth Antarctic claims not fetched")
def test_claims_south_of_60():
    def note(lon, lat):
        n = naming.antarctic_claims(shapely.Point(lon, lat))
        return n[0] if n else None

    assert note(-85.62, -78.53).startswith("Claimed by Chile.")  # Mount Vinson, west of the British claim (80 W)
    assert note(-79.0, -79.0).startswith("Claimed by Chile and the United Kingdom.")  # where they overlap
    assert note(167.15, -77.53).startswith("Claimed by New Zealand.")  # Mount Erebus
    assert note(-63, -68).startswith("Claimed by Argentina, Chile and the United Kingdom.")  # the Peninsula
    assert note(-133.6, -75.7).startswith("No country claims")  # the Flood Range, Marie Byrd Land
    assert "Antarctic Treaty" in note(106.84, -78.46)
    # North of 60 S: the islands are their countries', not claims.
    assert note(69.5, -49.3) is None and naming.antarctic_countries(shapely.Point(69.5, -49.3)) == []
    assert naming.antarctic_countries(shapely.Point(0, -89)) == ["Antarctica"]


@pytest.mark.skipif(not (OUT / "antarctica" / "mountains.json").exists(), reason="Antarctica ranges not built")
def test_built_ranges_and_peaks():
    with (OUT / "antarctica" / "mountains.json").open(encoding="utf-8") as f:
        index = json.load(f)
    by_id = {f["id"]: f for f in index["features"]}
    top = by_id[index["root"]]
    names = [by_id[c]["name"] for c in top["children"]]
    assert top["name"] == "Antarctica and the sub-Antarctic islands"
    assert {"Transantarctic Mountains", "Ellsworth Mountains", "Southern Indian Ocean Islands", "Bouvet Island"} <= set(names)
    # The opening view frames the mainland's ranges, not the islands.
    framed = {by_id[c]["name"] for c in top["frame"]}
    assert "Transantarctic Mountains" in framed and "Bouvet Island" not in framed
    for f in index["features"]:
        if f["source_ids"].get("natural_earth"):
            assert f["countries"] == ["Antarctica"] and "Antarctic Treaty" in f["claims"][0]
    islands = {f["name"]: f for f in index["features"]}
    assert islands["Prince Edward Islands"]["countries"] == ["ZAF"]
    assert "Amsterdam Island" not in islands

    peaks_map = OUT / "antarctica" / "peaks_map.json"
    if peaks_map.exists():
        with peaks_map.open(encoding="utf-8") as f:
            pm = json.load(f)
        lat = pm["fields"].index("lat")
        assert all(p[lat] >= -DRAW_MAX_LAT for p in pm["points"])
        tam = next(i for i, f in by_id.items() if f["name"] == "Transantarctic Mountains")
        listed = {p["id"]: p for p in pm["peaks"]}
        assert "Transantarctic Mountains" not in [listed[i]["name"] for i in pm["ranges"][tam]["highest_peaks"]]
