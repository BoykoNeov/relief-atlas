"""Plains, plateaus, deserts, ergs, hamadas and chotts for a region (ADR 0008).

Sources, as listed under `terrain` in pipeline/regions.yaml:
  Natural Earth regions  soft outlines: its Desert, Plateau, Plain, Basin, Depression and Lowland
                         polygons that lie mostly inside the region extent (at least MIN_INSIDE of
                         their area; the extent is the region's focus land if it has one, focus.py). Mountain outlines come from GMBA only (ADR 0003), so Range/mtn
                         is never read. Reviewed fixes of its classes and names live in
                         terrain_overrides.yaml.
  Natural Earth playas   salt flat, salt lake and seasonal lake (chott) outlines, by the same rule. The chotts are not in its
                         lakes layer. Unnamed polygons without a Wikidata ID are skipped: there is
                         nothing to call them or check them against.
  Wikidata snapshot      everything else, as named points: items of the snapshot's classes, or added
                         one by one in terrain_overrides.yaml (`add`), whose
                         coordinate lies in the extent and that have at least MIN_SITELINKS Wikipedia
                         articles (below that they are mostly bot imports from GeoNames). With focus
                         land, the coordinate must also lie on it (within FOCUS_REACH_DEG). A region's
                         `min_wikipedias` also asks for that many Wikipedia articles not in
                         BOT_WIKIPEDIAS (Africa: 1; ADR 0009, stage 4). Also the names, stated area
                         and elevation of the outlined features.

These two layers are the only outline sources. No outline is drawn for a point feature; one is
added only from a credible source, one reviewed feature at a time. A trial of outlines grown from
elevation data (2026-09-27) found that only plains enclosed by mountains get a real edge, so these
stay points (ADR 0008).

The type shown comes from Wikidata's classes (the most specific one, TYPE_ORDER), else Natural
Earth's class, unless terrain_overrides.yaml says otherwise. The type `chott` is shown as a salt flat
whatever its region; salt lakes that hold water are `salt_lake`, and seasonal lakes of mostly fresh
water `seasonal_lake`, by reviewed `type` entries (ADR 0012, stage 8).

A feature whose name contains a local word for a landform (salar, chott, pan, kavir...) gets that
word's meaning in its panel note, from local_words.yaml.

The Sahara is a background region: it has no click area of its own and is the parent of every
feature, outlined or not, whose label point lies inside its outline.

Some plateaus are also GMBA mountain ranges (Fouta Djallon, Jos Plateau): GMBA outlines the rugged
part, Natural Earth or Wikidata the whole plateau. Both are kept (the owner's choice, 2026-09-28) and
linked: `range` is the GMBA range with the same Wikidata ID, or the one terrain_overrides.yaml names.
So the region's mountains.json (pipeline/features/gmba.py) must be built first.

Writes data/out/<region>/terrain.json (index) and terrain.geojson (outlines, joined by `id`).

Usage:
    uv run python -m pipeline.features.terrain atlas
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

import geopandas as gpd
import shapely
import yaml
from shapely.geometry import mapping

from pipeline.config import OUT, REGIONS, bbox_shape, drawable, drawable_point, in_bbox, load_region, read_in_bbox
from pipeline.features import naming
from pipeline.features.display import label_point
from pipeline.features.focus import focus
from pipeline.features.gmba import EQUAL_AREA
from pipeline.features.ids import ID_FILE, assign_linked
from pipeline.features.peaks import file_sha256, manifest, min_zooms, raw_file

OVERRIDES = Path(__file__).with_name("terrain_overrides.yaml")
LOCAL_WORDS = Path(__file__).with_name("local_words.yaml")
LAKE_TYPES = {"chott": "salt flat", "salt_lake": "salt lake", "seasonal_lake": "seasonal lake"}  # as the panel names them
LANGS = ["en", "fr", "de", "es", "pt", "ru", "zh", "ar"]

NE_CLASSES = {"Desert": "desert", "Plateau": "plateau", "Plain": "plain", "Basin": "basin",
              "Depression": "depression", "Lowland": "plain", "Playa": "chott"}
# Outline layers, as keys of a region's `terrain` config (pipeline/regions.yaml).
NE_LAYERS = ("natural_earth", "playas")
# Wikidata classes (the snapshot's `classes`) to our types, most specific first: Hamada du Draa is
# desert + plateau + hamada, so it is a hamada; Grand Erg Occidental is desert + erg, so an erg. A salt
# pan (Q935277) is a chott, as Natural Earth's playas are (ADR 0012, stage 7).
TYPE_ORDER = [("Q1335003", "chott"), ("Q935277", "chott"), ("Q319120", "erg"), ("Q757301", "hamada"), ("Q75520", "plateau"),
              ("Q160091", "plain"), ("Q193071", "plain"), ("Q8514", "desert")]
MIN_INSIDE = 0.25    # share of an outline's area inside the extent for it to be drawn
FOCUS_REACH_DEG = 0.1  # a point feature this close to the focus land counts as on it (coastal plains)
MIN_SITELINKS = 2    # Wikipedia articles a point feature needs (1 is usually a GeoNames bot import)
# Wikipedias not counted by a region's `min_wikipedias`: Cebuano's articles on these features were
# made by a bot from GeoNames. Swedish and Waray had the same bot, but leaving them out too would drop
# the Moroccan Meseta and the Triffa plain (ADR 0009, stage 4).
BOT_WIKIPEDIAS = {"ceb"}
BACKGROUND = {"Q6583"}  # Sahara: a region label, not a click target
SIMPLIFY_DEG = 0.01  # outlines are approximate; ~1 km is below what the map shows at zoom 6
COORD_DIGITS = 5
# Labels are wider than peak icons, so they need more room before the next one is shown.
LABEL_SPACING_PX = 120
# Earliest zoom by sitelinks, so a little-known feature in an empty stretch of desert does not get a
# label at continent zoom just because nothing is near it. (sitelinks at least, zoom)
ZOOM_FLOOR = [(20, 3.0), (10, 4.0), (5, 5.0), (0, 6.0)]


# --- reading -------------------------------------------------------------------------------------

def ne_path(src: dict) -> Path:
    z = raw_file(src)
    return z.with_suffix("") / (z.stem + ".shp")


def text(v) -> str | None:
    """A shapefile text field; missing ones read as NaN."""
    return v if isinstance(v, str) and v else None


def read_natural_earth(src: dict, bbox, source: str, extent=None, equal_area: str = EQUAL_AREA) -> gpd.GeoDataFrame:
    """Terrain polygons touching `bbox`, with the share of their area inside `extent` (default: the
    bbox) and their `source` (manifest ID). Field names are upper-cased: the playas layer spells
    them in lower case. Areas in `equal_area` (the region's, gmba.py)."""
    ne = read_in_bbox(ne_path(src), bbox, encoding="utf-8")
    ne = ne.rename(columns={c: c.upper() for c in ne.columns if c != "geometry"})
    named = ne["NAME"].map(text).notna() | ne["WIKIDATAID"].map(text).notna()
    ne = ne[ne["FEATURECLA"].isin(NE_CLASSES) & named].reset_index(drop=True)
    ne["source"] = source
    ea = ne.geometry.to_crs(equal_area)
    inside = gpd.GeoSeries(ne.geometry.intersection(bbox_shape(bbox) if extent is None else extent), crs=ne.crs).to_crs(equal_area)
    ne["area_km2"] = ea.area / 1e6
    ne["inside"] = inside.area / ea.area
    return ne


def override_key(e: dict) -> tuple[str, str]:
    return ("natural_earth", str(e["ne_id"])) if "ne_id" in e else ("wikidata", e["wikidata"])


def read_overrides(path: Path = OVERRIDES) -> dict:
    """{section: {key: entry}}, keys as in feature_ids.csv; `same` is keyed on its Wikidata ID."""
    with path.open(encoding="utf-8") as f:
        o = yaml.safe_load(f) or {}
    out = {}
    for s in ("drop", "type", "name", "wikidata", "range", "coord", "hide_fact"):
        out[s] = {}
        for e in o.get(s) or []:
            if override_key(e) in out[s]:
                raise ValueError(f"terrain_overrides.yaml: two `{s}` entries for {override_key(e)}; make them one")
            out[s][override_key(e)] = e
    # Natural Earth's own name kept for an outline a reviewed `wikidata` entry links (owner's decision,
    # 2026-10-18): the entry is keyed on the outline and names no other name.
    for k, e in out["name"].items():
        if e.get("natural_earth_name") and (k[0] != "natural_earth" or "name" in e or k not in out["wikidata"]):
            raise ValueError(f"terrain_overrides.yaml: `natural_earth_name` for {k} needs an `ne_id` key, no `name`, "
                             f"and a `wikidata` entry linking that outline")
    out["same"] = {e["wikidata"]: e for e in o.get("same") or []}
    out["add"] = {}
    for e in o.get("add") or []:
        if e["wikidata"] in out["add"]:
            raise ValueError(f"terrain_overrides.yaml: two `add` entries for {e['wikidata']}; make them one")
        out["add"][e["wikidata"]] = e
    out["point_notes"] = {e["point"]: e["public_note"].strip() for e in o.get("drop") or [] if "point" in e}
    return out


def read_local_words(path: Path = LOCAL_WORDS) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f)["words"]


