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

Historical states (owner's choice, 2026-10-18; ADR 0010, ADR 0011): Wikidata gives some rivers and plains
a country that no longer exists (the Soviet Union, the Russian Empire) beside today's. The Countries line
names today's countries only, so the labels in `HISTORICAL`, a reviewed list, are left out (`countries`).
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

# Antarctica (owner's choice, 2026-10-15, ADR 0016): a feature south of 60 S, the Antarctic Treaty's limit,
# has the country "Antarctica", and the panel notes which countries claim the land it lies in, or that none
# does (Marie Byrd Land, between the Chilean and New Zealand claims), and that the Treaty sets claims aside.
# The claims are Natural Earth's official ones (its historic German and unofficial Brazilian claims are left
# out), named by its sov_a3 code. The sub-Antarctic islands north of 60 S are not claims: they belong to
# France, Australia, Norway and South Africa, as their sources say.
TREATY_LAT = -60.0
CLAIMANTS = {"ARG": "Argentina", "AU1": "Australia", "CHL": "Chile", "FR1": "France", "GB1": "the United Kingdom",
             "NOR": "Norway", "NZ1": "New Zealand"}
TREATY_NOTE = ("The Antarctic Treaty (1959) sets territorial claims aside: it neither recognises nor rejects "
               "them, and no new claim may be made.")
# GMBA records without a CountryISO, and the country their land belongs to: the Prince Edward Islands
# (Marion Island and Prince Edward Island), South Africa's (Natural Earth's countries layer).
GMBA_COUNTRIES = {14278: ["ZAF"], 18953: ["ZAF"], 18954: ["ZAF"]}


@lru_cache(maxsize=1)
def antarctic_claims_land() -> tuple[list[tuple], object]:
    """([(land, claimant)], the land south of TREATY_LAT that no official claim covers)."""
    c = _admin("ne_10m_antarctic_claims", None, ["sov_a3", "type"])
    c = c[c["type"] == "Official"]
    if missing := set(CLAIMANTS) - set(c["sov_a3"]):
        raise ValueError(f"Natural Earth Antarctic claims {sorted(missing)} not found")
    out = []
    for code, geom in zip(c["sov_a3"], c.geometry.values):
        land = shapely.make_valid(geom)
        shapely.prepare(land)
        out.append((land, CLAIMANTS[code]))
    unclaimed = shapely.difference(shapely.box(-180, -90, 180, TREATY_LAT), shapely.union_all([g for g, _ in out]))
    shapely.prepare(unclaimed)
    return out, unclaimed


def in_antarctica(geom) -> bool:
    """More than a sliver of `geom` (EPSG:4326) lies south of TREATY_LAT."""
    return geom is not None and geom.bounds[1] < TREATY_LAT and lies_in(geom, shapely.box(-180, -90, 180, TREATY_LAT))


def antarctic_countries(geom) -> list[str]:
    return ["Antarctica"] if in_antarctica(geom) else []


def and_list(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def antarctic_claims(geom) -> list[str]:
    """The panel's note on claims for a feature south of TREATY_LAT, else none."""
    if not in_antarctica(geom):
        return []
    claims, unclaimed = antarctic_claims_land()
    by = []
    for land, name in claims:
        if shapely.intersects(land, geom) and lies_in(geom, land) and name not in by:
            by.append(name)
    by.sort(key=lambda n: n.removeprefix("the "))
    free = shapely.intersects(unclaimed, geom) and lies_in(geom, unclaimed)
    if by and free:
        note = f"Claimed in part by {and_list(by)}; the rest lies in Marie Byrd Land, which no country claims."
    elif by:
        note = f"Claimed by {and_list(by)}."
    else:
        note = "No country claims this part of Antarctica (Marie Byrd Land)."
    return [f"{note[0].upper()}{note[1:]} {TREATY_NOTE}"]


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


# Wikidata's labels of historical states found in the Countries line, reviewed one by one (2026-10-18):
# Asia's Upper Angara, Ryn Desert, Golan Heights and Ustyurt Plateau, Europe's Sal, Cheptsa, Sviyaga,
# Istra, Pshish and Lubusz Land. A label not listed here is kept.
HISTORICAL = frozenset({
    "Soviet Union", "Russian Empire", "French Mandate for Syria and the Lebanon",
    "Lands of the Bohemian Crown", "Kingdom of Poland",
})


def countries(listed: list[str], geom) -> list[str]:
    """`listed` (a feature's countries, as its source writes them) without the historical states in
    HISTORICAL, and with Russia and Ukraine replaced by "Crimea" where they are named only because of
    the part of `geom` (EPSG:4326) in Crimea."""
    listed = [c for c in listed if c not in HISTORICAL]
    if geom is None or not any(c in NAMED for c in listed) or not shapely.intersects(crimea(), geom):
        return listed
    out = []
    for c in listed:
        if c in NAMED and not lies_in(geom, outside_crimea()[NAMED[c]]):
            c = CRIMEA
        if c not in out:
            out.append(c)
    return out
