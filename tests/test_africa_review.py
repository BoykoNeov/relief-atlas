"""The hand review of the Africa map outside the north-west (ADR 0009, stage 2): peak heights where
merged records disagree, reviewed fixes that apply only where their records exist, Natural Earth
river fixes, and plateaus linked to the GMBA ranges that outline them; stage 3's rivers and relinked lines. Synthetic data where
possible; the checks against real files skip when the data is not there."""

from __future__ import annotations

import json
import shutil

import geopandas as gpd
import pandas as pd
import pytest
import shapely

from pipeline.config import OUT, load_region
from pipeline.features import peaks, rivers, terrain
from pipeline.features.ids import ID_FILE

AFRICA = load_region("africa")
SOURCES = rivers.manifest()


def geonames(rows: dict) -> pd.DataFrame:
    """GeoNames peak records: {geonameid: elevation}."""
    return pd.DataFrame(
        [{"geonameid": g, "name": f"gn{g}", "lon": 0.0, "lat": 0.0, "elevation": h, "dem": float("nan"),
          "fcode": "MT"} for g, h in rows.items()]
    ).set_index("geonameid")


def item(qid: str, height: float, sitelinks: int, geonames_ids=()) -> dict:
    return {"qid": qid, "labels": {"en": qid}, "heights_m": [height], "sitelinks": sitelinks,
            "coords": [[0.0, 0.0]], "classes": ["Q8502"], "geonames": list(geonames_ids)}


def test_merged_heights_most_agreed_first_then_best_known_item():
    # Mount Speke: the main item says 4,890 m, a bot item 4,990 m, one GeoNames record each. A tie,
    # so the best-known item (most sitelinks) decides; its QID sorting later must not matter.
    gn = geonames({"205425": 4890, "226220": 4990})
    wd = {"Q838875": item("Q838875", 4890, 17), "Q31395867": item("Q31395867", 4990, 1)}
    keys = [("geonames", "205425"), ("geonames", "226220"), ("wikidata", "Q838875"), ("wikidata", "Q31395867")]
    rec = peaks.describe(keys, gn, wd, {})
    assert [(h["source"], h["value"]) for h in rec["heights"]] == [
        ("wikidata", 4890), ("wikidata", 4990), ("geonames", 4890), ("geonames", 4990)]
    # Zerhoun: the better-known item says 1,025 m, the other item and GeoNames 1,118 m. Agreement wins.
    gn = geonames({"2526033": 1118})
    wd = {"Q8069401": item("Q8069401", 1025, 9), "Q19286550": item("Q19286550", 1118, 2)}
    keys = [("geonames", "2526033"), ("wikidata", "Q8069401"), ("wikidata", "Q19286550")]
    assert peaks.describe(keys, gn, wd, {})["heights"][0] == {
        "value": 1118, "source": "wikidata", "note": "Q19286550, P2044 elevation above sea level"}


def test_peak_merges_apply_only_where_their_records_are():
    gn = geonames({"1": 1000, "2": 1000})
    wd = [item("Q5", 1000, 3, ["1"])]
    ne = gpd.GeoDataFrame({"ne_id": [], "wikidataid": []}, geometry=[], crs="EPSG:4326")
    elsewhere = {"same_peak": [[("geonames", "157976"), ("wikidata", "Q7296")]], "not_a_peak": set()}
    recs, _ = peaks.merge(gn, wd, ne, elsewhere)  # Kilimanjaro's records are not in this region: skipped
    assert len(recs) == 2
    here = {"same_peak": [[("geonames", "2"), ("wikidata", "Q5")]], "not_a_peak": set()}
    assert len(peaks.merge(gn, wd, ne, here)[0]) == 1
    typo = {"same_peak": [[("geonames", "2"), ("wikidata", "Q55")]], "not_a_peak": set()}
    with pytest.raises(ValueError, match="not found"):
        peaks.merge(gn, wd, ne, typo)


