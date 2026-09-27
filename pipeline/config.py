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
