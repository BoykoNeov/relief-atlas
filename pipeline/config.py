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


def read_in_bbox(path, bbox, **kwargs):
    """pyogrio.read_dataframe limited to the extent: its `bbox` filter for one box, a `mask` of both
    boxes for an extent crossing the 180th meridian (a feature on both sides is read once)."""
    import pyogrio

    parts = bbox_parts(bbox)
    if len(parts) == 1:
        return pyogrio.read_dataframe(path, bbox=parts[0], **kwargs)
    return pyogrio.read_dataframe(path, mask=bbox_shape(bbox), **kwargs)
