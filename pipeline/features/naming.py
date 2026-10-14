"""The naming policy of docs/naming.md, where the pipeline writes a feature's countries.

Crimea (owner's choice, 2026-09-29: "Crimea is Crimea"). The panel's "Countries" line says
"Crimea", not Russia or Ukraine, where the sources name either country only because of the part of
the feature that lies in Crimea. A feature that also lies in that country outside Crimea keeps it
(the Pontic-Caspian steppe keeps Russia and Ukraine). Nothing is added to a list that names neither.

Crimea's land is Natural Earth's provinces Crimea (UA-43) and Sevastopol (UA-40), which its
countries layer files under Russia. Used by gmba.py, rivers.py and terrain.py; peaks carry no
countries.

Claimed land (owner's choice, 2026-10-01, ADR 0012): a feature keeps the English name and the countries
its sources give, and the panel notes the other side's claim and name (`claims`): the Falklands, South
Georgia and the South Sandwich Islands, which Argentina claims, and Guyana west of the Essequibo River,
which Venezuela claims. The claimed land is Natural Earth's disputed-areas layer. The same rule on the
North America map (owner's choice, 2026-10-07, ADR 0014): southern Belize, which Guatemala claims, and
Navassa Island, which Haiti claims.

Other names (same choice, ADR 0014): a feature keeps the name most sources give, and the panel notes the
name a government uses instead (`NAME_NOTES`, by Wikidata item): Denali, which the United States
government calls Mount McKinley, and the Gulf of Mexico, which it calls the Gulf of America. A peak
carries the note itself (peaks.py), a river the note of the water it flows into (rivers.py).
"""

from __future__ import annotations

from functools import lru_cache

import pyogrio
import shapely
from pyproj import Geod

from pipeline.features.peaks import manifest, raw_file

CRIMEA = "Crimea"
CRIMEA_ISO = ("UA-43", "UA-40")
# How the sources write the two countries: GMBA by ISO 3166 alpha-3 code, Wikidata by English label.
NAMED = {"RUS": "Russia", "UKR": "Ukraine", "Russia": "Russia", "Ukraine": "Ukraine"}
# A feature counts as lying in a country outside Crimea when more than a sliver of it does: this much
# of an outline or a line, or, for a point, the point itself. The sources' coasts and borders differ,
# so a slight overlap at the Isthmus of Perekop or the Kerch Strait does not count. Absolute, not a
# share: GMBA's Europe group has only 0.8% of its area in Russia (Kola, 6,400 km²), and keeps Russia.
MIN_KM2 = 10
MIN_KM = 1
GEOD = Geod(ellps="WGS84")


def _admin(path_key: str, where: str | None, columns: list[str]):
    z = raw_file(manifest()[path_key])
    return pyogrio.read_dataframe(z.with_suffix("") / (z.stem + ".shp"), columns=columns, where=where)


@lru_cache(maxsize=1)
def crimea():
    p = _admin("ne_10m_admin_1", f"iso_3166_2 IN {CRIMEA_ISO!r}", ["iso_3166_2"])
    if sorted(p["iso_3166_2"]) != sorted(CRIMEA_ISO):
        raise ValueError(f"Natural Earth provinces {CRIMEA_ISO} not found (got {sorted(p['iso_3166_2'])})")
    land = shapely.union_all(shapely.make_valid(p.geometry.values))
    shapely.prepare(land)
    return land


@lru_cache(maxsize=1)
def outside_crimea() -> dict:
    """Russia's and Ukraine's land less Crimea, by country name."""
    c = _admin("ne_10m_admin_0_countries", "ADMIN IN ('Russia', 'Ukraine')", ["ADMIN"])
    out = {}
    for name, geom in zip(c["ADMIN"], c.geometry.values):
        out[name] = shapely.difference(shapely.make_valid(geom), crimea())
        shapely.prepare(out[name])
    return out


