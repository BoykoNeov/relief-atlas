"""Australia's rivers on the Oceania map (ADR 0015, stage 4): Natural Earth's Australia supplement read and
checked row by row (relinks, cuts, drops), a supplement row keyed apart from the main file's row whose ID it
reuses, and the rivers traced from HydroRIVERS. Checked on the built outputs by source ID (no feature IDs
asserted); the checks against built files skip when the map is not built."""

from __future__ import annotations

import json

import geopandas as gpd
import pandas as pd
import pytest
import shapely
import yaml

from pipeline.config import OUT, load_region
from pipeline.features import rivers

RIVERS_OUT = OUT / "oceania" / "rivers.json"
OCEANIA = load_region("oceania")
# The traced rivers of this stage: Wikidata rivers with articles in 10 or more Wikipedias whose mouth is on
# Australia's land and that no Natural Earth line draws (the owner's cut-off, 2026-10-17).
TRACED = {"Q1041876", "Q130517", "Q1326299", "Q1356950", "Q1500022", "Q1533714", "Q1588812", "Q1628207",
          "Q1639548", "Q1742080", "Q1861761", "Q1946840", "Q2428732", "Q2496032", "Q251224", "Q267165",
          "Q319332", "Q3569244", "Q4116195", "Q527474", "Q571223", "Q603258", "Q612296", "Q620524",
          "Q648392", "Q809667", "Q908974", "Q971114"}


@pytest.fixture(scope="module")
def built():
    if not RIVERS_OUT.exists():
        pytest.skip("Oceania rivers not built")
    with RIVERS_OUT.open(encoding="utf-8") as f:
        index = json.load(f)
    with RIVERS_OUT.with_suffix(".geojson").open(encoding="utf-8") as f:
        geo = {ft["properties"]["id"]: shapely.geometry.shape(ft["geometry"]) for ft in json.load(f)["features"]}
    by = {r["source_ids"]["wikidata"] or r["name"]: r for r in index["rivers"]}
    return index, by, geo


def ne_ids(index) -> set[int]:
    return {n for r in index["rivers"] for n in r["source_ids"].get("ne", [])}


def test_the_region_reads_the_supplement():
    assert rivers.natural_earth_ids(OCEANIA["rivers"]) == ["ne_10m_rivers", "ne_10m_rivers_australia"]


def test_a_named_row_reusing_an_earlier_files_id_is_keyed_apart(tmp_path, monkeypatch):
    """The Australia supplement's South Esk row has the main file's South Esk ID: it is numbered ID x 1000 + 1,
    while an unnamed, unlinked row with an earlier file's ID is still left out (North America's)."""
    def write(name, rows, geoms):
        path = tmp_path / f"{name}.shp"
        gpd.GeoDataFrame(pd.DataFrame(rows), geometry=geoms, crs="EPSG:4326").to_file(path)
        return {"path": path}
    cols = lambda n, names, q: {"ne_id": n, "name": names, "wikidataid": q, "featurecla": ["River"] * len(n),
                                "scalerank": [10] * len(n), "min_zoom": [6.0] * len(n), "rivernum": list(range(len(n))),
                                **{f"name_{lang}": [None] * len(n) for lang in rivers.LANGS}}
    line = lambda y: shapely.LineString([(0, y), (1, y)])
    main = write("main", cols([1, 2], ["A", None], ["Q1", None]), [line(0), line(1)])
    sup = write("sup", cols([1, 2, 3], ["A", None, "C"], ["Q1", None, None]), [line(2), line(3), line(4)])
    monkeypatch.setattr(rivers, "ne_path", lambda s: s["path"])
    none = {"wikidata": {}, "drop": {}, "split": {}, "drawn_as": {}}
    ne = rivers.read_natural_earth([main, sup], overrides=none)
    assert sorted(ne["ne_id"].astype("int64")) == [1, 2, 3, 1001]


def test_south_esk_rows(built):
    index, by, _ = built
    south_esk = by["Q1632022"]["source_ids"]["ne"]
    assert 1746287225 in south_esk and 1746287225001 in south_esk and 1746287227 in south_esk
    assert 1746287225 in by["Q971590"]["source_ids"]["ne_pieces"]       # the Tamar piece of stage 2 stays


def test_relinks(built):
    _, by, _ = built
    ne = lambda q: set(by[q]["source_ids"]["ne"])
    assert 1746286531 in ne("Q1509393") and "Q113121" not in by          # "Buckley" through Camooweal: the Georgina
    assert 1746286575 in ne("Q1234964")                                  # "Finke" west row: the Palmer (NT)
    assert {1746286745, 1746286747} <= ne("Q14935849")                   # "May" above the Lennard's mouth
    assert {1746286949, 1746286963} <= ne("Q1012142") and "Q1151415" not in by   # "Florentine": the Gordon
    assert {1746287007, 1746287009} <= ne("Q5585742")                    # "Frankland": Gordon River (WA)
    assert 1746286903 in ne("Q1917246")                                  # "Gwydir" below Moree: the Mehi
    assert 1746286939 in ne("Q14934759")                                 # "Balonne Minor": the Balonne
    assert 1746287167 in ne("Q1260895") and {1746287075, 1746287077} <= ne("Q1515732")   # Liverpool, Mann
    assert 1746287243 in ne("Q21916657")                                 # "Brisbane" upper row: Cooyar Creek
    assert 1746286867 in ne("Q1921764") and 1746286811 in ne("Q1509122") and 1746286653 in ne("Q2069392")
    assert {1746286917, 1746286919, 1746286925} <= ne("Q21893208")       # East Alligator, unlinked before
    assert {1746287081, 1746287083, 1746287169, 1746287171} <= ne("Q21885759")   # South Alligator