def split_rows() -> gpd.GeoDataFrame:
    """Two Natural Earth rows: a line along the equator from 0 to 2 E, and a two-part line."""
    return gpd.GeoDataFrame(
        {"ne_id": [1, 2], "wikidataid": ["Q1", "Q2"], "name": ["Upper", "Two"], "name_en": ["Upper", "Two"],
         "name_fr": ["Haut", "Deux"], "scalerank": [3, 6], "min_zoom": [3.0, 5.0]},
        geometry=[shapely.LineString([(0, 0), (1, 0), (2, 0)]),
                  shapely.MultiLineString([[(0, 1), (1, 1)], [(5, 5), (6, 5)]])], crs="EPSG:4326")


def test_split_cuts_a_piece_off_for_another_river():
    splits = {1: [{"ne_id": 1, "name": "Lower", "at": [1.0, 0.01], "piece": [1.9, 0.0], "wikidata": "Q9"}],
              2: [{"ne_id": 2, "name": "Other", "piece": [5.5, 5.0], "wikidata": None}]}
    ne = rivers.apply_splits(split_rows(), splits)
    rows = {(r.ne_id, r.piece_of): r for r in ne.itertuples()}
    assert set(rows) == {(1, 0), (2, 0), (1, 1)}
    assert rows[(1, 0)].geometry.bounds == (0.0, 0.0, 1.0, 0.0) and rows[(1, 0)].wikidataid == "Q1"
    piece = rows[(1, 1)]
    assert piece.geometry.bounds == (1.0, 0.0, 2.0, 0.0) and piece.wikidataid == "Q9"
    assert piece.scalerank == 3 and piece.min_zoom == 3.0          # drawn as before
    assert not {type(piece.name), type(piece.name_fr)} & {str}      # but not under the other river's names
    assert rows[(2, 0)].geometry.equals(shapely.LineString([(0, 1), (1, 1)]))   # a part dropped (null)
    # A piece claims no Natural Earth ID: its row keeps it.
    grouped = {r["wikidata"]: r for r in rivers.natural_earth_rivers(ne)}
    assert grouped["Q9"]["ne_ids"] == [] and grouped["Q9"]["ne_pieces"] == [1]
    assert grouped["Q1"]["ne_ids"] == [1] and grouped["Q9"]["names"] == {}


@pytest.mark.parametrize("entry, message", [
    ({"at": [1.0, 0.5], "piece": [1.9, 0.0]}, "km from the line"),          # cut point off the line
    ({"at": [2.0, 0.0], "piece": [1.9, 0.0]}, "at an end"),                  # nothing to cut off
    ({"at": [1.0, 0.0], "piece": [1.0, 0.0]}, "does not pick one piece"),   # piece point on both sides
    ({"at": [1.0, 0.0], "piece": [5.0, 5.0]}, "does not pick one piece"),   # piece point on neither
])
def test_split_stops_on_points_that_do_not_fit(entry, message):
    with pytest.raises(ValueError, match=message):
        rivers.apply_splits(split_rows(), {1: [{"ne_id": 1, "name": "x", "wikidata": "Q9", **entry}]})


@pytest.mark.skipif(not rivers.ne_path(SOURCES["ne_10m_rivers"]).exists(), reason="Natural Earth rivers not fetched")
def test_natural_earth_river_fixes_are_applied_on_read():
    ne = rivers.read_natural_earth(SOURCES["ne_10m_rivers"], AFRICA["bbox"]).set_index("ne_id")
    assert not {1159113913, 1159113931, 1159113967} & set(ne.index)  # the Suez and Ismailiya canals
    assert ne.at[1159118697, "wikidataid"] == "Q320649"   # a piece of the Kunene joins the Cunene
    assert ne.at[1159127295, "wikidataid"] == "Q913801"   # Lukenie, not a one-article namesake
    assert ne.at[1159110017, "wikidataid"] == "Q4771055"  # "Cess" is the Cestos
    assert not isinstance(ne.at[1159127801, "wikidataid"], str)  # Lua: its item was a stream 700 km away
    assert ne.at[1159118079, "wikidataid"] == "Q3453117"  # Ruki, not the Tshuapa (stage 3)
    assert ne.at[1159121631, "wikidataid"] == "Q2411947"  # "Géba" is the Corubal (stage 3)