# Natural Earth's disputed areas (BRK_NAME) with a rule in docs/naming.md, and the panel's note for a
# feature lying in them.
CLAIMS = {
    "Falkland Is.": "Argentina claims the Falkland Islands and calls them the Islas Malvinas.",
    "S. Georgia": "Argentina claims South Georgia and the South Sandwich Islands (in Spanish, Islas Georgias "
                  "del Sur y Sandwich del Sur).",
    "S. Sandwich Is.": "Argentina claims South Georgia and the South Sandwich Islands (in Spanish, Islas "
                       "Georgias del Sur y Sandwich del Sur).",
    "West of Essequibo River": "Venezuela claims the part of Guyana west of the Essequibo River, which it "
                               "calls Guayana Esequiba.",
    # Natural Earth's area is Belize south of the Sibun River (to 17.44 N), the land Guatemala claims.
    "Belize": "Guatemala claims the part of Belize south of the Sibun River.",
    # The French name as Natural Earth's NAME_FR gives it for this area.
    "Navassa I.": "Haiti claims Navassa Island, which the United States holds (in French, île de la Navasse).",
    # Decided 2026-10-14 (ADR 0014, stage 7). No range, river or plain or plateau lies on these yet.
    "Guantanamo Bay USNB": "Guantánamo Bay is leased to the United States by Cuba; Cuba claims it back.",
    "Hans Island": "Canada and Denmark both claimed Hans Island; they agreed in 2022 to split it.",
    "Sapodilla Cayes": "The Sapodilla Cayes are Belize's; Guatemala and Honduras claim them.",
    # Natural Earth's NOTE_BRK names each bank's claimants.
    "Serranilla Bank": "Serranilla Bank is claimed by Colombia, Honduras, Nicaragua and the United States.",
    "Bajo Nuevo Bank (Petrel Is.)": "Bajo Nuevo Bank is claimed by Colombia, Jamaica, Nicaragua and the United "
                                    "States.",
}

# Wikidata items whose name a government uses differently, and the panel's note (docs/naming.md).
NAME_NOTES = {
    "Q130018": "Denali: the United States government has called it Mount McKinley since 2025.",
    "Q12630": "Gulf of Mexico: the United States government has called it the Gulf of America since 2025.",
}


def name_notes(qids) -> list[str]:
    """The notes on other names for these Wikidata items, in order, without repeats."""
    out = []
    for q in qids:
        if (note := NAME_NOTES.get(q)) and note not in out:
            out.append(note)
    return out


@lru_cache(maxsize=1)
def claimed() -> list[tuple]:
    """(land, note) for each disputed area in CLAIMS."""
    d = _admin("ne_10m_admin_0_disputed_areas", None, ["BRK_NAME"])
    missing = set(CLAIMS) - set(d["BRK_NAME"])
    if missing:
        raise ValueError(f"Natural Earth disputed areas {sorted(missing)} not found")
    out = []
    for name, geom in zip(d["BRK_NAME"], d.geometry.values):
        if name in CLAIMS:
            land = shapely.make_valid(geom)
            shapely.prepare(land)
            out.append((land, CLAIMS[name]))
    return out


def claims(geom) -> list[str]:
    """The notes on claimed land for a feature (EPSG:4326): one per claim more than a sliver of it lies in."""
    if geom is None:
        return []
    out = []
    for land, note in claimed():
        if shapely.intersects(land, geom) and lies_in(geom, land) and note not in out:
            out.append(note)
    return out


def lies_in(geom, land) -> bool:
    """More than a sliver of `geom` lies in `land` (both EPSG:4326)."""
    if geom.geom_type in ("Point", "MultiPoint"):
        return bool(shapely.intersects(land, geom))
    part = shapely.intersection(geom, land)
    if part.is_empty:
        return False
    if geom.geom_type in ("LineString", "MultiLineString"):
        return GEOD.geometry_length(part) / 1000 > MIN_KM
    return abs(GEOD.geometry_area_perimeter(part)[0]) / 1e6 > MIN_KM2


def countries(listed: list[str], geom) -> list[str]:
    """`listed` (a feature's countries, as its source writes them) with Russia and Ukraine replaced by
    "Crimea" where they are named only because of the part of `geom` (EPSG:4326) in Crimea."""
    if geom is None or not any(c in NAMED for c in listed) or not shapely.intersects(crimea(), geom):
        return listed
    out = []
    for c in listed:
        if c in NAMED and not lies_in(geom, outside_crimea()[NAMED[c]]):
            c = CRIMEA
        if c not in out:
            out.append(c)
    return out
