"""Wikidata snapshots: run the SPARQL queries described in manifest.yaml, save the answers.

Peaks (`fetch_peaks`, ADR 0007), rivers (`fetch_rivers`, ADR 0006) and terrain features
(`fetch_terrain`, ADR 0008: plains, plateaus, deserts), and the items linked to mountain ranges
(`fetch_ranges`, ADR 0017: their sitelinks, for difficulty tiers).

Wikidata changes all the time, so the query results are a dated snapshot kept in data/raw/.
fetch.py calls `fetch_peaks` only when the snapshot file is missing.

The query is split per (class, country) pair: one query over the whole region box, or one that
matches all subclasses of "mountain", runs into the 60 s limit of the public endpoint.
Labels are asked for in a second pass, in batches, and only for items that need them (see
`needs_label`): the rest are GeoNames imports whose name we take from GeoNames.
"""

from __future__ import annotations

import datetime as dt
import json
import sys
import time
from pathlib import Path

import requests

ENDPOINT = "https://query.wikidata.org/sparql"
USER_AGENT = "ReliefAtlas/0.1 (private educational app)"
ENTITY = "http://www.wikidata.org/entity/"
LABEL_BATCH = 300
PAUSE_S = 1.0  # between queries, to be polite to the public endpoint
RETRIES = 6

ITEMS = """
SELECT ?item ?coord ?h ?geonames ?sitelinks WHERE {{
  ?item wdt:P31 wd:{cls} ; p:P17 ?cs ; wdt:P625 ?coord ; wikibase:sitelinks ?sitelinks .
  ?cs ps:P17 wd:{country} ; wikibase:rank ?cr . VALUES ?cr {{ wikibase:NormalRank wikibase:PreferredRank }}
  OPTIONAL {{ ?item p:P2044 ?hs . ?hs a wikibase:BestRank ; psn:P2044/wikibase:quantityAmount ?h . }}
  OPTIONAL {{ ?item wdt:P1566 ?geonames . }}
}}
"""
# A country listed under `boxes` is asked for one box at a time ([west, south, east, north]), through the
# geographic index: the United States has some 65,000 mountain items, and one query for them all runs past
# the endpoint's time limit (ADR 0014). Only items with a point in a box are read, so the boxes cover the
# region's extent, not the globe (a box over half the globe times out too); an item with points in two
# boxes is read twice and merged, and its points outside every box are not read.
ITEMS_BOX = """
SELECT ?item ?coord ?h ?geonames ?sitelinks WHERE {{
  SERVICE wikibase:box {{
    ?item wdt:P625 ?coord .
    bd:serviceParam wikibase:cornerSouthWest "Point({west} {south})"^^geo:wktLiteral .
    bd:serviceParam wikibase:cornerNorthEast "Point({east} {north})"^^geo:wktLiteral .
  }}
  ?item wdt:P31 wd:{cls} ; p:P17 ?cs ; wikibase:sitelinks ?sitelinks .
  ?cs ps:P17 wd:{country} ; wikibase:rank ?cr . VALUES ?cr {{ wikibase:NormalRank wikibase:PreferredRank }}
  OPTIONAL {{ ?item p:P2044 ?hs . ?hs a wikibase:BestRank ; psn:P2044/wikibase:quantityAmount ?h . }}
  OPTIONAL {{ ?item wdt:P1566 ?geonames . }}
}}
"""
# Items in a box whatever their country, or with none (`areas` in the manifest, [west, south, east, north]
# each): Antarctica's mountains mostly have no country statement, and its sub-Antarctic islands' belong to
# France, Australia, Norway and South Africa, whose other mountains the map does not need (ADR 0016).
ITEMS_AREA = """
SELECT ?item ?coord ?h ?geonames ?sitelinks WHERE {{
  SERVICE wikibase:box {{
    ?item wdt:P625 ?coord .
    bd:serviceParam wikibase:cornerSouthWest "Point({west} {south})"^^geo:wktLiteral .
    bd:serviceParam wikibase:cornerNorthEast "Point({east} {north})"^^geo:wktLiteral .
  }}
  ?item wdt:P31 wd:{cls} ; wikibase:sitelinks ?sitelinks .
  OPTIONAL {{ ?item p:P2044 ?hs . ?hs a wikibase:BestRank ; psn:P2044/wikibase:quantityAmount ?h . }}
  OPTIONAL {{ ?item wdt:P1566 ?geonames . }}
}}
"""
# psn: is the value normalised to SI units, so heights entered in feet come back in metres.
# The country is any statement not deprecated, not only the best-ranked one (wdt:P17): Mount
# Hermon's preferred country is "Israeli-occupied territories", with Syria at normal rank, and the
# best-rank match left it out of the Asia snapshot (ADR 0010, stage 6).

