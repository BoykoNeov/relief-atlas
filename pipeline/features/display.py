"""Map display hints for mountain outlines: a fill colour, a label point and, for elongated
ranges, a label line per range.

The app colours one level at a time (the sub-ranges of the range being explored), so only
siblings are ever on the map together. Colours are chosen per sibling group so that touching
siblings never share a colour or get a hard-to-tell-apart pair. A range keeps its colour
wherever it is shown.

Palette: the categorical hues of the dataviz reference palette, minus its green (it vanishes
against forest on the basemap). Unnamed GMBA filler polygons get a neutral grey and no label.

Label lines (ADR 0013, stage 2): an elongated range's name runs along the middle of its outline,
curved as the range is. The middle line is the longest path through the outline's medial axis
(the Voronoi edges of points along its edge that lie inside it), smoothed. The app lays the name
along the middle of this line when it fits there at the current zoom, else at the label point.
"""

from __future__ import annotations

import heapq
import math

import geopandas as gpd
import numpy as np
import shapely
from shapely.ops import polylabel, substring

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
# Label lines. GMBA kinds that group separate pieces get none: a line would follow one piece only.
NO_LINE_KINDS = {"Archipelago", "(Sub)-Continent", "Support polygon - named"}
LINE_MIN_ELONGATION = 2.0  # line length squared over area: about 2 for an outline twice as long as wide
LINE_MIN_SHARE = 0.5  # the largest piece holds at least this share of the outline's area
LINE_MIN_INSIDE = 0.8  # share of the line inside the outline (smoothing cuts corners)
LINE_EDGE_POINTS = 4000  # most points along the edge for the medial axis
LINE_TRIM = 0.08  # share of the line cut off each end (and half the width), where it runs into corners
LINE_POINTS = 40  # about the most points a stored line keeps
LINE_SMOOTH = 2  # smoothing reach, in half widths of the outline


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


def label_line(geom) -> list[list[float]] | None:
    """The smoothed middle line of an elongated outline (lon, lat), or None for a compact one.

    None also when the outline's largest piece holds less than half its area, or when smoothing
    takes the line too far outside the outline.
    """
    merc = gpd.GeoSeries([geom], crs="EPSG:4326").to_crs(MERCATOR).iloc[0]
    parts = shapely.get_parts(merc)
    largest = max(parts, key=lambda p: p.area)
    if largest.area < LINE_MIN_SHARE * merc.area:
        return None
    found = medial_line(largest)
    if found is None:
        return None
    raw, closed = found
    # Valleys and plateaus enclosed by a range count as inside it: a name may cross them.
    body = shapely.Polygon(closed.exterior)
    line = smooth_line(raw, body.area / body.length)
    if line.length ** 2 / body.area < LINE_MIN_ELONGATION:
        return None
    if (not body.contains(line.interpolate(0.5, normalized=True))
            or line.intersection(body).length < LINE_MIN_INSIDE * line.length):
        return None
    lonlat = gpd.GeoSeries([line], crs=MERCATOR).to_crs("EPSG:4326").iloc[0]
    return unwrap([[round(x, 4), round(y, 4)] for x, y in lonlat.coords])


def medial_line(poly):
    """Longest path through the medial axis of a polygon (projected metres), and the closed and
    simplified outline it was found in; None if there is none.

    The outline is first closed by about half its width (filling inlets and fjords) and simplified,
    so side branches into every bay do not pull the path off the range's spine.
    """
    d = poly.area / poly.length  # about half the width of a long strip (less for a ragged edge)
    closed = largest_part(poly.buffer(d, 4).buffer(-d, 4))
    poly = closed and largest_part(closed.simplify(d / 4))
    if poly is None:
        return None
    d = poly.area / poly.length
    ring = shapely.segmentize(poly.exterior, max(d / 2, poly.exterior.length / LINE_EDGE_POINTS))
    edges = shapely.get_parts(shapely.voronoi_polygons(shapely.MultiPoint(ring.coords), only_edges=True))
    edges = edges[shapely.contains(poly, edges)]
    graph: dict[tuple, list[tuple]] = {}
    for e in edges:
        a, b = e.coords[0], e.coords[-1]
        w = e.length
        graph.setdefault(a, []).append((b, w))
        graph.setdefault(b, []).append((a, w))
    if not graph:
        return None
    # Edges cut where the outline narrows leave small separate pieces; start in the largest one.
    start = max(connected(graph), key=len)[0]
    a, _ = farthest(graph, start)
    b, prev = farthest(graph, a)
    path = [b]
    while path[-1] != a:
        path.append(prev[path[-1]])
    return (shapely.LineString(path), poly) if len(path) > 1 else None


def largest_part(geom):
    parts = [p for p in shapely.get_parts(geom) if p.geom_type == "Polygon" and not p.is_empty]
    return max(parts, key=lambda p: p.area) if parts else None


def connected(graph: dict) -> list[list]:
    seen: set = set()
    pieces = []
    for s in graph:
        if s in seen:
            continue
        seen.add(s)
        piece, stack = [], [s]
        while stack:
            u = stack.pop()
            piece.append(u)
            for v, _ in graph[u]:
                if v not in seen:
                    seen.add(v)
                    stack.append(v)
        pieces.append(piece)
    return pieces


def farthest(graph: dict, source) -> tuple:
    """The node farthest from `source` along the graph, and the path back to it (Dijkstra)."""
    dist, prev, queue = {source: 0.0}, {}, [(0.0, source)]
    while queue:
        d, u = heapq.heappop(queue)
        if d > dist[u]:
            continue
        for v, w in graph[u]:
            if d + w < dist.get(v, math.inf):
                dist[v], prev[v] = d + w, u
                heapq.heappush(queue, (d + w, v))
    return max(dist, key=dist.get), prev


def smooth_line(line, half_width: float):
    """Trim the ends, drop wiggles smaller than about half the outline's width and smooth the rest:
    points every quarter width, each averaged with its neighbours within LINE_SMOOTH half widths
    (twice). A sharp bend is rounded by less than the outline's width, so the line stays inside it."""
    length = line.length
    trim = min(LINE_TRIM * length + half_width, 0.3 * length)
    line = substring(line, trim, length - trim).simplify(half_width)
    n = max(int(line.length / (half_width / 2)), 2)
    pts = shapely.get_coordinates(shapely.line_interpolate_point(line, np.linspace(0, 1, n + 1), normalized=True))
    k = 2 * LINE_SMOOTH
    for _ in range(2):
        # The window narrows towards the ends, which stay where they are.
        pts = np.array([pts[i - w:i + w + 1].mean(axis=0) for i in range(n + 1) for w in [min(k, i, n - i)]])
    return shapely.LineString(pts).simplify(max(half_width / 20, line.length / (LINE_POINTS * 10)))


def unwrap(coords: list[list[float]]) -> list[list[float]]:
    """Longitudes made continuous: a line across the 180th meridian goes on past it (190 for 170 W)."""
    for prev, c in zip(coords, coords[1:]):
        while c[0] - prev[0] > 180:
            c[0] = round(c[0] - 360, 4)
        while c[0] - prev[0] < -180:
            c[0] = round(c[0] + 360, 4)
    return coords
