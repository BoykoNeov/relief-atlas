"""Paths and region settings shared by all pipeline steps."""

from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
OUT = ROOT / "data" / "out"
REGIONS = Path(__file__).with_name("regions.yaml")


def load_region(name: str) -> dict:
    with REGIONS.open(encoding="utf-8") as f:
        regions = yaml.safe_load(f)["regions"]
    if name not in regions:
        raise KeyError(f"unknown region {name!r}; known: {', '.join(sorted(regions))}")
    return {"id": name, **regions[name]}


# --- extents -------------------------------------------------------------------------------------
# A region's `bbox` is [west, south, east, north]. As in GeoJSON (RFC 7946, 5.2), west > east means
# the extent crosses the 180th meridian (Asia reaches Chukotka, 169 degrees west). Code that reads a
# bbox goes through these helpers, so an extent that does not cross it behaves exactly as before.

def bbox_parts(bbox) -> list[tuple[float, float, float, float]]:
    """The extent as one box, or two where it crosses the 180th meridian."""
    w, s, e, n = (float(v) for v in bbox)
    return [(w, s, e, n)] if w <= e else [(w, s, 180.0, n), (-180.0, s, e, n)]


def bbox_shape(bbox):
    """The extent as a shapely (Multi)Polygon."""
    import shapely
    from shapely.geometry import box

    parts = [box(*p) for p in bbox_parts(bbox)]
    return parts[0] if len(parts) == 1 else shapely.MultiPolygon(parts)


def in_bbox(lon: float, lat: float, bbox) -> bool:
    return any(w <= lon <= e and s <= lat <= n for w, s, e, n in bbox_parts(bbox))


# Web Mercator, the map's tiling, ends at this latitude: MapLibre can place nothing beyond it (it squeezes
# a point at 87 S onto the edge at 85.05 S). Antarctica's data reaches the pole; what the map draws is cut
# here (ADR 0016). Every other map lies well inside it.
MERCATOR_MAX_LAT = 85.051129
# Outlines and points are cut a little short of it: on the globe MapLibre stretches whatever touches the
# tiles' last row over the polar cap, and an outline cut at the edge itself became a wedge to the pole.
DRAW_MAX_LAT = 85.0


def drawable(geom):
    """`geom` (EPSG:4326) cut to the latitudes the map draws; unchanged, the same object, if within them."""
    import shapely

    _, s, _, n = geom.bounds
    if -DRAW_MAX_LAT <= s and n <= DRAW_MAX_LAT:
        return geom
    return shapely.clip_by_rect(geom, -1e9, -DRAW_MAX_LAT, 1e9, DRAW_MAX_LAT)


def drawable_point(lon: float, lat: float) -> bool:
    return -DRAW_MAX_LAT <= lat <= DRAW_MAX_LAT


def read_in_bbox(path, bbox, **kwargs):
    """pyogrio.read_dataframe limited to the extent: its `bbox` filter for one box, a `mask` of both
    boxes for an extent crossing the 180th meridian (a feature on both sides is read once)."""
    import pyogrio

    parts = bbox_parts(bbox)
    if len(parts) == 1:
        return pyogrio.read_dataframe(path, bbox=parts[0], **kwargs)
    return pyogrio.read_dataframe(path, mask=bbox_shape(bbox), **kwargs)