LABELS = """
SELECT ?item ?lang ?label WHERE {{
  VALUES ?item {{ {items} }}
  VALUES ?lang {{ {langs} }}
  ?item rdfs:label ?label . FILTER(LANG(?label) = ?lang)
}}
"""


# Rivers: one query per property, over a list of items. A single query with all properties as
# OPTIONALs multiplies rows (mouths x countries x tributaries).
STATEMENTS = """
SELECT ?item ?value ?part WHERE {{
  VALUES ?item {{ {items} }}
  ?item p:{prop} ?st . ?st {path} ?value .
  {rank}
  OPTIONAL {{ ?st pq:P518 ?part . }}
}}
"""
BEST = "?st a wikibase:BestRank ."
NOT_DEPRECATED = "FILTER NOT EXISTS { ?st wikibase:rank wikibase:DeprecatedRank . }"
SITELINKS = """
SELECT ?item ?sitelinks WHERE {{
  VALUES ?item {{ {items} }}
  ?item wikibase:sitelinks ?sitelinks .
}}
"""
# Which Wikipedias have an article on each item (terrain points; ADR 0009, stage 4): the sitelink
# count also counts Commons, Wikivoyage and Cebuano Wikipedia, whose articles a bot made from GeoNames.
WIKIPEDIAS = """
SELECT ?item ?site WHERE {{
  VALUES ?item {{ {items} }}
  ?article schema:about ?item ; schema:isPartOf ?site .
  FILTER(STRENDS(STR(?site), ".wikipedia.org/"))
}}
"""
FLOWS_INTO = """
SELECT ?item ?value WHERE {{
  VALUES ?value {{ {items} }}
  ?item wdt:P403 ?value .
}}
"""
# (key, property, value path, rank filter, scale). psn: values are normalised to SI units
# (metres, square metres), so lengths entered in miles come back in metres.
RIVER_PROPS = [
    ("length_km", "P2043", "psn:P2043/wikibase:quantityAmount", BEST, 1e-3),
    ("basin_km2", "P2053", "psn:P2053/wikibase:quantityAmount", BEST, 1e-6),
    ("mouth", "P403", "ps:P403", BEST, None),
    ("tributaries", "P974", "ps:P974", BEST, None),
    ("countries", "P17", "ps:P17", BEST, None),
    ("origin", "P885", "ps:P885", BEST, None),
    ("instance_of", "P31", "ps:P31", BEST, None),
    # Rivers often carry two coordinates, qualified "applies to part" (P518) source or mouth,
    # and one may be preferred over the other, so every non-deprecated value is kept.
    ("coords", "P625", "ps:P625", NOT_DEPRECATED, None),
]
BATCH = 300


def query(sparql: str) -> list[dict]:
    """Run one query. When the endpoint says it is busy (429, or a 5xx), wait as long as it asks
    (Retry-After), else a growing pause, and try again, up to RETRIES times. A dropped connection,
    a timeout, or an answer cut off partway (the endpoint can stop mid-reply with HTTP 200 when the
    query runs out of time; the Asia river snapshot hit this on 2026-09-28) is retried the same way."""
    for attempt in range(RETRIES + 1):
        try:
            r = requests.get(ENDPOINT, params={"query": sparql, "format": "json"},
                             headers={"User-Agent": USER_AGENT, "Accept": "application/sparql-results+json"},
                             timeout=90)
        except (requests.ConnectionError, requests.Timeout, requests.exceptions.ChunkedEncodingError) as e:
            if attempt == RETRIES:
                raise
            wait_s = 30 * (attempt + 1)
            print(f"  connection failed ({type(e).__name__}), waiting {wait_s} s")
            time.sleep(wait_s)
            continue
        if (r.status_code == 429 or r.status_code >= 500) and attempt < RETRIES:
            wait = r.headers.get("Retry-After", "")
            wait_s = int(wait) if wait.isdigit() else 30 * (attempt + 1)
            print(f"  endpoint busy (HTTP {r.status_code}), waiting {wait_s} s")
            time.sleep(wait_s)
            continue
        r.raise_for_status()
        time.sleep(PAUSE_S)
        try:
            bindings = r.json()["results"]["bindings"]
        except requests.exceptions.JSONDecodeError:
            if attempt == RETRIES:
                raise
            wait_s = 30 * (attempt + 1)
            print(f"  answer cut off after {len(r.content)} bytes, waiting {wait_s} s")
            time.sleep(wait_s)
            continue
        return [{k: v["value"] for k, v in b.items()} for b in bindings]
    raise AssertionError("unreachable")


