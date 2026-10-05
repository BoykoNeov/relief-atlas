"""South America's terrain review (ADR 0012): reviewed entries in terrain_overrides.yaml checked against
a build of the real data. Skips when the sources are not fetched or the GMBA step has not run."""

from __future__ import annotations

import shutil

import pytest

from pipeline.config import OUT, load_region
from pipeline.features import rivers, terrain
from pipeline.features.ids import ID_FILE
from pipeline.features.peaks import raw_file

SOURCES = rivers.manifest()
SOUTH_AMERICA = load_region("south_america")


def fetched(*sources: str) -> bool:
    return all(raw_file(SOURCES[s]).exists() for s in sources)


needs_terrain = pytest.mark.skipif(
    not fetched("ne_10m_regions_polys", "ne_10m_playas", "wikidata_terrain_south_america")
    or not (OUT / "south_america" / "mountains.json").exists(),
    reason="South America terrain sources not fetched or GMBA step not run",
)


@pytest.fixture(scope="module")
def index(tmp_path_factory):
    id_file = tmp_path_factory.mktemp("ids") / "feature_ids.csv"
    shutil.copy(ID_FILE, id_file)
    before = id_file.read_bytes()
    built = terrain.build(SOUTH_AMERICA, id_file=id_file)
    assert id_file.read_bytes() == before, (
        "South America build added IDs: run `python -m pipeline.features.terrain south_america` and commit "
        "feature_ids.csv")
    return built


@needs_terrain
def test_not_landforms_or_drawn_elsewhere_are_left_out(index):
    qids = {f["source_ids"]["wikidata"] for f in index["features"]}
    ne_ids = {f["source_ids"]["ne"] for f in index["features"]}
    # A mine's tailings, two towns, a village's article on a bot item, a tepui drawn as a peak.
    assert not qids & {"Q22470325", "Q1759733", "Q1489743", "Q21796012", "Q22033522"}
    # Natural Earth's "Grande Sertão Veredas National Park" ("Campos Sertão") outline.
    assert 1730072941 not in ne_ids
    names = {f["name"] for f in index["features"]}
    assert not names & {"Grande Sertão Veredas National Park", "Pampa Pabellón Tailling", "Sierra de Sol"}


@needs_terrain
def test_names_fixed(index):
    by_qid = {f["source_ids"]["wikidata"]: f for f in index["features"] if f["source_ids"]["wikidata"]}
    assert by_qid["Q1799654"]["name"] == "Salisbury Plain"
    assert by_qid["Q11328199"]["name"] == "Barlovento"
    assert by_qid["Q3306831"]["name"] == "Meseta del Lago Strobel"
    patagonica = by_qid["Q6011384"]
    assert patagonica["name"] == "Meseta Patagónica" and patagonica["range"]   # linked to GMBA's range


@needs_terrain
def test_reviewed_features_kept(index):
    by_qid = {f["source_ids"]["wikidata"]: f for f in index["features"] if f["source_ids"]["wikidata"]}
    # The South Sandwich Islands' plain and plateau, South Georgia's plateau: real, named landforms.
    assert {"Q4923421", "Q4959398", "Q6426025"} <= by_qid.keys()
    # The Salar de Uyuni is drawn once, from the playas layer (stage 1).
    assert by_qid["Q76122"]["outline_source"] == "ne_10m_playas" and by_qid["Q76122"]["type"] == "chott"
    # A drainage basin and the plain in it are different features.
    assert by_qid["Q244451"]["type"] == "basin" and not by_qid["Q10350372"]["outline"]


@needs_terrain
def test_planalto_central_split_from_the_brazilian_highlands(index):
    by_qid = {f["source_ids"]["wikidata"]: f for f in index["features"] if f["source_ids"]["wikidata"]}
    highlands, planalto = by_qid["Q118899"], by_qid["Q3906192"]
    # Each measured from its own outline, no longer the sum of both (4,931,018 km²).
    assert highlands["facts"]["mapped_area_km2"][0]["value"] == 3883556
    assert planalto["facts"]["mapped_area_km2"][0]["value"] == 1047462
    assert planalto["name"] == "Planalto Central" and planalto["type"] == "plateau"
    # The Highlands keep their ID; the outline cut off is filed anew (natural_earth_apart).
    assert highlands["id"] == "f297886" and planalto["id"] != highlands["id"]
    assert planalto["source_ids"]["ne"] == 1159104049 and highlands["source_ids"]["ne"] == 1159104225


