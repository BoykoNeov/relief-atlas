"""Plains, plateaus and deserts (ADR 0008), smoke-tested on the Atlas region."""

from __future__ import annotations

import shutil

import pytest

from pipeline.config import load_region
from pipeline.features import peaks, terrain
from pipeline.features.ids import ID_FILE

REGION = load_region("atlas")
SOURCES = terrain.manifest()
needs_data = pytest.mark.skipif(
    not all(terrain.raw_file(SOURCES[s]).exists() for s in REGION["terrain"].values()),
    reason="terrain sources not fetched (pipeline/sources/fetch.py)",
)


def test_type_takes_the_most_specific_class():
    assert terrain.wikidata_type({"instance_of": ["Q8514", "Q75520", "Q757301"]}) == "hamada"  # Hamada du Draa
    assert terrain.wikidata_type({"instance_of": ["Q8514", "Q319120"]}) == "erg"  # Grand Erg Occidental
    assert terrain.wikidata_type({"instance_of": ["Q82794", "Q160091"]}) == "plain"  # Tadla: region + plain
    assert terrain.wikidata_type({"instance_of": ["Q46831"]}) is None  # a mountain range is not ours


def test_names_are_capitalised():
    assert terrain.capitalised("plaine de Mornag") == "Plaine de Mornag"
    assert terrain.capitalised("Erg Chebbi") == "Erg Chebbi"


def test_bot_wikipedias_do_not_count():
    # Sefula (Zambia): Cebuano and Commons, no article of its own; Liondo: English and Cebuano.
    assert terrain.real_wikipedias({"wikipedias": ["ceb"]}) == 0
    assert terrain.real_wikipedias({"wikipedias": ["ceb", "en"]}) == 1
    assert terrain.real_wikipedias({"wikipedias": []}) == 0


def test_zoom_floor_keeps_a_minor_point_from_blocking_a_major_one():
    # A minor point alone at wide zooms, and a famous one nearby: without floors the minor one takes
    # the room first (at zoom 3) and the famous one waits until they no longer collide.
    coords = [[10.3, 36.7], [8.4, 33.7], [-5.0, 25.0]]
    scores = [2, 39, 69]
    floors = [terrain.zoom_floor(s) for s in scores]
    zooms = peaks.min_zooms(coords, scores, terrain.LABEL_SPACING_PX, floors)
    assert zooms[1] < zooms[0]
    assert all(z >= f for z, f in zip(zooms, floors))


def test_hold_keeps_room_for_a_point_crowded_only_for_now():
    # Karakum, Kyzyl Kum, Turan Depression, Aral Karakum (Asia, ADR 0010 stage 5). Karakum crowds
    # Kyzyl Kum out at zoom 3.5 only; without holding its room, Aral Karakum takes it there, and it
    # and the Turan Depression keep Kyzyl Kum off the map until zoom 5.5.
    coords = [[58.46, 40.64], [63.41, 43.75], [63.3, 42.32], [63.02, 46.69]]
    scores = [91, 73, 47, 32]
    floors = [terrain.zoom_floor(s) for s in scores]
    loose = peaks.min_zooms(coords, scores, terrain.LABEL_SPACING_PX, floors)
    held = peaks.min_zooms(coords, scores, terrain.LABEL_SPACING_PX, floors, hold=True)
    assert loose[1] > loose[3]
    assert held[1] < held[2] and held[1] < held[3]
    assert held[1] <= 4.0


@pytest.fixture(scope="module")
def atlas(tmp_path_factory):
    id_file = tmp_path_factory.mktemp("ids") / "feature_ids.csv"
    shutil.copy(ID_FILE, id_file)
    before = id_file.read_bytes()
    index = terrain.build(REGION, id_file=id_file)
    return index, id_file.read_bytes() == before


@needs_data
def test_atlas_ids_already_committed(atlas):
    assert atlas[1], "Atlas build added IDs: run `python -m pipeline.features.terrain atlas` and commit feature_ids.csv"