def qid(uri: str) -> str:
    return uri.removeprefix(ENTITY)


def point(wkt: str) -> list[float]:
    lon, lat = wkt.removeprefix("Point(").removesuffix(")").split()
    return [float(lon), float(lat)]


# Wikidata's "mul" label is an item's name in every language that has none of its own; names spelt
# the same in many languages are moved there (the Pantanal has no English label, only "mul"). Snapshots
# that ask for it (South America's, ADR 0012) store it as fetched; readers take it as English where
# English is missing, and drop it.
MUL = "mul"


def english_from_mul(snapshot):
    """`snapshot`'s items (a list, or a dict with `items` and `others`) with "mul" labels taken as English
    where an item has no English label, in place; returns `snapshot`."""
    items = snapshot if isinstance(snapshot, list) else [*snapshot["items"], *snapshot.get("others", {}).values()]
    for it in items:
        labels = it.get("labels") or {}
        if MUL in labels:
            labels.setdefault("en", labels[MUL])
            del labels[MUL]
    return snapshot


def needs_label(item: dict) -> bool:
    return item["sitelinks"] > 0 or item["height_m"] is not None or not item["geonames"]


def fetch_peaks(src: dict, dest: Path) -> None:
    items: dict[str, dict] = {}

    def add(rows: list[dict], cls: str, country: str | None) -> None:
        for r in rows:
            if not r["coord"].startswith("Point("):
                continue  # "unknown value" (a blank node), or a point on another globe
            q = qid(r["item"])
            it = items.setdefault(q, {
                "qid": q, "classes": [], "countries": [], "coords": [], "heights_m": [],
                "geonames": [], "sitelinks": int(r["sitelinks"]),
            })
            for key, value in (("classes", cls), ("countries", country), ("coords", point(r["coord"])),
                               ("heights_m", float(r["h"]) if "h" in r else None),
                               ("geonames", r.get("geonames"))):
                if value is not None and value not in it[key]:
                    it[key].append(value)

    for country in src.get("countries", []):
        for cls in src["classes"]:
            rows = items_rows(cls, country, src.get("boxes", {}).get(country))
            print(f"  {cls} in {country}: {len(rows)} rows")
            add(rows, cls, country)
    for cls in src["classes"] if src.get("areas") else []:
        rows = area_rows(ITEMS_AREA, cls, src["areas"])
        print(f"  {cls} in the areas: {len(rows)} rows")
        add(rows, cls, None)
    for it in items.values():
        # Several best-rank values can exist; keep them all, peaks.py decides.
        it["height_m"] = max(it["heights_m"]) if it["heights_m"] else None
        it["labels"] = {}

    wanted = sorted((q for q, it in items.items() if needs_label(it)), key=lambda q: int(q[1:]))
    langs = " ".join(f'"{lang}"' for lang in src["label_languages"])
    for i in range(0, len(wanted), LABEL_BATCH):
        batch = wanted[i:i + LABEL_BATCH]
        for r in query(LABELS.format(items=" ".join(f"wd:{q}" for q in batch), langs=langs)):
            items[qid(r["item"])]["labels"][r["lang"]] = r["label"]
    print(f"  {len(items)} items, labels for {len(wanted)}")
    fallback_labels(src, [items[q] for q in wanted])

    snapshot = {
        "fetched": dt.date.today().isoformat(),
        "endpoint": ENDPOINT,
        "queries": {"items": ITEMS.strip(), "labels": LABELS.strip(),
                    **({"items_box": ITEMS_BOX.strip()} if src.get("boxes") else {}),
                    **({"items_area": ITEMS_AREA.strip()} if src.get("areas") else {})},
        "parameters": {k: src[k] for k in ("countries", "classes", "label_languages", "fallback_label_languages",
                                           "boxes", "areas") if k in src},
        "items": sorted(items.values(), key=lambda it: int(it["qid"][1:])),
    }
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".part")
    with part.open("w", encoding="utf-8", newline="\n") as f:
        json.dump(snapshot, f, ensure_ascii=False, indent=0)
        f.write("\n")
    part.replace(dest)


