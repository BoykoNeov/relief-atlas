"""The pieces added for the South America map (ADR 0012): whole countries of another continent added to
the focus land, French Guiana and Bonaire by province, the island and Darién ranges GMBA files elsewhere,
and the panel's notes on claimed land. Synthetic data where possible; the checks against real files skip
when the data is not fetched."""

from __future__ import annotations

import json

import pytest
import shapely

from pipeline.config import OUT, load_region
from pipeline.features import gmba, naming, rivers
from pipeline.features.peaks import raw_file

SOURCES = rivers.manifest()
SOUTH_AMERICA = load_region("south_america")


def fetched(*sources: str) -> bool:
    return all(raw_file(SOURCES[s]).exists() for s in sources)


# --- the region's settings ------------------------------------------------------------------------

@pytest.mark.skipif(not fetched("gmba_v2_standard"), reason="GMBA not fetched")
def test_roots_take_the_islands_and_darien_and_nothing_of_central_america_or_the_antilles():
    attrs = gmba.read_attributes()
    inside = set(gmba.subtree(attrs, gmba.roots(SOUTH_AMERICA))["gmba_id"])
    # Andes, Darién (Serranía del Baudó), Trinidad, Tobago, Galápagos, Juan Fernández, Easter Island,
    # the Falklands, South Georgia.
    assert {12120, 17783, 11863, 14610, 14609, 18774, 19975, 18782, 18899, 14273} <= inside
    # Chorotega Highlands (Costa Rica, Panama), Martinique, Grenada, St Helena, Bouvet Island.
    assert not inside & {17784, 13949, 13950, 14274, 14277}


# --- real data --------------------------------------------------------------------------------------

@pytest.mark.skipif(not fetched("ne_10m_admin_0_countries", "ne_10m_admin_1", "gmba_v2_standard"),
                    reason="Natural Earth countries or GMBA not fetched")
def test_south_america_focus_land():
    from pipeline.features.focus import focus

    land = focus(SOUTH_AMERICA)
    on = lambda lon, lat: shapely.dwithin(land, shapely.Point(lon, lat), 0.01)  # noqa: E731
    # Cayenne, Stanley, Grytviken, Puerto Ayora, Robinson Crusoe Island, Hanga Roa, Port of Spain, San
    # Fernando (south Trinidad, outside GMBA's Northern Range), Scarborough, Oranjestad, Willemstad,
    # Kralendijk, Fernando de Noronha, San Andrés, Ushuaia, Turbo (Colombia's side of the Darién).
    for place in [(-52.33, 4.94), (-57.85, -51.69), (-36.51, -54.28), (-90.31, -0.74), (-78.83, -33.64),
                  (-109.43, -27.15), (-61.51, 10.66), (-61.47, 10.28), (-60.74, 11.18), (-70.03, 12.52),
                  (-68.93, 12.11), (-68.27, 12.15), (-32.42, -3.85), (-81.7, 12.55), (-68.3, -54.8),
                  (-76.73, 8.09)]:
        assert on(*place), place
    # Panama City, Yaviza and Puerto Obaldía (Panama's side of the Darién), Bridgetown, Grenada,
    # Fort-de-France, Saba.
    for place in [(-79.52, 8.98), (-77.69, 8.16), (-77.42, 8.67), (-59.61, 13.1), (-61.75, 12.06),
                  (-61.07, 14.6), (-63.23, 17.63)]:
        assert not on(*place), place


def test_also_rejects_an_unknown_country():
    from pipeline.features import focus

    region = {"focus": {**SOUTH_AMERICA["focus"], "also": ["Trinidad"]}}
    if not fetched("ne_10m_admin_0_countries"):
        pytest.skip("Natural Earth countries not fetched")
    with pytest.raises(ValueError, match="Trinidad"):
        focus.build_focus(region)


# --- claimed land (docs/naming.md) -------------------------------------------------------------------