@needs_data
def test_atlas_terrain(atlas):
    index, _ = atlas
    by_name = {f["name"]: f for f in index["features"]}
    ids = [f["id"] for f in index["features"]]
    assert len(ids) == len(set(ids))

    # Natural Earth outlines: accents survive the read (UTF-8), the whole outline gives the area.
    tademait = by_name["Tademaït"]
    assert tademait["outline"] and tademait["type"] == "plateau"
    assert 70_000 < tademait["facts"]["mapped_area_km2"][0]["value"] < 100_000
    # Reviewed fixes (terrain_overrides.yaml).
    assert "PENÍNSULA IBÉRICA" not in by_name and "Hoggar Mountains" not in by_name
    assert by_name["Tassili n'Ajjer"]["type"] == "plateau"
    assert by_name["Jabal Nafusah"]["type"] == "plateau"
    assert not any("Tinrhert" in n for n in by_name if n != "Hamada de Tinrhert")  # merged, not twice
    assert "Fadnoun Plateau" in by_name
    # Mostly outside the map: Ténéré (9% inside) is left out, the Sahara (27%) is kept as background.
    assert "Ténéré desert" not in by_name and "Ténéré" not in by_name
    sahara = by_name["Sahara"]
    assert sahara["background"] and sahara["min_zoom"] is None
    assert by_name["Grand Erg Occidental"]["parent"] == sahara["id"]

    # Northern plains and plateaus are named points, never outlines (ADR 0008).
    for name in ("Rharb", "Mitidja", "Tadla", "Hautes Plaines", "Meseta Marocaine"):
        assert not by_name[name]["outline"], name
        assert by_name[name]["parent"] is None
    # Salt lakes: outlined where Natural Earth's playas layer has them. Chott ech Chergui is a lake on
    # Wikidata, so its type comes from the Natural Earth class. Unnamed playas are left out.
    for name in ("Chott el Djerid", "Chott el Fejej", "Shatt al Gharsah", "Chott Ech Chergui"):
        assert by_name[name]["outline"] and by_name[name]["type"] == "chott", name
        assert by_name[name]["outline_source"] == "ne_10m_playas", name
    assert by_name["Grand Erg Oriental"]["outline_source"] == "ne_10m_regions_polys"
    assert all(f["name"] and isinstance(f["name"], str) for f in index["features"])
    # Natural Earth's "Chott Melrhir" outline covers only the Merouane corner: dropped, with a note.
    for name in ("Chott Melrhir", "Chott Merouane", "Chott el Guettar", "Chott Tigri"):
        assert not by_name[name]["outline"] and by_name[name]["outline_source"] is None, name
    assert "Chott Merouane" in by_name["Chott Melrhir"]["note"]
    assert "salt flat" in by_name["Chott Merouane"]["note"]
    assert "Maghreb" in by_name["Chott el Djerid"]["note"]  # the local word explained (local_words.yaml)
    assert "zh" not in by_name["Chott el Fejej"]["names"]  # Natural Earth gives it Djerid's name
    # Below sea level is a fact, not a missing value.
    assert by_name["Chott Melrhir"]["facts"]["elevation_m"][0]["value"] == -35
    # No mountain range comes from here: GMBA is the only mountain source (ADR 0003).
    assert {f["type"] for f in index["features"]} <= set(terrain.NE_CLASSES.values()) | {
        t for _, t in terrain.TYPE_ORDER}

    # A famous feature is labelled early (the spacing bug that held Chott el Djerid back to zoom 7).
    assert by_name["Chott el Djerid"]["min_zoom"] <= 4.0
    geo = index["_geojson"]["features"]
    assert {g["properties"]["id"] for g in geo} == {f["id"] for f in index["features"] if f["outline"]}


def _feature(**facts):
    return {"name": "X", "facts": {k: [{"value": v, "source": "wikidata", "note": "stated"} for v in vs]
                                   for k, vs in facts.items()}}