def plain(text: str) -> str:
    """Lower case without accents: "Kavīr-e Namak" -> "kavir-e namak"."""
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)).lower()


def local_word_notes(name: str, words: list[dict]) -> list[str]:
    """The notes of the local words that appear in `name` as whole words, in the file's order."""
    tokens = set(re.findall(r"[a-z]+", plain(name)))
    return [w["note"] for w in words if tokens & set(w["match"])]


def ne_key(row) -> tuple[str, str]:
    return ("natural_earth", str(int(row.NE_ID)))


def outlined(region: dict, sources: dict, overrides: dict) -> gpd.GeoDataFrame:
    """Every outline the region draws, from each of its NE_LAYERS."""
    ids = [region["terrain"][k] for k in NE_LAYERS if k in region["terrain"]]
    land = focus(region)
    ea = region.get("equal_area", EQUAL_AREA)
    ne = gpd.pd.concat([read_natural_earth(sources[i], region["bbox"], i, land, ea) for i in ids], ignore_index=True)
    # Reviewed corrections of Natural Earth's Wikidata links.
    fixes = [overrides["wikidata"].get(ne_key(r)) for r in ne.itertuples()]
    ne["WIKIDATAID"] = [f["wikidata"] if f else q for f, q in zip(fixes, ne["WIKIDATAID"])]
    dropped = [ne_key(r) in overrides["drop"] for r in ne.itertuples()]
    keep = (ne["inside"] >= MIN_INSIDE) & ~gpd.pd.Series(dropped, index=ne.index)
    return ne[keep].reset_index(drop=True)