needs_africa_rivers = pytest.mark.skipif(
    not all(rivers.raw_file(SOURCES[s]).exists() for k, s in AFRICA["rivers"].items() if k not in ("note", "zoom_shift")),
    reason="Africa river sources not fetched",
)


@needs_africa_rivers
def test_africa_rivers_stage3(tmp_path):
    id_file = tmp_path / "feature_ids.csv"
    shutil.copy(ID_FILE, id_file)
    before = id_file.read_bytes()
    index = rivers.build(AFRICA, id_file=id_file)
    assert id_file.read_bytes() == before, "Africa build added IDs: run `python -m pipeline.features.rivers africa` and commit feature_ids.csv"
    by_qid = {r["source_ids"]["wikidata"]: r for r in index["rivers"] if r["source_ids"]["wikidata"]}
    # A line moved off another river's feature (`moved_from`) gets its own river's ID; the river it
    # left keeps the old one.
    assert by_qid["Q3453117"]["source_ids"]["ne"] == [1159118079]          # Ruki
    assert 1159118079 not in by_qid["Q2635327"]["source_ids"]["ne"]        # Tshuapa
    assert by_qid["Q201520"]["id"] == "f027122"                            # Geba keeps its ID, now traced
    assert by_qid["Q201520"]["geometry_source"] == "hydrorivers"
    assert by_qid["Q2411947"]["source_ids"]["ne"] == [1159121631]          # Corubal: Natural Earth's line
    assert by_qid["Q2411947"]["id"] != "f027122"
    # Stage 3 gap-fill: 35 rivers with 20 to 24 sitelinks, all checked and drawn.
    for q in ("Q1487426", "Q808543", "Q2573357", "Q153506", "Q1757939", "Q600795", "Q505366", "Q1233042"):
        assert by_qid[q]["geometry_source"] == "hydrorivers", q
    assert index["stats"]["hydrorivers"] == 377 and not index["stats"]["unchecked"]  # 72, 67 in stage 4, 231 in stage 5, 7 in stage 6
    # A river's own Wikidata mouth wins over other items' tributary lists (the Bia lists the
    # Ankobra; the Red Volta, which flows into the White Volta, lists it as its tributary).
    by_id = {r["id"]: r for r in index["rivers"]}
    for q in ("Q557411", "Q1259188"):   # Ankobra, White Volta
        assert by_qid[q]["parent"] is None, q
    assert by_id[by_qid["Q2083328"]["parent"]]["source_ids"]["wikidata"] == "Q1259188"  # Red Volta
    # Stage 4: Natural Earth lines of the same river, unlinked or linked to a redirect, relinked;
    # they keep their feature IDs.
    for q, ne_id, fid in (("Q1493334", 1159114673, "f027062"), ("Q3048266", 1159128007, "f027068"),
                          ("Q31857611", 1159128195, "f027070"), ("Q2661731", 1159127779, "f027133"),
                          ("Q4770584", 1159128995, "f027141")):   # Ganale Dorya, Inkisi, Auob, Alima, Bagoé
        assert by_qid[q]["source_ids"]["ne"] == [ne_id] and by_qid[q]["id"] == fid, q
    parent = lambda q: by_id[by_qid[q]["parent"]]["source_ids"]["wikidata"]  # noqa: E731
    assert parent("Q31857611") == "Q4139868"   # Auob -> Nossob (overrides' flows_into; Wikidata: Orange)
    assert parent("Q16918124") == "Q204806"    # Faro -> Benue (gap-fill flows_into; Wikidata: Sanaga)
    assert parent("Q3744127") == "Q4786973"    # Aba -> Imo, now drawn
    assert parent("Q1717927") == "Q1493334"    # Weyib -> Ganale Dorya, relinked
    # Stage 5: the Kotto's line relinked from an empty duplicate item, keeping its ID. The Jur, counted
    # in the Bahr el Ghazal by Wikidata's source point, stays out (stage 6, owner's choice).
    assert by_qid["Q1781597"]["source_ids"]["ne"] == [1159121351] and by_qid["Q1781597"]["id"] == "f027158"
    assert "Q30066076" not in by_qid
    assert "Q2003254" not in by_qid
    assert parent("Q3022691") == "Q209530"     # Riet -> Vaal (traced up its own branch, source_by_hand)
    assert parent("Q2332570") == "Q3022691"    # Modder -> Riet, now drawn
    assert parent("Q3541537") == "Q3241422"    # Tshopo -> Lindi, now drawn
    assert parent("Q20191053") == "Q645191"    # Mbéré -> Logone (gap-fill flows_into; Wikidata: none)
    # Second half: Natural Earth's unlinked Aïna line relinked, keeping its ID.
    assert by_qid["Q4770458"]["source_ids"]["ne"] == [1159120621] and by_qid["Q4770458"]["id"] == "f027064"
    assert parent("Q4770458") == "Q1650057"    # Aïna -> Ivindo
    assert parent("Q4229119") == "Q1336233"    # Comaile -> Haddas (flows_into; Wikidata: Red Sea)
    # Stage 6: pieces of Natural Earth lines that are other rivers, given to them. The line keeps its
    # Natural Earth ID and feature; the piece claims neither.
    for q, donor, keeps in (("Q171649", 1159128035, "Q171436"),    # Ubangi, below the Uele
                            ("Q4783754", 1159116533, "Q273456"),   # Gibe, above the Omo
                            ("Q1499639", 1159125959, "Q2750140"),  # Ruvubu, above the Kagera
                            ("Q859594", 1159114093, "Q188773"),    # Boteti, Thamalakane: off the Okavango
                            ("Q4782353", 1159114093, "Q188773"),
                            ("Q4783200", 1159114175, "Q205428"),   # Rutshuru, off the Semliki
                            ("Q3138020", 1159121175, None)):       # Ikopa: the Betsiboka is traced now
        assert by_qid[q]["source_ids"]["ne_pieces"] == [donor] and donor not in by_qid[q]["source_ids"]["ne"], q
        assert keeps is None or donor in by_qid[keeps]["source_ids"]["ne"], q
    assert by_qid["Q171649"]["id"] == "f027109" and by_qid["Q171436"]["id"] == "f027107"   # Ubangi, Uele keep theirs
    assert by_qid["Q425"]["id"] == "f027180" and by_qid["Q425"]["geometry_source"] == "hydrorivers"   # Betsiboka
    assert 1159114169 not in by_qid["Q205428"]["source_ids"]["ne"]   # lake centrelines dropped
    # Traces that ran up a tributary start where it joins, and the tributary is drawn.
    for q, p in (("Q4783754", "Q273456"), ("Q1499639", "Q2750140"), ("Q4782353", "Q859594"),
                 ("Q3138020", "Q425"), ("Q1002066", "Q476317"), ("Q3935839", "Q2092438"),
                 ("Q4782691", "Q1405842"), ("Q15260495", "Q505366"), ("Q3811044", "Q3643145"),
                 ("Q1878289", "Q1499639"), ("Q4927700", "Q1002066"), ("Q15045862", "Q15260495"),
                 ("Q4783759", "Q4783754")):   # ... Blood -> Buffalo, Rukarara -> Mwogo, Gilgel Gibe -> Gibe
        assert parent(q) == p, q
    assert "Q4783432" not in by_qid   # Mitong: no fork at which the Abanga's upper course would end
    # Delta channels Natural Earth draws under their river's name: whole parts or pieces, no parent.
    for q, donor in (("Q1780830", 1159123305), ("Q4346970", 1159126215)):   # Nun (Niger), Chinde (Zambezi)
        assert by_qid[q]["source_ids"]["ne_pieces"] == [donor] and by_qid[q]["parent"] is None, q
    assert by_qid["Q1499639"]["name"] == "Ruvubu"   # a piece's display name (Wikidata: "Rurubu River")
    assert "Ruvubu" in [t["name"] for t in by_qid["Q2750140"]["tributaries"]]
    # Reviewed display names (owner's choice): Wikidata labels the Mwenezi "Runde River".
    assert by_qid["Q640970"]["name"] == "Mwenezi" and by_qid["Q270986"]["name"] == "Runde River"
    assert by_qid["Q15045847"]["name"] == "Koko River"
    assert "Mwenezi" in [t["name"] for t in by_qid["Q173017"]["tributaries"]]   # named so everywhere