def fallback_labels(src: dict, items: list[dict]) -> int:
    """Labels in `fallback_label_languages` for the `items` that got none in `label_languages`, in place; returns
    how many items were asked about. Europe's peaks: Italian, so a peak Wikidata names only in Italian is not
    shown unnamed (owner's request, 2026-11-30; ADR 0018). Items with any other label are not asked, so their
    names and other names stay as they were."""
    langs = src.get("fallback_label_languages") or []
    bare = [it for it in items if not it["labels"]]
    if not langs or not bare:
        return 0
    by = {it["qid"]: it for it in bare}
    values = " ".join(f'"{lang}"' for lang in langs)
    qids = sorted(by, key=lambda q: int(q[1:]))
    for i in range(0, len(qids), LABEL_BATCH):
        batch = qids[i:i + LABEL_BATCH]
        for r in query(LABELS.format(items=" ".join(f"wd:{q}" for q in batch), langs=values)):
            by[qid(r["item"])]["labels"][r["lang"]] = r["label"]
    print(f"  {len(bare)} items without a label asked in {', '.join(langs)}: "
          f"{sum(bool(it['labels']) for it in bare)} found")
    return len(bare)


def top_up(src_id: str) -> None:
    """Add `fallback_label_languages` labels to an existing peak snapshot (the items with no label in
    `label_languages`), without fetching anything else again; the snapshot records it under `label_top_up`.
    Its sha256 and size in the manifest must then be updated (pipeline/sources/fetch.py prints them)."""
    from pipeline.sources.fetch import load_manifest, RAW  # here: fetch.py imports this module

    src = {"id": src_id, **load_manifest()[src_id]}
    path = RAW / src["path"]
    with path.open(encoding="utf-8") as f:
        snapshot = json.load(f)
    if snapshot.get("label_top_up"):
        raise SystemExit(f"{src_id}: already topped up ({snapshot['label_top_up']})")
    langs = src.get("fallback_label_languages")
    if not langs:
        raise SystemExit(f"{src_id}: no fallback_label_languages in the manifest")
    # As fetch_peaks: only items that were asked for labels (needs_label) and got none.
    asked = [it for it in snapshot["items"] if needs_label(it)]
    n = fallback_labels(src, asked)
    snapshot["parameters"]["fallback_label_languages"] = langs
    snapshot["label_top_up"] = {"fetched": dt.date.today().isoformat(), "languages": langs, "items_asked": n,
                                "items_found": sum(bool(it["labels"]) and set(it["labels"]) <= set(langs) for it in asked)}
    part = path.with_suffix(path.suffix + ".part")
    with part.open("w", encoding="utf-8", newline="\n") as f:
        json.dump(snapshot, f, ensure_ascii=False, indent=0)
        f.write("\n")
    part.replace(path)


def items_rows(cls: str, country: str, boxes: list[list[float]] | None) -> list[dict]:
    """ITEMS for one class and country; with `boxes`, one query per box (none across the 180th meridian)."""
    if not boxes:
        return query(ITEMS.format(cls=cls, country=country))
    rows = []
    for west, south, east, north in boxes:
        rows += query(ITEMS_BOX.format(cls=cls, country=country, west=west, south=south, east=east, north=north))
    return rows


def area_rows(template: str, cls: str, areas: list[list[float]]) -> list[dict]:
    """`template` (ITEMS_AREA, TERRAIN_AREA) for one class, one query per box of `areas` (none across the
    180th meridian)."""
    rows = []
    for west, south, east, north in areas:
        rows += query(template.format(cls=cls, west=west, south=south, east=east, north=north))
    return rows