@needs_terrain
def test_caatinga_is_scrubland(index):
    caatinga = next(f for f in index["features"] if f["source_ids"]["wikidata"] == "Q375816")
    assert caatinga["type"] == "scrubland" and caatinga["outline"]
    assert "semi-arid scrub" in caatinga["note"]


@needs_terrain
def test_wrong_stated_areas_hidden(index):
    by_qid = {f["source_ids"]["wikidata"]: f for f in index["features"] if f["source_ids"]["wikidata"]}
    coro, pantanal = by_qid["Q1244809"], by_qid["Q157603"]
    assert "area_km2" not in coro["facts"] and coro["facts"]["elevation_m"]
    assert "area_km2" not in pantanal["facts"]
    assert "not shown" in coro["note"] and "not shown" in pantanal["note"]


@needs_terrain
def test_held_regions_added_with_their_types(index):
    # Items of classes the snapshot does not query, added one by one (`add`; stage 7).
    by_qid = {f["source_ids"]["wikidata"]: f for f in index["features"] if f["source_ids"]["wikidata"]}
    expected = {"Q278512": "savanna", "Q1475482": "savanna", "Q1061324": "desert", "Q2310805": "plateau",
                "Q533861": "scrubland", "Q647777": "erg"}
    for q, kind in expected.items():
        assert by_qid[q]["type"] == kind and not by_qid[q]["outline"], q
    assert by_qid["Q647777"]["name"] == "Lençóis Maranhenses"
    assert "national park" in by_qid["Q647777"]["note"]
    # Areas of parts and of a World Heritage Site are hidden; the park's own area stays.
    assert [x["value"] for x in by_qid["Q647777"]["facts"]["area_km2"]] == [1566]
    assert "area_km2" not in by_qid["Q278512"]["facts"]


@needs_terrain
def test_items_without_an_english_label_named(index):
    by_qid = {f["source_ids"]["wikidata"]: f for f in index["features"] if f["source_ids"]["wikidata"]}
    names = {"Q10968168": "Meseta de Caparú", "Q6011358": "Meseta de Antioquia", "Q16606527": "Mesa de los Santos",
             "Q21803677": "Pampa Colorada", "Q117471952": "Gerais do Vieira", "Q119107529": "Llano de Chajnantor"}
    for q, name in names.items():
        assert by_qid[q]["name"] == name, q


@needs_terrain
def test_salt_flats_drawn_once(index):
    by_qid = {f["source_ids"]["wikidata"]: f for f in index["features"] if f["source_ids"]["wikidata"]}
    qids = [f["source_ids"]["wikidata"] for f in index["features"] if f["source_ids"]["wikidata"]]
    assert len(qids) == len(set(qids))
    # Wikidata's salt pans: Salinas Grandes of central Argentina, not Jujuy's of the same name.
    assert by_qid["Q1966071"]["type"] == "chott" and by_qid["Q1367981"]["type"] == "chott"
    # Natural Earth's unlinked outlines are linked to their items, not drawn again beside them.
    assert by_qid["Q2919456"]["outline"] and by_qid["Q2919456"]["source_ids"]["ne"] == 1159111113
    assert by_qid["Q22389150"]["outline"] and by_qid["Q22389150"]["source_ids"]["ne"] == 1159111717


@needs_terrain
def test_salt_flats_and_salt_lakes(index):
    # Salt flats are shown as such, with the local word explained; lakes that hold water are salt lakes.
    by_qid = {f["source_ids"]["wikidata"]: f for f in index["features"] if f["source_ids"]["wikidata"]}
    uyuni = by_qid["Q76122"]
    assert uyuni["type"] == "chott" and "salt flat" in uyuni["note"] and "Spanish" in uyuni["note"]
    assert by_qid["Q2599681"]["type"] == "salt_lake" and by_qid["Q3848305"]["type"] == "salt_lake"