def test_cuts(built):
    _, by, _ = built
    pieces = lambda q: set(by[q]["source_ids"].get("ne_pieces", []))
    assert 1746286663 in pieces("Q2637372")     # the Alberga off the Macumba
    assert 1746286779 in pieces("Q803894")      # the Baines off the West Baines
    assert 1746286959 in pieces("Q1325609")     # the Eldon off the King (Tasmania)
    assert 1746287123 in pieces("Q1477913")     # the Suttor off the Belyando
    assert 1746286589 in pieces("Q2069392")     # the Pentecost off the Chamberlain
    # The stage-2 piece of the Roper above Mataranka is Roper Creek; the Waterhouse is the supplement's row.
    assert 1159126777 in pieces("Q137793511") and 1746286595 in set(by["Q2552558"]["source_ids"]["ne"])


def test_murrumbidgee_takes_the_lachlans_lower_line(built):
    _, by, geo = built
    mur, lach = by["Q475597"], by["Q1321316"]
    assert 1159121149 in mur["source_ids"]["ne_pieces"] and lach["parent"] == mur["id"]
    assert mur["parent"] == by["Q183078"]["id"]
    # Its line now reaches Wikidata's Murrumbidgee mouth point, on the Murray.
    assert rivers.distance_km(geo[mur["id"]], (143.219444444, -34.728611111)) < 3
    assert "Q475597" not in TRACED


def test_drops(built):
    index, _, _ = built
    ids = ne_ids(index)
    assert not ids & {1746286945, 1746286953}   # McPartlan Pass Canal
    assert 1746286651 not in ids                # the Bynoe, an arm of the Flinders delta
    assert 1746286559 not in ids                # the Great Darling Anabranch, held for the owner
    assert 1746287085 not in ids                # a lake centreline across the Gippsland Lakes
    # Cooper Creek's side channels; the chain along HydroRIVERS' path kept.
    assert not ids & {1746286675, 1746286697, 1746286691, 1746286693, 1746286683, 1746286681, 1746286685,
                      1746286687, 1746286689, 1746286709}
    assert {1746286679, 1746286699, 1746286701, 1746286703, 1746286707, 1746286711} <= ids


def test_herbert_length_hidden(built):
    _, by, _ = built
    h = by["Q1608979"]
    assert [x["source"] for x in h["facts"]["length_km"]] == ["computed"] and "15.8 km" in h["note"]


def test_traced_rivers(built):
    index, by, geo = built
    hydro = [r for r in index["rivers"] if r["geometry_source"] == "hydrorivers"]
    assert TRACED <= {r["source_ids"]["wikidata"] for r in hydro}
    # Every traced river in Australia is one of this stage's (other traces are New Zealand's, New Guinea's...).
    assert {r["source_ids"]["wikidata"] for r in hydro if "Australia" in r["countries"]} <= TRACED
    assert by["Q267165"]["parent"] == by["Q1041876"]["id"]      # the Queanbeyan into the Molonglo
    assert by["Q1041876"]["parent"] == by["Q475597"]["id"]      # the Molonglo into the Murrumbidgee
    # The Ovens up its own valley (Wikidata's source point drains to the Kiewa), past Bright.
    assert rivers.distance_km(geo[by["Q1861761"]["id"]], (146.96, -36.73)) < 3
    # No traced river runs along another drawn line for more than 10 km (confluences aside).
    lines = gpd.GeoSeries(list(geo.values()), index=list(geo), crs=4326).to_crs(3577)
    names = {r["id"]: r["source_ids"]["wikidata"] for r in index["rivers"]}
    for q in TRACED:
        i = by[q]["id"]
        others = lines.drop(i)
        near = others[others.distance(lines[i]) < 2500]
        for j, g in near.items():
            beside = lines[i].intersection(g.buffer(2500)).length / 1000
            assert beside < 10, f"{q} runs {beside:.0f} km beside {names[j]}"


def test_gapfill_section():
    with rivers.GAPFILL.open(encoding="utf-8") as f:
        text = f.read()
    assert "# Oceania, Australia (ADR 0015, stage 4)" in text
    entries = {e["wikidata"]: e for e in yaml.safe_load(text)["rivers"] if e["wikidata"] in TRACED}
    assert set(entries) == TRACED and all(e.get("checked") and e.get("checked_by") for e in entries.values())