TERRAIN_ITEMS = """
SELECT ?item ?coord WHERE {{
  ?item wdt:P31 wd:{cls} ; p:P17 ?cs ; wdt:P625 ?coord .
  ?cs ps:P17 wd:{country} ; wikibase:rank ?cr . VALUES ?cr {{ wikibase:NormalRank wikibase:PreferredRank }}
}}
"""
TERRAIN_AREA = """
SELECT ?item ?coord WHERE {{
  SERVICE wikibase:box {{
    ?item wdt:P625 ?coord .
    bd:serviceParam wikibase:cornerSouthWest "Point({west} {south})"^^geo:wktLiteral .
    bd:serviceParam wikibase:cornerNorthEast "Point({east} {north})"^^geo:wktLiteral .
  }}
  ?item wdt:P31 wd:{cls} .
}}
"""
# Countries as in ITEMS: any statement not deprecated. `areas` as for peaks (ITEMS_AREA).
TERRAIN_PROPS = [
    ("instance_of", "P31", "ps:P31", BEST, None),
    ("countries", "P17", "ps:P17", BEST, None),
    ("coords", "P625", "ps:P625", BEST, None),
    ("area_km2", "P2046", "psn:P2046/wikibase:quantityAmount", BEST, 1e-6),
    ("elevation_m", "P2044", "psn:P2044/wikibase:quantityAmount", BEST, 1.0),
    ("geonames", "P1566", "ps:P1566", BEST, None),
]


def fetch_terrain(src: dict, dest: Path) -> None:
    """Plains, plateaus, deserts, ergs, hamadas and chotts (ADR 0008).

    Items of `classes` in `countries` with a coordinate, plus every Natural Earth region polygon
    a region draws (pipeline.features.terrain.wanted_qids), whatever its class. Per item: classes,
    countries, coordinates, stated area and elevation, GeoNames ID, sitelinks, the Wikipedias with
    an article on it (language codes), labels; sitelinks and labels also for the classes and
    countries they point to. Snapshots taken before 2026-09-29 have no Wikipedias.
    """
    from pipeline.features.terrain import wanted_qids  # here: fetch.py runs without geopandas otherwise

    found: set[str] = set()
    for country in src.get("countries", []):
        for cls in src["classes"]:
            rows = query(TERRAIN_ITEMS.format(cls=cls, country=country))
            print(f"  {cls} in {country}: {len(rows)} rows")
            found |= {qid(r["item"]) for r in rows}
    for cls in src["classes"] if src.get("areas") else []:
        rows = area_rows(TERRAIN_AREA, cls, src["areas"])
        print(f"  {cls} in the areas: {len(rows)} rows")
        found |= {qid(r["item"]) for r in rows}
    outlined = wanted_qids(src["id"])
    qids = sorted(found | set(outlined), key=lambda q: int(q[1:]))
    items = {q: {"qid": q, **{k: [] for k, *_ in TERRAIN_PROPS}} for q in qids}
    for key, prop, path, rank, scale in TERRAIN_PROPS:
        for vals in batches(qids):
            for r in query(STATEMENTS.format(items=vals, prop=prop, path=path, rank=rank)):
                v = value(r["value"], scale)
                if v is None or (key == "coords" and not isinstance(v, list)):
                    continue  # "unknown value", or a point on another globe
                if v not in items[qid(r["item"])][key]:
                    items[qid(r["item"])][key].append(v)

    named = sorted({q for it in items.values() for k in ("instance_of", "countries") for q in it[k]} | set(items),
                   key=lambda q: int(q[1:]))
    sitelinks, labels = {}, {}
    langs = " ".join(f'"{lang}"' for lang in src["label_languages"])
    for vals in batches(named):
        for r in query(SITELINKS.format(items=vals)):
            sitelinks[qid(r["item"])] = int(r["sitelinks"])
        for r in query(LABELS.format(items=vals, langs=langs)):
            labels.setdefault(qid(r["item"]), {})[r["lang"]] = r["label"]
    wikipedias: dict[str, set] = {}
    for vals in batches(qids):
        for r in query(WIKIPEDIAS.format(items=vals)):
            wikipedias.setdefault(qid(r["item"]), set()).add(r["site"].split("//")[1].split(".")[0])
    for q, it in items.items():
        it["sitelinks"] = sitelinks.get(q, 0)
        it["wikipedias"] = sorted(wikipedias.get(q, ()))
        it["labels"] = labels.get(q, {})
    others = {q: {"sitelinks": sitelinks.get(q, 0), "labels": labels.get(q, {})} for q in named if q not in items}
    print(f"  {len(found)} items by class, {len(outlined)} outlined by Natural Earth, {len(items)} in all")

    snapshot = {
        "fetched": dt.date.today().isoformat(),
        "endpoint": ENDPOINT,
        "queries": {"items": TERRAIN_ITEMS.strip(), **({"items_area": TERRAIN_AREA.strip()} if src.get("areas") else {}),
                    "statements": STATEMENTS.strip(),
                    "sitelinks": SITELINKS.strip(), "wikipedias": WIKIPEDIAS.strip(), "labels": LABELS.strip()},
        "parameters": {k: src[k] for k in ("countries", "classes", "label_languages", "areas") if k in src}
                      | {"outlined": outlined, "properties": {k: p for k, p, *_ in TERRAIN_PROPS}},
        "items": list(items.values()),
        "others": others,
    }
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".part")
    with part.open("w", encoding="utf-8", newline="\n") as f:
        json.dump(snapshot, f, ensure_ascii=False, indent=0)
        f.write("\n")
    part.replace(dest)


