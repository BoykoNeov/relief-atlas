"""Mountain ranges from Natural Earth's region outlines, for land GMBA does not cover (Antarctica, ADR 0016).

GMBA v2 has no Antarctica. On that map only, the ranges are Natural Earth's `Range/mtn` polygons of its
regions layer (owner's choice, 2026-10-15): about fifteen coarse outlines, one level of sub-ranges at most,
read as GMBA's are by gmba.py, which writes them with the region's GMBA ranges (the sub-Antarctic islands).
Natural Earth's outlines are not GMBA's: a parent is not the union of its children (the Transantarctic
Mountains hold five named sub-ranges and much more), so the drill-down shows the named parts only.

  - A polygon is read when at least MIN_INSIDE of its area lies on the region's focus land.
  - Polygons of one Wikidata item are one range: Natural Earth cuts the Transantarctic and the Queen Maud
    Mountains at the 180th meridian (the Transantarctic pieces share one NE_ID, the Queen Maud pieces
    have two, both kept as the range's source IDs).
  - A range with at least CHILD_INSIDE of its area inside a larger one is its sub-range, cut to it (the
    Admiralty Mountains reach 6% beyond the Transantarctic Mountains' outline), so a peak there counts in
    both. Deeper nesting, or siblings that overlap by more than OVERLAP_KM2, stops the build.

Its English name is NAME_EN ("Queen Maud Mountains"; NAME spells one piece "Queen Maude").
"""

from __future__ import annotations

from dataclasses import dataclass, field

import geopandas as gpd
import shapely

from pipeline.config import read_in_bbox
from pipeline.features.peaks import manifest, raw_file

LANGS = ["en", "fr", "de", "es", "pt", "ru", "zh", "ar"]
MIN_INSIDE = 0.5
CHILD_INSIDE = 0.9
OVERLAP_KM2 = 1.0


@dataclass
class Range:
    ne_ids: list[int]
    name: str
    names: dict[str, str]
    wikidata: str | None
    geometry: object                      # EPSG:4326, cut to its parent for a sub-range
    area_km2: float = 0.0
    parent: int | None = None             # index of the parent in the list `read` returns
    children: list[int] = field(default_factory=list)

    @property
    def key(self) -> int:
        """gmba.py's key for this range beside GMBA's IDs: minus its first NE_ID (never a GMBA ID)."""
        return -self.ne_ids[0]


def text(v) -> str | None:
    return v.strip() if isinstance(v, str) and v.strip() else None


def read_polygons(region: dict):
    """Natural Earth's `Range/mtn` polygons in the region's bbox, on its focus land or not."""
    src = manifest()[region["ne_ranges"]["source"]]
    z = raw_file(src)
    ne = read_in_bbox(z.with_suffix("") / (z.stem + ".shp"), region["bbox"], encoding="utf-8")
    return ne[ne["FEATURECLA"] == "Range/mtn"].reset_index(drop=True)


def linked_qids(region: dict) -> set[str]:
    """The Wikidata items of every `Range/mtn` polygon in the region's bbox: those `read` keeps, and some
    more (for the ranges' Wikidata snapshot, which can hold more than the map needs)."""
    return {q for q in read_polygons(region)["WIKIDATAID"].map(text) if q}


def read(region: dict, land, equal_area: str) -> list[Range]:
    """The region's Natural Earth ranges (`ne_ranges` in regions.yaml), tops first, on `land` (the focus)."""
    ne = read_polygons(region)
    ne["geometry"] = [shapely.make_valid(g) for g in ne.geometry]
    ea = ne.geometry.to_crs(equal_area).area
    on = gpd.GeoSeries(ne.geometry.intersection(land), crs=ne.crs).to_crs(equal_area).area
    ne = ne[(on / ea) >= MIN_INSIDE]

    ranges = []
    key = ne["WIKIDATAID"].map(text).fillna(ne["NE_ID"].astype(str))
    for _, part in ne.groupby(key, sort=False):
        part = part.sort_values("NE_ID")
        first = part.iloc[0]
        names = {lang: n for lang in LANGS if (n := text(first.get(f"NAME_{lang.upper()}")))}
        ranges.append(Range(
            ne_ids=sorted({int(i) for i in part["NE_ID"]}),
            name=text(first["NAME_EN"]) or text(first["NAME"]),
            names=names,
            wikidata=text(first["WIKIDATAID"]),
            geometry=shapely.union_all(part.geometry.values),
        ))

    def area(g) -> float:
        return float(gpd.GeoSeries([g], crs="EPSG:4326").to_crs(equal_area).area.iloc[0]) / 1e6

    for r in ranges:
        r.area_km2 = area(r.geometry)
    for i, r in enumerate(ranges):
        holders = [j for j, o in enumerate(ranges) if j != i and o.area_km2 > r.area_km2
                   and area(shapely.intersection(r.geometry, o.geometry)) >= CHILD_INSIDE * r.area_km2]
        if holders:
            r.parent = min(holders, key=lambda j: ranges[j].area_km2)
    for i, r in enumerate(ranges):
        if r.parent is not None:
            if ranges[r.parent].parent is not None:
                raise ValueError(f"Natural Earth range {r.name} is nested two levels deep; only one is supported")
            r.geometry = shapely.make_valid(shapely.intersection(r.geometry, ranges[r.parent].geometry))
            r.area_km2 = area(r.geometry)
            ranges[r.parent].children.append(i)

    groups = [[i for i, r in enumerate(ranges) if r.parent is None]] + [r.children for r in ranges if r.children]
    for g in groups:
        for a in g:
            for b in g:
                if a < b and (km2 := area(shapely.intersection(ranges[a].geometry, ranges[b].geometry))) > OVERLAP_KM2:
                    raise ValueError(f"Natural Earth ranges {ranges[a].name} and {ranges[b].name} overlap by {km2:.0f} km²")
    return ranges