needs_africa = pytest.mark.skipif(
    not all(terrain.raw_file(SOURCES[s]).exists() for k, s in AFRICA["terrain"].items() if k not in ("note", "min_wikipedias"))
    or not (OUT / "africa" / "mountains.json").exists(),
    reason="Africa terrain sources not fetched or GMBA step not run",
)


@pytest.fixture(scope="module")
def africa_terrain(tmp_path_factory):
    id_file = tmp_path_factory.mktemp("ids") / "feature_ids.csv"
    shutil.copy(ID_FILE, id_file)
    before = id_file.read_bytes()
    index = terrain.build(AFRICA, id_file=id_file)
    return index, id_file.read_bytes() == before


@needs_africa
def test_africa_terrain_ids_already_committed(africa_terrain):
    assert africa_terrain[1], "Africa build added IDs: run `python -m pipeline.features.terrain africa` and commit feature_ids.csv"


@needs_africa
def test_africa_terrain_review(africa_terrain):
    index, _ = africa_terrain
    feats = index["features"]
    named = lambda n: [f for f in feats if f["name"] == n]  # noqa: E731
    # One feature per landform: outline and point merged, a redirect followed.
    for name in ("Libyan Plateau", "Great Karoo", "Masai Steppe"):  # Wikidata's spelling wins
        assert len(named(name)) == 1, name
    assert not named("Maasai Steppe")
    calanshio = named("Calanshio Sand Sea")
    assert len(calanshio) == 1 and calanshio[0]["outline"] and calanshio[0]["type"] == "erg"
    assert named("Sahel")[0]["source_ids"]["wikidata"] == "Q66065"
    # Not landforms we draw.
    for name in ("Sinai Peninsula", "Kebira Crater", "Achada Santo António"):
        assert not named(name), name
    assert named("Giza Plateau")[0]["type"] == "plateau"
    assert named("Azande Plateau")

    # Plateaus that GMBA also outlines are linked to that range, by Wikidata ID or a reviewed entry.
    with (OUT / "africa" / "mountains.json").open(encoding="utf-8") as f:
        ranges = {m["id"]: m for m in json.load(f)["features"]}
    assert all(f["range"] in ranges for f in feats if f["range"])
    assert ranges[named("Fouta Djallon")[0]["range"]]["source_ids"]["gmba"] == 11339
    assert ranges[named("Tagant")[0]["range"]]["source_ids"]["gmba"] == 19784
    assert named("Karoo")[0]["range"] == named("Great Karoo")[0]["range"]
    assert not named("Sahara")[0]["range"]
    assert index["stats"]["also_ranges"] >= 25

    # Stage 4: a point needs an article in a Wikipedia other than Cebuano's (min_wikipedias).
    assert index["stats"]["points_left_out_few_wikipedias"] == ["Q14374483", "Q23810674", "Q32016715",
                                                                "Q49604223", "Q49604246"]
    for name in ("Sefula", "Gassi el Hassi", "Plaine des Salazes"):
        assert not named(name), name
    assert named("Liondo") and named("Plaine des Palmistes")  # one real article is enough