# Mountain ranges (ADR 0017, stage 2): the sitelinks and Wikipedias of the items GMBA (or, on the Antarctica
# map, Natural Earth) links the map's ranges to, for their difficulty tiers. An item GMBA links to that is now
# a redirect has no sitelinks of its own; it is recorded with the item it redirects to, whose counts are read.
REDIRECTS = """
SELECT ?item ?target WHERE {{
  VALUES ?item {{ {items} }}
  ?item owl:sameAs ?target .
}}
"""


def fetch_ranges(src: dict, dest: Path) -> None:
    """Sitelinks and Wikipedias (language codes) of the items linked to a region's ranges
    (pipeline.features.gmba.wanted_qids). `redirects`: linked items that are redirects, and their targets;
    `missing`: linked items Wikidata no longer has (deleted), neither in `items`."""
    from pipeline.features.gmba import wanted_qids  # here: fetch.py runs without geopandas otherwise

    linked = wanted_qids(src["id"])

    def counts(qids: list[str]) -> dict[str, dict]:
        found = {}
        for vals in batches(qids):
            for r in query(SITELINKS.format(items=vals)):
                found[qid(r["item"])] = {"qid": qid(r["item"]), "sitelinks": int(r["sitelinks"]), "wikipedias": set()}
        for vals in batches(sorted(found, key=lambda q: int(q[1:]))):
            for r in query(WIKIPEDIAS.format(items=vals)):
                found[qid(r["item"])]["wikipedias"].add(r["site"].split("//")[1].split(".")[0])
        return found

    items = counts(linked)
    gone = [q for q in linked if q not in items]
    redirects = {}
    for vals in batches(gone):
        for r in query(REDIRECTS.format(items=vals)):
            redirects[qid(r["item"])] = qid(r["target"])
    targets = sorted(set(redirects.values()) - set(items), key=lambda q: int(q[1:]))
    items |= counts(targets)
    missing = [q for q in gone if q not in redirects]
    print(f"  {len(linked)} linked items: {len(redirects)} redirects, {len(missing)} missing")

    snapshot = {
        "fetched": dt.date.today().isoformat(),
        "endpoint": ENDPOINT,
        "queries": {"sitelinks": SITELINKS.strip(), "wikipedias": WIKIPEDIAS.strip(), "redirects": REDIRECTS.strip()},
        "parameters": {"region": src["region"], "linked": linked},
        "items": [{**it, "wikipedias": sorted(it["wikipedias"])}
                  for it in sorted(items.values(), key=lambda it: int(it["qid"][1:]))],
        "redirects": dict(sorted(redirects.items(), key=lambda kv: int(kv[0][1:]))),
        "missing": missing,
    }
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".part")
    with part.open("w", encoding="utf-8", newline="\n") as f:
        json.dump(snapshot, f, ensure_ascii=False, indent=0)
        f.write("\n")
    part.replace(dest)


def batches(qids: list[str]):
    for i in range(0, len(qids), BATCH):
        yield " ".join(f"wd:{q}" for q in qids[i:i + BATCH])


# "Unknown value" statements come back as blank nodes (a Greek mountain's coordinate, an Asian
# river's mouth); they say nothing we can use and are skipped (ADR 0010).
BLANK = "http://www.wikidata.org/.well-known/genid/"