def test_claims_note_only_more_than_a_sliver(monkeypatch):
    monkeypatch.setattr(naming, "claimed", lambda: [(shapely.box(0, 0, 10, 10), "claimed")])
    assert naming.claims(shapely.box(2, 2, 4, 4)) == ["claimed"]
    assert naming.claims(shapely.box(5, 2, 15, 4)) == ["claimed"]                # partly in it
    assert naming.claims(shapely.Point(3, 3)) == ["claimed"]
    assert naming.claims(shapely.box(2, 2, 10.0001, 4).difference(shapely.box(2, 2, 10, 4))) == []
    assert naming.claims(shapely.box(20, 20, 21, 21)) == [] and naming.claims(None) == []


@pytest.mark.skipif(not fetched("ne_10m_admin_0_disputed_areas"), reason="Natural Earth disputed areas not fetched")
def test_claims_on_real_places():
    falklands, essequibo = naming.CLAIMS["Falkland Is."], naming.CLAIMS["West of Essequibo River"]
    assert naming.claims(shapely.Point(-58.85, -51.70)) == [falklands]                   # Mount Usborne
    assert naming.claims(shapely.Point(-36.75, -54.40)) == [naming.CLAIMS["S. Georgia"]]  # Mount Paget
    assert naming.claims(shapely.Point(-60.2, 7.5)) == [essequibo]                       # Guyana's North West
    for town in [(-58.16, 6.8), (-66.9, 10.5), (-68.3, -54.8)]:                         # Georgetown, Caracas, Ushuaia
        assert naming.claims(shapely.Point(town)) == [], town


# --- Wikidata's "mul" labels ---------------------------------------------------------------------------

def test_mul_label_is_english_only_where_english_is_missing():
    from pipeline.sources.wikidata import english_from_mul

    snap = {"items": [{"labels": {"mul": "Pantanal", "ru": "Пантанал"}},
                      {"labels": {"mul": "Paraná", "en": "Paraná River"}},
                      {"labels": {"es": "río Nahueve"}}, {"qid": "Q1"}],
            "others": {"Q2": {"labels": {"mul": "Bolivia"}}}}
    english_from_mul(snap)
    assert [it.get("labels") for it in snap["items"]] == [
        {"en": "Pantanal", "ru": "Пантанал"}, {"en": "Paraná River"}, {"es": "río Nahueve"}, None]
    assert snap["others"]["Q2"]["labels"] == {"en": "Bolivia"}
    items = [{"labels": {"mul": "Aconcagua"}}]                      # peaks: a bare list of items
    assert english_from_mul(items) == [{"labels": {"en": "Aconcagua"}}]


# --- peaks (ADR 0012, stage 2) -----------------------------------------------------------------------

PEAKS_OUT = OUT / "south_america" / "peaks.json"


@pytest.mark.skipif(not PEAKS_OUT.exists(), reason="South America peaks not built")
def test_volcanic_cones_and_reviewed_duplicates():
    with PEAKS_OUT.open(encoding="utf-8") as f:
        index = json.load(f)
    by_wd = {}
    for p in index["peaks"]:
        by_wd.setdefault(p["source_ids"]["wikidata"], []).append(p)
    with (OUT / "south_america" / "mountains.json").open(encoding="utf-8") as f:
        ranges = {m["name"]: m["id"] for m in json.load(f)["features"]}
    # GeoNames files Lanín as a volcanic cone (CONE); it counts as a peak and tops its range.
    [lanin] = by_wd["Q389121"]
    assert lanin["source_ids"]["geonames"] == 3849737 and lanin["kind"] == "volcano"
    assert index["ranges"][ranges["Northern Patagonian Andes (nn)"]]["highest_point"] == lanin["id"]
    # A peak in Wikidata twice, the bot item made from GeoNames' Spanish record merged by hand.
    assert len(by_wd["Q2812161"]) == 1 and "Q31508380" not in by_wd  # Solimana
    # Mocho-Choshuenco is drawn at El Mocho, its higher summit; Choshuenco is a peak of its own.
    [mocho] = by_wd["Q3132346"]
    assert mocho["source_ids"]["geonames"] == 11900882
    assert [p for p in index["peaks"] if p["source_ids"]["geonames"] == 3870941]