def test_hide_fact_leaves_out_only_the_named_values():
    f = _feature(area_km2=[879, 140000], elevation_m=[100])
    terrain.hide_facts(f, {"hide": {"area_km2": [879]}})
    assert [x["value"] for x in f["facts"]["area_km2"]] == [140000] and f["facts"]["elevation_m"]
    terrain.hide_facts(f, {"hide": {"area_km2": [140000]}})
    assert "area_km2" not in f["facts"]


def test_hide_fact_stops_on_a_value_no_longer_stated():
    with pytest.raises(ValueError, match="no longer"):
        terrain.hide_facts(_feature(area_km2=[880]), {"hide": {"area_km2": [879]}})


def test_hide_fact_never_hides_the_mapped_area():
    with pytest.raises(ValueError, match="computed"):
        terrain.hide_facts(_feature(mapped_area_km2=[5]), {"hide": {"mapped_area_km2": [5]}})


def test_two_entries_for_one_feature_stop_the_build(tmp_path):
    p = tmp_path / "o.yaml"
    p.write_text("hide_fact:\n  - {wikidata: Q1, hide: {area_km2: [1]}}\n  - {wikidata: Q1, hide: {area_km2: [2]}}\n",
                 encoding="utf-8")
    with pytest.raises(ValueError, match="two `hide_fact` entries"):
        terrain.read_overrides(p)


def test_salt_pan_is_a_chott():
    # Salinas Grandes (Argentina): Wikidata classes it only as a salt pan (ADR 0012, stage 7).
    assert terrain.wikidata_type({"instance_of": ["Q935277"]}) == "chott"
    assert terrain.wikidata_type({"instance_of": ["Q935277", "Q40080"]}) == "chott"  # salt pan + beach


def _with_add(tmp_path, *entries):
    """terrain_overrides.yaml with `add` entries appended."""
    path = tmp_path / "terrain_overrides.yaml"
    lines = [f"  - {{wikidata: {q}, region: {r}, why: test}}" for q, r in entries]
    text = terrain.OVERRIDES.read_text(encoding="utf-8")
    path.write_text(text + ("\n" if "\nadd:" in text else "\nadd:\n") + "\n".join(lines) + "\n", encoding="utf-8")
    return path


@needs_data
def test_an_added_item_missing_from_the_snapshot_stops_the_build(tmp_path):
    with pytest.raises(ValueError, match="lacks"):
        terrain.build(REGION, id_file=tmp_path / "ids.csv", overrides_file=_with_add(tmp_path, ("Q99999999", "atlas")))


@needs_data
def test_an_added_item_not_drawn_stops_the_build(tmp_path):
    # The Hoggar is in the Atlas snapshot but dropped (a mountain range): adding it cannot draw it.
    shutil.copy(ID_FILE, tmp_path / "ids.csv")
    with pytest.raises(ValueError, match="not drawn"):
        terrain.build(REGION, id_file=tmp_path / "ids.csv", overrides_file=_with_add(tmp_path, ("Q26399", "atlas")))


@needs_data
def test_an_item_added_to_another_map_is_ignored(tmp_path, atlas):
    shutil.copy(ID_FILE, tmp_path / "ids.csv")
    index = terrain.build(REGION, id_file=tmp_path / "ids.csv",
                          overrides_file=_with_add(tmp_path, ("Q99999999", "south_america")))
    assert [f["id"] for f in index["features"]] == [f["id"] for f in atlas[0]["features"]]


def test_local_words_match_whole_words_without_accents():
    words = terrain.read_local_words()
    assert any("Kavir" in n for n in terrain.local_word_notes("Kavīr-e Namak-e Sīrjān", words))
    assert len(terrain.local_word_notes("Kavīr-e Namak-e Sīrjān", words)) == 2  # kavir and namak
    assert any("Spanish" in n for n in terrain.local_word_notes("Salar de Uyuni", words))
    assert terrain.local_word_notes("Pantanal", words) == []  # "pan" only as a word of its own
    assert terrain.local_word_notes("Nuristan", words) == []
