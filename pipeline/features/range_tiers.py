"""Importance and difficulty tier of each mountain range (ADR 0017, stage 2).

CLAUDE.md, "Importance score (difficulty tiers)": tier 1 is what a school atlas labels, tier 3 is for
specialists; the Wikidata sitelink count leads, and ranges with no Wikidata item fall back to their
hierarchy depth and mapped area. One function, `score`, holds the formula.

What is counted: the Wikipedias with an article on the item GMBA (or, on the Antarctica map, Natural
Earth) links the range to, not counting Cebuano, whose articles a bot made from GeoNames (BOT_WIKIPEDIAS,
as terrain.py's `min_wikipedias`). The raw sitelink count, which also counts Commons, Wikivoyage and
Cebuano, is written beside it. Counts come from the region's ranges snapshot (manifest `fetch_ranges`
entry with the region's `region`), read through redirects; an item Wikidata no longer has counts as none.

  - `wikipedias` W (or None, no item) and `area_term` A = mapped km² / AREA_PER_WIKIPEDIA, halved for each
    hierarchy level below DEPTH_FREE_LEVEL and kept below TIER1 (area and depth alone never make a range
    tier 1). The range counts as max(W, A) Wikipedias: a range with no item, or an item with almost no
    articles, still ranks by its size and depth (East African Highlands, no item, 763,848 km²: tier 2).
  - importance = log2(1 + max(W, A)), plus a tie-break of at most 0.007 from the mapped area: the order
    of ranges, within a quiz set or across a map.
  - tier 1 from TIER1 counted Wikipedias (max(W, A)), tier 2 from TIER2, else tier 3; one set of cut-offs
    for every map.

Only ranges the quiz can ask get an importance and a tier: in the region, not GMBA's unnamed filler
(ADR 0017, point 3). Where several of a map's ranges link to one item (Sierras de Ventania and Sierra de la
Ventana), the shallowest keeps its Wikipedias and the deeper ones rank by area and depth alone, so a
sub-range does not take its parent's fame; ranges at the same depth all keep them.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from pipeline.config import RAW

TIER1 = 30            # Wikipedias (not Cebuano) from which a range is tier 1
TIER2 = 10            # ... tier 2
AREA_PER_WIKIPEDIA = 5000.0   # km² of mapped area that count as one Wikipedia, for a range DEPTH_FREE_LEVEL deep
DEPTH_FREE_LEVEL = 4  # GMBA hierarchy level from which the area term halves per level deeper
AREA_TIE = 0.001      # weight of log10(mapped km²) in the importance, as a tie-break


def area_term(area_km2: float, level: int) -> float:
    """What a range's mapped area and hierarchy level count for, in Wikipedias; below TIER1."""
    a = max(area_km2, 0.0) / AREA_PER_WIKIPEDIA / 2 ** max(0, level - DEPTH_FREE_LEVEL)
    return min(a, TIER1 - 1)


def score(wikipedias: int | None, area_km2: float, level: int) -> tuple[float, int]:
    """(importance, tier) of a range with `wikipedias` Wikipedia articles (not Cebuano; None: no item),
    `area_km2` of mapped area, at GMBA hierarchy `level`."""
    w = max(wikipedias or 0, area_term(area_km2, level))
    importance = round(math.log2(1 + w) + AREA_TIE * math.log10(1 + max(area_km2, 0.0)), 4)
    tier = 1 if w >= TIER1 else 2 if w >= TIER2 else 3
    return importance, tier


def snapshot_path(region: dict, sources: dict) -> tuple[str, Path]:
    """The manifest ID and file of the region's ranges snapshot."""
    ids = [k for k, s in sources.items() if s.get("query") == "fetch_ranges" and s.get("region") == region["id"]]
    if len(ids) != 1:
        raise ValueError(f"manifest.yaml needs one fetch_ranges source with `region: {region['id']}`, has {ids}")
    return ids[0], RAW / sources[ids[0]]["path"]


def read_counts(region: dict, sources: dict) -> dict[str, dict]:
    """{linked QID: {"sitelinks", "wikipedias"}} from the region's snapshot, redirects followed. A QID
    Wikidata no longer has is left out."""
    from pipeline.features.terrain import BOT_WIKIPEDIAS  # here: terrain.py imports gmba.py, which imports this

    sid, path = snapshot_path(region, sources)
    if not path.exists():
        raise FileNotFoundError(f"{path} missing: run `uv run python pipeline/sources/fetch.py {sid}`")
    with path.open(encoding="utf-8") as f:
        snap = json.load(f)
    items = {it["qid"]: it for it in snap["items"]}
    out = {}
    for q in snap["parameters"]["linked"]:
        it = items.get(snap["redirects"].get(q, q))
        if it is not None:
            out[q] = {"sitelinks": it["sitelinks"],
                      "wikipedias": sum(w not in BOT_WIKIPEDIAS for w in it["wikipedias"])}
    return out


def apply(features: list[dict], linked: dict[str, list[str]], counts: dict[str, dict]) -> None:
    """Write `sitelinks`, `wikipedias`, `importance` and `tier` on every feature, in place (None where they
    do not apply). `linked`: feature ID -> the QIDs its source links it to (GMBA's field can hold two: the
    best counts)."""
    best = {}
    for f in features:
        found = [counts[q] for q in linked.get(f["id"], []) if q in counts]
        best[f["id"]] = max(found, key=lambda c: (c["wikipedias"], c["sitelinks"])) if found else None
    # One item linked from several askable ranges: only the shallowest keeps its Wikipedias.
    askable = [f for f in features if asked(f)]
    shallowest: dict[str, int] = {}
    for f in askable:
        for q in linked.get(f["id"], []):
            shallowest[q] = min(shallowest.get(q, f["level"]), f["level"])
    for f in features:
        c = best[f["id"]]
        f["sitelinks"] = c["sitelinks"] if c else None
        f["wikipedias"] = c["wikipedias"] if c else None
        f["importance"] = f["tier"] = None
        if asked(f):
            shared = any(shallowest.get(q, f["level"]) < f["level"] for q in linked.get(f["id"], []))
            area = f["facts"]["mapped_area_km2"][0]["value"]
            f["importance"], f["tier"] = score(None if shared else f["wikipedias"], area, f["level"])


def asked(f: dict) -> bool:
    """A range the quiz can ask (ADR 0017, point 3): in the region and not GMBA's unnamed filler, nor a SOIUSA
    unit under an unchecked Italian name (ADR 0018)."""
    return (f["type"] == "mountain_range" and f["in_region"] and f["support"] != "unnamed" and bool(f["name"])
            and f.get("name_checked", True))
