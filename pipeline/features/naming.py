"""The naming policy of docs/naming.md, where the pipeline writes a feature's countries.

Crimea (owner's choice, 2026-09-29: "Crimea is Crimea"). The panel's "Countries" line says
"Crimea", not Russia or Ukraine, where the sources name either country only because of the part of
the feature that lies in Crimea. A feature that also lies in that country outside Crimea keeps it
(the Pontic-Caspian steppe keeps Russia and Ukraine). Nothing is added to a list that names neither.

Crimea's land is Natural Earth's provinces Crimea (UA-43) and Sevastopol (UA-40), which its
countries layer files under Russia. Used by gmba.py, rivers.py and terrain.py; peaks carry no
countries.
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


def _admin(path_key: str, where: str, columns: list[str]):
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