def one_per_item(ne: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """One row per Wikidata item. Natural Earth sometimes outlines one item in several parts of one
    layer (Makgadikgadi Pans: Sua Pan and Ntwetwe Pan in the playas layer); they become one row whose
    NE_IDS lists every part. An item outlined in both layers needs a reviewed choice (a `drop` entry
    in terrain_overrides.yaml), so it stops the build. Rows without a Wikidata ID stay as they are."""
    ne = ne.copy()
    ne["NE_IDS"] = [[int(i)] for i in ne["NE_ID"]]
    q = ne["WIKIDATAID"].map(text)
    rows = [r for _, r in ne[q.isna()].iterrows()]
    for qid, part in ne[q.notna()].groupby(q[q.notna()], sort=False):
        if len(part) == 1:
            rows.append(part.iloc[0])
            continue
        layers = sorted(set(part["source"]))
        if len(layers) > 1:
            raise ValueError(f"{qid} ({part['NAME'].iloc[0]}) is outlined in {layers}: NE_IDs "
                             f"{sorted(int(i) for i in part['NE_ID'])}. Keep one layer's outline: add a "
                             f"`drop` entry to terrain_overrides.yaml for the other.")
        part = part.sort_values("NE_ID")
        r = part.iloc[0].copy()
        r["geometry"] = shapely.union_all(part.geometry.values)
        r["NE_IDS"] = [int(i) for i in part["NE_ID"]]
        r["area_km2"] = part["area_km2"].sum()
        r["inside"] = (part["inside"] * part["area_km2"]).sum() / r["area_km2"]
        rows.append(r)
    return gpd.GeoDataFrame(rows, crs=ne.crs).reset_index(drop=True)


def wanted_qids(snapshot: str) -> list[str]:
    """Wikidata IDs of every outline drawn by the regions using the snapshot `snapshot` (manifest
    ID), and of the items terrain_overrides.yaml adds to them (`add`). Called by
    pipeline/sources/wikidata.py."""
    with REGIONS.open(encoding="utf-8") as f:
        regions = yaml.safe_load(f)["regions"]
    src, overrides = manifest(), read_overrides()
    qids = set()
    for name, r in regions.items():
        if r.get("terrain", {}).get("wikidata") == snapshot:
            ne = outlined({"id": name, **r}, src, overrides)
            qids |= {q for q in ne["WIKIDATAID"] if isinstance(q, str) and q}
            qids |= {q for q, e in overrides["add"].items() if e["region"] == name}
    return sorted(qids, key=lambda q: int(q[1:]))


def read_wikidata(src: dict) -> dict:
    from pipeline.sources.wikidata import english_from_mul

    with raw_file(src).open(encoding="utf-8") as f:
        return english_from_mul(json.load(f))


# --- building ------------------------------------------------------------------------------------

def label(it: dict | None) -> str | None:
    labels = (it or {}).get("labels") or {}
    return labels.get("en") or labels.get("fr")


def capitalised(name: str | None) -> str | None:
    """Wikidata's French labels start in lower case ("plaine de Mornag"); map names do not."""
    return name[:1].upper() + name[1:] if name else name


def ranges_by(region: dict) -> tuple[dict, dict]:
    """The region's GMBA ranges by Wikidata ID and by GMBA ID: {source ID: internal ID}."""
    path = OUT / region["id"] / "mountains.json"
    if not path.exists():
        raise FileNotFoundError(f"{path} missing: run `python -m pipeline.features.gmba {region['id']}` first")
    with path.open(encoding="utf-8") as f:
        feats = [x for x in json.load(f)["features"] if x.get("in_region") and x["type"] == "mountain_range"]
    by_wd = {x["source_ids"]["wikidata"]: x["id"] for x in feats if x["source_ids"].get("wikidata")}
    by_gmba = {x["source_ids"]["gmba"]: x["id"] for x in feats if x["source_ids"].get("gmba")}
    return by_wd, by_gmba


def fixed(overrides: dict, section: str, keys: list) -> dict | None:
    return next((overrides[section][k] for k in keys if k in overrides[section]), None)


def kept_names(names: dict, rename: dict | None) -> dict:
    """A feature's names without those a `name` entry's `drop_langs` leaves out: wrong names in
    those languages, Natural Earth's or Wikidata's (Sechura's Portuguese label is the Nazca
    Desert's)."""
    drop = set((rename or {}).get("drop_langs", []))
    return {lang: n for lang, n in names.items() if lang not in drop}


def real_wikipedias(it: dict) -> int:
    """Wikipedias with an article on the item, not counting BOT_WIKIPEDIAS."""
    return sum(w not in BOT_WIKIPEDIAS for w in it["wikipedias"])


def zoom_floor(sitelinks: int) -> float:
    return next(z for n, z in ZOOM_FLOOR if sitelinks >= n)


def wikidata_type(it: dict) -> str | None:
    classes = set(it.get("instance_of") or [])
    return next((t for q, t in TYPE_ORDER if q in classes), None)


def facts(it: dict) -> dict:
    """Stated area and elevation. Chotts lie below sea level (Chott Melrhir -35 m), so a negative
    elevation is kept; only 0, Wikidata's usual placeholder, is left out. An area must be positive."""
    out = {}
    for key, ok in (("area_km2", lambda v: v > 0), ("elevation_m", lambda v: v != 0)):
        vals = [v for v in it.get(key) or [] if ok(v)]
        if vals:
            out[key] = [{"value": round(v), "source": "wikidata", "note": "stated"} for v in vals]
    return out


def hide_facts(f: dict, entry: dict) -> None:
    """Leave out the stated values a reviewed `hide_fact` entry names. A value it names that the
    feature no longer has (the item changed since the review) stops the build: the entry needs a
    fresh look. The mapped area is ours, computed from the outline, and is never hidden."""
    for key, values in entry["hide"].items():
        if key == "mapped_area_km2":
            raise ValueError(f"terrain_overrides.yaml hides {f['name']}'s mapped area, which is computed, not stated")
        stated = [x["value"] for x in f["facts"].get(key, [])]
        stale = [v for v in values if v not in stated]
        if stale:
            raise ValueError(f"terrain_overrides.yaml hides {key} {stale} of {f['name']}, which it no longer "
                             f"states ({stated}): review the `hide_fact` entry")
        kept = [x for x in f["facts"][key] if x["value"] not in values]
        if kept:
            f["facts"][key] = kept
        else:
            del f["facts"][key]


def build(region: dict, id_file: Path = ID_FILE, overrides_file: Path = OVERRIDES) -> dict:
    cfg = region["terrain"]
    src = manifest()
    overrides = read_overrides(overrides_file)
    words = read_local_words()
    snap = read_wikidata(src[cfg["wikidata"]])
    items = {it["qid"]: it for it in snap["items"]}
    others = snap.get("others", {})
    bbox = region["bbox"]
    land = focus(region)
    if land is not None:
        shapely.prepare(land)

    min_wp = cfg.get("min_wikipedias", 0)
    if min_wp and not all("wikipedias" in it for it in items.values()):
        raise ValueError(f"{cfg['wikidata']} predates `wikipedias`, which min_wikipedias needs: delete "
                         f"{raw_file(src[cfg['wikidata']])} and run pipeline/sources/fetch.py {cfg['wikidata']}")
    ne = one_per_item(outlined(region, src, overrides))
    missing = [q for q in ne["WIKIDATAID"] if isinstance(q, str) and q and q not in items]
    if missing:
        raise ValueError(f"Wikidata snapshot lacks {missing}: delete {raw_file(src[cfg['wikidata']])} and run "
                         f"pipeline/sources/fetch.py {cfg['wikidata']}")
    # An item with neither a class nor a label is almost always a redirect to another item (the
    # query does not follow redirects): Natural Earth's Libyan Plateau pointed at one.
    blank = [q for q in ne["WIKIDATAID"] if isinstance(q, str) and q
             and not items[q].get("instance_of") and not items[q].get("labels")]
    if blank:
        raise ValueError(f"Wikidata items {blank} have no class and no label, likely redirects: add a `wikidata` "
                         f"entry to terrain_overrides.yaml naming the item they redirect to")
    added = {q for q, e in overrides["add"].items() if e["region"] == region["id"]}
    if added - items.keys():
        raise ValueError(f"Wikidata snapshot lacks {sorted(added - items.keys())}, added in terrain_overrides.yaml: "
                         f"delete {raw_file(src[cfg['wikidata']])} and run pipeline/sources/fetch.py {cfg['wikidata']}")
    range_by_wd, range_by_gmba = ranges_by(region)

    same = {e["ne_id"]: q for q, e in overrides["same"].items()}
    feats = []
    for row in ne.itertuples():
        q = text(row.WIKIDATAID)
        it = items.get(q, {}) if q else {}
        ne_id = int(row.NE_ID)
        keys = [("wikidata", q)] * bool(q) + [("natural_earth", str(i)) for i in row.NE_IDS]
        also = items.get(same.get(ne_id), {})
        if also and not q:  # a reviewed match for an outline without a Wikidata item: it is that item
            q, it = also["qid"], also
            keys.insert(0, ("wikidata", q))
        elif also:  # a reviewed duplicate: its names fill gaps, its sitelinks count
            keys.append(("wikidata", also["qid"]))
            it = {**it, "labels": {**also.get("labels", {}), **it.get("labels", {})},
                  "sitelinks": max(it.get("sitelinks", 0), also.get("sitelinks", 0))}
        fix = fixed(overrides, "type", keys)
        rename = fixed(overrides, "name", keys)
        kind = fix["type"] if fix else wikidata_type(it) or NE_CLASSES[row.FEATURECLA]
        geom = shapely.set_precision(row.geometry.simplify(SIMPLIFY_DEG, preserve_topology=True), 10 ** -COORD_DIGITS)
        names = {lang: text(getattr(row, f"NAME_{lang.upper()}", None)) for lang in LANGS}
        names = {lang: n for lang, n in names.items() if n}
        feats.append({
            "keys": keys,
            "wikidata": q, "ne_id": ne_id, "geonames": (it.get("geonames") or [None])[0],
            "type": kind, "name": (rename or {}).get("name") or capitalised(
                (None if (rename or {}).get("natural_earth_name") else label(it)) or text(row.NAME_EN) or text(row.NAME)),
            # Natural Earth's own name kept (`natural_earth_name`) is the English name too.
            "names": kept_names({**names, **(it.get("labels") or {}),
                                 **({"en": text(row.NAME_EN) or text(row.NAME)} if (rename or {}).get("natural_earth_name") else {})},
                                rename),
            "outline": geom, "outline_source": row.source, "background": q in BACKGROUND,
            # Label inside the part of the outline on the map (only ~27% of the Sahara is; the Polar Plateau
            # reaches the pole, past the map's edge at 85.05 S).
            "label": label_point(drawable(geom.intersection(bbox_shape(bbox)))),
            "facts": {"mapped_area_km2": [{"value": round(row.area_km2), "source": "computed",
                                           "note": f"whole Natural Earth outline, equal-area "
                                                   f"{region.get('equal_area', EQUAL_AREA)}"}],
                      **facts(it)},
            "inside": round(float(row.inside), 2),
            "it": it, "type_fix": fix,
        })
    drawn = {k[1] for f in feats for k in f["keys"] if k[0] == "wikidata"}
    too_few = []  # points left out by min_wikipedias alone, for the stats
    beyond = []  # points south of the map's edge at 85.05 S (Antarctica), for the stats

    for q, it in items.items():
        keys = [("wikidata", q)]
        if (q in drawn or q in overrides["same"] or fixed(overrides, "drop", keys)
                or it.get("sitelinks", 0) < MIN_SITELINKS or not it.get("coords")):
            continue
        fix = fixed(overrides, "type", keys)
        rename = fixed(overrides, "name", keys)
        kind = fix["type"] if fix else wikidata_type(it)
        moved = fixed(overrides, "coord", keys)
        coord = moved["coord"] if moved else it["coords"][0]
        if not kind or not in_bbox(*coord, bbox):
            continue
        if land is not None and not shapely.dwithin(land, shapely.Point(coord), FOCUS_REACH_DEG):
            continue
        if min_wp and real_wikipedias(it) < min_wp:
            too_few.append(q)
            continue
        if not drawable_point(*coord):
            beyond.append(q)  # a point feature is its label: the map cannot put it there
            continue
        feats.append({
            "keys": keys, "wikidata": q, "ne_id": None, "geonames": (it.get("geonames") or [None])[0],
            "type": kind, "name": (rename or {}).get("name") or capitalised(label(it)),
            "names": kept_names(it.get("labels") or {}, rename),
            "outline": None, "outline_source": None, "background": False,
            "label": [round(c, COORD_DIGITS) for c in coord],
            "facts": facts(it), "it": it, "type_fix": fix, "coord_fix": moved,
        })
    feats = [f for f in feats if f["name"]]
    # An item added by a reviewed entry is there to be drawn: one that is not (no type, no coordinate,
    # off the map's land, too few articles, no name) needs the entry looked at again.
    lost = added - {k[1] for f in feats for k in f["keys"] if k[0] == "wikidata"}
    if lost:
        raise ValueError(f"terrain_overrides.yaml adds {sorted(lost)} to {region['id']}, but they are not drawn: "
                         f"each needs a type (a `type` entry if Wikidata's class is none of ours), a coordinate "
                         f"on the map's land, {MIN_SITELINKS} sitelinks and a name")
    for f in feats:
        f["fact_fix"] = fixed(overrides, "hide_fact", f["keys"])
        if f["fact_fix"]:
            hide_facts(f, f["fact_fix"])

    for f in feats:
        link = fixed(overrides, "range", f["keys"])
        wds = [k[1] for k in f["keys"] if k[0] == "wikidata"]
        f["range"] = (range_by_gmba.get(link["gmba"]) if link
                      else next((range_by_wd[q] for q in wds if q in range_by_wd), None))
        if link and not f["range"]:
            raise ValueError(f"terrain_overrides.yaml links {f['name']} to GMBA {link['gmba']}, not a range of this region")

    # Reviewed merges (`same`, corrected Wikidata links) may join features that had IDs of their own.
    reviewed = frozenset({("wikidata", q) for q in overrides["same"]}
                         | {("wikidata", e["wikidata"]) for e in overrides["wikidata"].values()})
    # An outline relinked away from the feature it was filed under (`apart`) is filed anew under
    # `natural_earth_apart`, so it gets an ID of its own and the feature keeps its ID (ADR 0004).
    apart = {k for k, e in overrides["wikidata"].items() if e.get("apart")}
    filed = [[(f"{s}_apart", i) if (s, i) in apart else (s, i) for s, i in f["keys"]] for f in feats]
    for f, i in zip(feats, assign_linked(filed, id_file, may_merge=reviewed)):
        f["id"] = i
    # Parent: a background region whose outline contains the feature's label point.
    for f in feats:
        f["parent"] = next((b["id"] for b in feats if b["background"] and b is not f
                            and b["outline"].contains(shapely.Point(f["label"]))), None)
    fg = [f for f in feats if not f["background"]]
    sitelinks = [f["it"].get("sitelinks", 0) for f in fg]
    zooms = min_zooms([f["label"] for f in fg], sitelinks, LABEL_SPACING_PX, [zoom_floor(n) for n in sitelinks],
                      hold=True)
    for f, z in zip(fg, zooms):
        f["min_zoom"] = z

    def country(q: str) -> str:
        return label(others.get(q)) or q

    index, features = [], []
    for f in sorted(feats, key=lambda f: f["id"]):
        it = f["it"]
        note = []
        if f["outline"] is not None and f["type"] in LAKE_TYPES:
            note.append(f"Approximate extent: Natural Earth's small-scale outline of the {LAKE_TYPES[f['type']]}.")
        elif f["outline"] is not None:
            note.append("Approximate extent: Natural Earth outline. Plateaus, plains and deserts have no agreed "
                        "boundaries.")
            if f["inside"] < 1:
                note.append(f"About {round(100 * f['inside'])}% of it lies inside this map.")
        elif f["wikidata"] in overrides["point_notes"]:
            note.append(overrides["point_notes"][f["wikidata"]])
        elif f["type"] in LAKE_TYPES:
            note.append(f"Shown by location only: no outline of this {LAKE_TYPES[f['type']]} in the sources used so far.")
        else:
            note.append("No agreed boundary and no open outline exists, so only its location is shown.")
        if f["type_fix"]:
            note.append(f["type_fix"]["public_note"])
        if f.get("coord_fix"):
            note.append(f["coord_fix"]["public_note"].strip())
        if f["fact_fix"]:
            note.append(" ".join(f["fact_fix"]["public_note"].split()))
        note += local_word_notes(f["name"], words)
        where = f["outline"] if f["outline"] is not None else shapely.Point(f["label"])
        index.append({
            "id": f["id"],
            "type": f["type"],
            "name": f["name"],
            "names": {lang: f["names"][lang] for lang in LANGS if lang in f["names"]},
            "parent": f["parent"],
            "children": sorted(c["id"] for c in feats if c["parent"] == f["id"]),
            "outline": f["outline"] is not None,
            "outline_source": f["outline_source"],
            "background": f["background"],
            "label": f["label"],
            "min_zoom": f.get("min_zoom"),
            "facts": f["facts"],
            # South of 60 S the country is Antarctica, whatever Wikidata says, and the claims are noted
            # (docs/naming.md, ADR 0016).
            "countries": naming.antarctic_countries(where)
                         or naming.countries([country(q) for q in it.get("countries") or []], where),
            **({"claims": c} if (c := naming.claims(where) + naming.antarctic_claims(where)) else {}),
            "sitelinks": it.get("sitelinks", 0),
            "source_ids": {"wikidata": f["wikidata"], "ne": f["ne_id"], "geonames": f["geonames"]},
            "range": f["range"],
            "note": " ".join(note),
        })
        if f["outline"] is not None:
            features.append({"type": "Feature", "properties": {"id": f["id"], "background": f["background"]},
                             "geometry": mapping(drawable(f["outline"]))})

    return {
        "region": region["id"],
        "rule": {
            "outlines": f"Natural Earth region polygons and playas with at least {MIN_INSIDE:.0%} of their area "
                        "in the extent",
            "points": f"Wikidata items of the snapshot's classes in the extent, at least {MIN_SITELINKS} sitelinks"
                      + (f", and an article in at least {min_wp} Wikipedia{'s' * (min_wp > 1)} other than "
                         f"{', '.join(sorted(BOT_WIKIPEDIAS))} (bot-made)" if min_wp else ""),
            "type": "most specific Wikidata class, else Natural Earth's class; terrain_overrides.yaml wins",
        },
        "sources": {s: {"manifest_id": s, "sha256": file_sha256(raw_file(src[s])),
                        "fetched": str(src[s].get("fetched"))}
                    for s in [cfg[k] for k in NE_LAYERS if k in cfg] + [cfg["wikidata"]]},
        **({"note": " ".join(cfg["note"].split())} if cfg.get("note") else {}),
        "stats": {"features": len(index), "outlined": len(features),
                  "points": len(index) - len(features), "also_ranges": sum(bool(f["range"]) for f in index),
                  **({"points_left_out_few_wikipedias": sorted(too_few, key=lambda q: int(q[1:]))}
                     if min_wp else {}),
                  **({"points_beyond_map_edge": sorted(beyond, key=lambda q: int(q[1:]))} if beyond else {})},
        "features": index,
        "_geojson": {"type": "FeatureCollection", "features": features},
    }


def write(index: dict, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    geo = index.pop("_geojson")
    for name, data in (("terrain.json", index), ("terrain.geojson", geo)):
        with (out_dir / name).open("w", encoding="utf-8", newline="\n") as f:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            f.write("\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("region")
    args = ap.parse_args()
    region = load_region(args.region)
    index = build(region)
    out_dir = OUT / region["id"]
    write(index, out_dir)
    s = index["stats"]
    print(f"{region['id']}: {s['features']} terrain features ({s['outlined']} outlined, {s['points']} points) "
          f"-> {out_dir / 'terrain.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