def value(raw: str, scale: float | None):
    """A statement's value: a number, a QID, a [lon, lat] point, or the raw text; None for
    "unknown value"."""
    if raw.startswith(BLANK):
        return None
    if scale is not None:
        return round(float(raw) * scale, 3)
    return qid(raw) if raw.startswith(ENTITY) else point(raw) if raw.startswith("Point(") else raw


def statements(qids: list[str], items: dict) -> None:
    """Add the RIVER_PROPS statements of `qids` to `items`."""
    for key, prop, path, rank, scale in RIVER_PROPS:
        for vals in batches(qids):
            for r in query(STATEMENTS.format(items=vals, prop=prop, path=path, rank=rank)):
                v = value(r["value"], scale)
                if v is None or (key == "coords" and not isinstance(v, list)):
                    continue  # "unknown value", or a point on another globe
                if key == "coords":
                    v = {"coord": v, "part": qid(r["part"]) if "part" in r else None}
                if v not in items[qid(r["item"])][key]:
                    items[qid(r["item"])][key].append(v)


def fetch_rivers(src: dict, dest: Path) -> None:
    """Rivers drawn on the map (pipeline.features.rivers.wanted_qids), and their tributaries.

    Full statements for both; sitelinks and labels also for the mouths, countries and origins
    they point to, so the app can name them.
    """
    from pipeline.features.rivers import wanted_qids  # here: fetch.py runs without geopandas otherwise

    rivers = wanted_qids(src["id"])
    blank = lambda q: {"qid": q, **{k: [] for k, *_ in RIVER_PROPS}, "flows_in": []}  # noqa: E731
    items = {q: blank(q) for q in rivers}
    statements(rivers, items)
    for vals in batches(rivers):
        for r in query(FLOWS_INTO.format(items=vals)):
            items[qid(r["value"])]["flows_in"].append(qid(r["item"]))
    tribs = sorted({t for q in rivers for t in items[q]["tributaries"] + items[q]["flows_in"]} - set(items),
                   key=lambda q: int(q[1:]))
    items |= {q: blank(q) for q in tribs}
    statements(tribs, items)
    print(f"  {len(rivers)} rivers, {len(tribs)} more tributaries")

    named = sorted({q for it in items.values() for k in ("mouth", "countries", "origin", "instance_of")
                    for q in it[k]} | set(items), key=lambda q: int(q[1:]))
    sitelinks, labels = {}, {}
    langs = " ".join(f'"{lang}"' for lang in src["label_languages"])
    for vals in batches(named):
        for r in query(SITELINKS.format(items=vals)):
            sitelinks[qid(r["item"])] = int(r["sitelinks"])
        for r in query(LABELS.format(items=vals, langs=langs)):
            labels.setdefault(qid(r["item"]), {})[r["lang"]] = r["label"]
    for q, it in items.items():
        it["sitelinks"] = sitelinks.get(q, 0)
        it["labels"] = labels.get(q, {})
        for k in ("flows_in", "tributaries"):
            it[k].sort(key=lambda t: int(t[1:]))
    others = {q: {"sitelinks": sitelinks.get(q, 0), "labels": labels.get(q, {})} for q in named if q not in items}

    snapshot = {
        "fetched": dt.date.today().isoformat(),
        "endpoint": ENDPOINT,
        "queries": {"statements": STATEMENTS.strip(), "flows_into": FLOWS_INTO.strip(),
                    "sitelinks": SITELINKS.strip(), "labels": LABELS.strip()},
        "parameters": {"rivers": rivers, "properties": {k: p for k, p, *_ in RIVER_PROPS},
                       "label_languages": src["label_languages"]},
        "items": sorted(items.values(), key=lambda it: int(it["qid"][1:])),
        "others": dict(sorted(others.items(), key=lambda kv: int(kv[0][1:]))),
    }
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".part")
    with part.open("w", encoding="utf-8", newline="\n") as f:
        json.dump(snapshot, f, ensure_ascii=False, indent=0)
        f.write("\n")
    part.replace(dest)


if __name__ == "__main__":
    # uv run python -m pipeline.sources.wikidata top-up <manifest id>
    if len(sys.argv) != 3 or sys.argv[1] != "top-up":
        raise SystemExit("usage: python -m pipeline.sources.wikidata top-up <manifest id>")
    top_up(sys.argv[2])
