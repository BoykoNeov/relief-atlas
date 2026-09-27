"""Wikidata peaks snapshot: run the SPARQL queries described in manifest.yaml, save the answers.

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
import time
from pathlib import Path

import requests

ENDPOINT = "https://query.wikidata.org/sparql"
USER_AGENT = "ReliefAtlas/0.1 (private educational app)"
ENTITY = "http://www.wikidata.org/entity/"
LABEL_BATCH = 300
PAUSE_S = 1.0  # between queries, to be polite to the public endpoint

ITEMS = """
SELECT ?item ?coord ?h ?geonames ?sitelinks WHERE {{
  ?item wdt:P31 wd:{cls} ; wdt:P17 wd:{country} ; wdt:P625 ?coord ; wikibase:sitelinks ?sitelinks .
  OPTIONAL {{ ?item p:P2044 ?hs . ?hs a wikibase:BestRank ; psn:P2044/wikibase:quantityAmount ?h . }}
  OPTIONAL {{ ?item wdt:P1566 ?geonames . }}
}}
"""
# psn: is the value normalised to SI units, so heights entered in feet come back in metres.

LABELS = """
SELECT ?item ?lang ?label WHERE {{
  VALUES ?item {{ {items} }}
  VALUES ?lang {{ {langs} }}
  ?item rdfs:label ?label . FILTER(LANG(?label) = ?lang)
}}
"""


def query(sparql: str) -> list[dict]:
    r = requests.get(ENDPOINT, params={"query": sparql, "format": "json"},
                     headers={"User-Agent": USER_AGENT, "Accept": "application/sparql-results+json"},
                     timeout=90)
    r.raise_for_status()
    time.sleep(PAUSE_S)
    return [{k: v["value"] for k, v in b.items()} for b in r.json()["results"]["bindings"]]


def qid(uri: str) -> str:
    return uri.removeprefix(ENTITY)


def point(wkt: str) -> list[float]:
    lon, lat = wkt.removeprefix("Point(").removesuffix(")").split()
    return [float(lon), float(lat)]


def needs_label(item: dict) -> bool:
    return item["sitelinks"] > 0 or item["height_m"] is not None or not item["geonames"]


def fetch_peaks(src: dict, dest: Path) -> None:
    items: dict[str, dict] = {}
    for country in src["countries"]:
        for cls in src["classes"]:
            rows = query(ITEMS.format(cls=cls, country=country))
            print(f"  {cls} in {country}: {len(rows)} rows")
            for r in rows:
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

    snapshot = {
        "fetched": dt.date.today().isoformat(),
        "endpoint": ENDPOINT,
        "queries": {"items": ITEMS.strip(), "labels": LABELS.strip()},
        "parameters": {k: src[k] for k in ("countries", "classes", "label_languages")},
        "items": sorted(items.values(), key=lambda it: int(it["qid"][1:])),
    }
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".part")
    with part.open("w", encoding="utf-8", newline="\n") as f:
        json.dump(snapshot, f, ensure_ascii=False, indent=0)
        f.write("\n")
    part.replace(dest)
