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
    assert index["stats"]["hydrorivers"] == 370 and not index["stats"]["unchecked"]  # 72, 67 in stage 4, 231 in stage 5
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
    # Traces lying on another river's line are left out (Boteti on the Okavango, Rima on the Sokoto).
    assert "Q859594" not in by_qid and "Q3935839" not in by_qid
    # Stage 5: the Kotto's line relinked from an empty duplicate item, keeping its ID; the Ikopa,
    # Jur, Jukskei and Gibe, whose traces lie on other rivers' lines, left out.
    assert by_qid["Q1781597"]["source_ids"]["ne"] == [1159121351] and by_qid["Q1781597"]["id"] == "f027158"
    assert "Q30066076" not in by_qid
    assert not {"Q3138020", "Q2003254", "Q3811044", "Q4783754"} & set(by_qid)
    assert parent("Q3022691") == "Q209530"     # Riet -> Vaal (traced up its own branch, source_by_hand)
    assert parent("Q2332570") == "Q3022691"    # Modder -> Riet, now drawn
    assert parent("Q3541537") == "Q3241422"    # Tshopo -> Lindi, now drawn
    assert parent("Q20191053") == "Q645191"    # Mbéré -> Logone (gap-fill flows_into; Wikidata: none)
    # Second half: Natural Earth's unlinked Aïna line relinked, keeping its ID; the Nkam, Mwogo and
    # Thamalakane, which lie on drawn lines, left out.
    assert by_qid["Q4770458"]["source_ids"]["ne"] == [1159120621] and by_qid["Q4770458"]["id"] == "f027064"
    assert parent("Q4770458") == "Q1650057"    # Aïna -> Ivindo
    assert not {"Q4782691", "Q15260495", "Q4782353"} & set(by_qid)
    assert parent("Q15045862") == "Q505366"    # Rukarara -> Nyabarongo (its Wikidata mouth, the Mwogo, is not drawn)
    assert parent("Q4229119") == "Q1336233"    # Comaile -> Haddas (flows_into; Wikidata: Red Sea)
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
