"""Map display hints for mountain outlines: a fill colour and a label point per range.

The app colours one level at a time (the sub-ranges of the range being explored), so only
siblings are ever on the map together. Colours are chosen per sibling group so that touching
siblings never share a colour or get a hard-to-tell-apart pair. A range keeps its colour
wherever it is shown.

Palette: the categorical hues of the dataviz reference palette, minus its green (it vanishes
against forest on the basemap). Unnamed GMBA filler polygons get a neutral grey and no label.
"""

from __future__ import annotations

import geopandas as gpd
import shapely
from shapely.ops import polylabel

PALETTE = [
    "#2a78d6",  # blue
    "#eb6834",  # orange
    "#1baf7a",  # aqua
    "#eda100",  # yellow
    "#e87ba4",  # magenta
    "#4a3aa7",  # violet
    "#e34948",  # red
]
# Pairs too alike to put side by side (orange/yellow, orange/red, magenta/red).
CONFUSABLE = {frozenset(p) for p in [("#eb6834", "#eda100"), ("#eb6834", "#e34948"), ("#e87ba4", "#e34948")]}
UNNAMED = "#9a9a94"
TOUCH_DEG = 0.01  # outlines closer than this (about 1 km) count as touching
MERCATOR = "EPSG:3857"  # the map's projection, so label points sit inside what is drawn
LABEL_TOLERANCE_M = 500


def sibling_colours(groups: list[list[int]], geoms: dict[int, object], unnamed: set[int]) -> dict[int, str]:
    """Colour each group of siblings (given largest first) so touching siblings differ.

    Among the allowed colours, the one used least so far in the group wins (ties go to palette
    order), which spreads a group across the palette instead of reusing the first few colours.
    """
    colours: dict[int, str] = {}
    for group in groups:
        used: dict[str, int] = {c: 0 for c in PALETTE}
        for g in group:
            if g in unnamed:
                colours[g] = UNNAMED
                continue
            near = {colours[o] for o in group
                    if o in colours and o != g and shapely.dwithin(geoms[g], geoms[o], TOUCH_DEG)}
            strict = [c for c in PALETTE if c not in near and not any(frozenset((c, n)) in CONFUSABLE for n in near)]
            loose = [c for c in PALETTE if c not in near]
            options = strict or loose or PALETTE
            colours[g] = min(options, key=lambda c: (used[c], PALETTE.index(c)))
            used[colours[g]] += 1
    return colours


def label_point(geom) -> list[float]:
    """A point well inside the outline's largest part (lon, lat); the bbox centre can fall outside."""
    merc = gpd.GeoSeries([geom], crs="EPSG:4326").to_crs(MERCATOR).iloc[0]
    largest = max(shapely.get_parts(merc), key=lambda p: p.area)
    p = polylabel(largest, tolerance=LABEL_TOLERANCE_M)
    lon, lat = gpd.GeoSeries([p], crs=MERCATOR).to_crs("EPSG:4326").iloc[0].coords[0]
    return [round(lon, 5), round(lat, 5)]
