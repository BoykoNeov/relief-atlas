"""Named peaks for a region, and each range's highest point (ADR 0007).

Sources, as listed under `peaks` in pipeline/regions.yaml:
  GeoNames country dumps   points with feature code PK (peak), MT (mountain) or VLC (volcano); stated height
                           (`elevation`) and a model height (`dem`)
  Wikidata snapshot        items that are a mountain or summit (and, for Africa, a volcano); stated
                           height, sitelinks, labels
  Natural Earth            elevation points, the few peaks shown on overview maps

One peak can be in all three. Records are merged into one peak when:
  1. a Wikidata item names the GeoNames record (P1566), or Natural Earth names the Wikidata item;
  2. a record without a GeoNames ID lies near another peak with the same name (see `same_name`);
  3. peak_overrides.yaml says they are the same peak (duplicates the rules miss, checked by eye).
peak_overrides.yaml can also keep apart records that rule 1 joins (`not_same_peak`: Wikidata links
some items to a GeoNames record of another mountain with the same name, ADR 0011 stage 3).
Wikidata items whose GeoNames record is a hill, ridge or whole range are not peaks: GeoNames'
type codes are finer than Wikidata's "mountain", which bots applied to all of them.
A peak's name is the English label of its best-known Wikidata item, else GeoNames' name, else a
label in the Latin script, unless peak_overrides.yaml sets another of its sources' names (`set_name`),
or one of them without Wikipedia's qualifier ("Mount Blue (Maine)": Mount Blue; `trim`), or a
Russian label without its qualifier in the Latin script ("Большой (вулкан)": Bolshoy; `transliterate`).
A peak is drawn at its GeoNames record, unless peak_overrides.yaml names another of its records
(`draw_at`: GeoNames rounds some points to whole minutes). A `draw_at` entry for a Wikidata item
can name which of the item's points (`point`, counted from 1; the first if not given).
The height shown is a Wikidata item's, else GeoNames', else Natural Earth's (see `describe`), unless
peak_overrides.yaml names the record whose stated height to show (`show_height`: a merged one-article
bot item's height that Copernicus contradicts while another record's fits).

Only peaks inside the region's mountain outlines are kept (the region's map extent reaches far
beyond the ranges). "Highest point" of a range = the highest peak inside its outline that has
a stated height. Model heights are stored but not used for it.

Writes data/out/<region>/peaks.json, peaks_map.json, the slim part the app loads (`map_index`), and
peaks/<n>.json, the records the app fetches when a peak is clicked (`record_files`); `--map-only`
rewrites the last two from peaks.json without a rebuild. Needs the outlines from gmba.py first: the full GMBA outlines
(data/interim/<region>/mountains_full.geojson) where the map's are simplified, so a peak near a
range border is counted in the range GMBA puts it in.

Usage:
    uv run python -m pipeline.features.peaks atlas
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import math
import re
import shutil
import sys
import unicodedata
from collections import Counter
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
import yaml

from pipeline.config import INTERIM, OUT, RAW, drawable_point, load_region, read_in_bbox
from pipeline.features.ids import ID_FILE, assign_linked, read_ids

MANIFEST = Path(__file__).resolve().parents[1] / "sources" / "manifest.yaml"
OVERRIDES = Path(__file__).with_name("peak_overrides.yaml")
LANGS = ["en", "fr", "de", "es", "pt", "ru", "zh", "ar"]

GEONAMES_COLS = ["geonameid", "name", "asciiname", "alternatenames", "lat", "lon", "fclass", "fcode",
                 "cc", "cc2", "admin1", "admin2", "admin3", "admin4", "population", "elevation", "dem",
                 "timezone", "modified"]
# ADR 0007; MTS (range) and HLL (hill) are not peaks. VLC (volcano) added in ADR 0009: Kilimanjaro,
# Mount Cameroon and Teide are volcanoes in GeoNames, and their Wikidata items link to those records.
# CONE (volcanic cone) added in ADR 0012 stage 2: GeoNames files Lanín, Llaima, Villarrica, Láscar and
# Ol Doinyo Lengai as cones, and the Wikidata items linked to them were skipped as not peaks.
# A region's `extra_codes` adds codes for that map only: Antarctica's nunataks (NTK, ADR 0016), which
# Greenland and Norway also have, on maps reviewed without them.
PEAK_CODES = {"PK", "MT", "VLC", "CONE"}
VOLCANO_CLASSES = ["Q8072", "Q169358", "Q212057", "Q1330974", "Q1325302"]  # manifest wikidata_peaks_africa
KIND = {"PK": "peak", "MT": "mountain", "VLC": "volcano", "CONE": "volcano", "NTK": "nunatak", "Q8502": "mountain",
        "Q207326": "summit", "Q194408": "nunatak", **{q: "volcano" for q in VOLCANO_CLASSES}}
NO_DEM = -9999  # GeoNames: no model value

# Heights, in the order the display rule prefers them (ADR 0007).
HEIGHT_SOURCES = ["wikidata", "geonames", "natural_earth"]
# A stated height below this is a placeholder or unit mistake, and is rejected: GeoNames uses 0 for
# "unknown", and one Wikidata item says 2.498 m (km entered as m).
MIN_HEIGHT_M = 10

# Name matching for records without a GeoNames ID.
SAME_NAME_M = 3000       # same name after normalising, within this distance
SIMILAR_NAME_M = 1000    # or a similar name (spelling variant), within this distance
SIMILAR_RATIO = 0.75
GENERIC = {"jbel", "jebel", "djebel", "djbel", "jabal", "djabal", "adrar", "ighil", "mont", "monte",
           "mount", "koudiat", "kef", "mountain", "peak", "pic", "sommet", "tizi"}

# Map density: a peak appears at the first zoom where no more important peak is closer than
# SPACING_PX. Zooms are MapLibre's (512 px world at zoom 0).
ZOOM_MIN, ZOOM_MAX, ZOOM_STEP = 3.0, 13.0, 0.5
SPACING_PX = 36
WORLD_PX = 512
EARTH_M = 2 * math.pi * 6378137
TOP_PEAKS = 5  # highest peaks listed per range
# Natural Earth points are read by the region's extent, which reaches other continents' mountains
# (Asia's takes in Ethiopia); only points this near the region's ranges take part (ADR 0010).
# GeoNames and Wikidata records are read by country, which can reach other continents too (Europe's
# Spain has the Canaries, and Wikidata gives France items in Algeria); they all take part, but a
# reviewed pair found only in part is skipped when what was found lies this far from the ranges
# (ADR 0011).
REACH_DEG = 0.1


# --- reading -------------------------------------------------------------------------------------

def manifest() -> dict:
    with MANIFEST.open(encoding="utf-8") as f:
        return yaml.safe_load(f)["sources"]


def raw_file(src: dict) -> Path:
    return RAW / src["path"]


def read_geonames(sources: list[dict]) -> pd.DataFrame:
    """Terrain features (class T) from the GeoNames country dumps, indexed by geonameid."""
    frames = []
    for src in sources:
        z = raw_file(src)
        txt = z.with_suffix("") / (z.stem + ".txt")
        g = pd.read_csv(txt, sep="\t", header=None, names=GEONAMES_COLS, dtype=str,
                        keep_default_na=False, quoting=3, encoding="utf-8")
        frames.append(g[g["fclass"] == "T"])
    g = pd.concat(frames).drop_duplicates("geonameid").set_index("geonameid")
    g["lon"] = g["lon"].astype(float)
    g["lat"] = g["lat"].astype(float)
    g["elevation"] = pd.to_numeric(g["elevation"], errors="coerce")
    g["dem"] = pd.to_numeric(g["dem"], errors="coerce").replace(NO_DEM, np.nan)
    return g


def read_wikidata(src: dict) -> list[dict]:
    from pipeline.sources.wikidata import english_from_mul

    with raw_file(src).open(encoding="utf-8") as f:
        return english_from_mul(json.load(f)["items"])


def read_natural_earth(src: dict, bbox) -> gpd.GeoDataFrame:
    z = raw_file(src)
    ne = read_in_bbox(z.with_suffix("") / (z.stem + ".shp"), bbox)
    return ne[ne["featurecla"] == "mountain"]


def is_a_peak(o: dict, key) -> set[str]:
    """GeoNames records that are single mountains though GeoNames files them under another code (a
    range, MTS), as peaks; their Wikidata items are then not skipped (ADR 0014, stage 5)."""
    keys = {key(e["key"]) for e in o.get("is_a_peak") or []}
    if bad := sorted(":".join(k) for k in keys if k[0] != "geonames"):
        raise ValueError(f"peak_overrides.yaml: `is_a_peak` is for GeoNames records only: {bad}")
    return {k[1] for k in keys}


def read_overrides(path: Path = OVERRIDES) -> dict:
    with path.open(encoding="utf-8") as f:
        o = yaml.safe_load(f) or {}
    key = lambda s: tuple(s.split(":", 1))  # noqa: E731
    names: dict[tuple, str] = {}
    trimmed: set[tuple] = set()
    transliterated: set[tuple] = set()
    for e in o.get("name") or []:
        if key(e["key"]) in names:
            raise ValueError(f"peak_overrides.yaml: two `name` entries for {e['key']}")
        names[key(e["key"])] = e["name"]
        if e.get("trim"):
            trimmed.add(key(e["key"]))
        if e.get("transliterate"):
            transliterated.add(key(e["key"]))
    # Which of a Wikidata item's points to draw at; an entry may be written twice (the Caucasus
    # and the Urals are reviewed on two maps), but not with two different points.
    draw_point: dict[tuple, int] = {}
    for e in o.get("draw_at") or []:
        k, n = key(e["key"]), int(e.get("point", 1))
        if n != 1 and k[0] != "wikidata":
            raise ValueError(f"peak_overrides.yaml: `point` is for Wikidata items only: {e['key']}")
        if draw_point.get(k, n) != n:
            raise ValueError(f"peak_overrides.yaml: `draw_at` {e['key']} with two different points")
        draw_point[k] = n
    return {
        "same_peak": [[key(k) for k in e["keys"]] for e in o.get("same_peak") or []],
        "not_same_peak": [[key(k) for k in e["keys"]] for e in o.get("not_same_peak") or []],
        "not_a_peak": {key(e["key"]) for e in o.get("not_a_peak") or []},
        "is_a_peak": is_a_peak(o, key),
        "draw_at": {key(e["key"]) for e in o.get("draw_at") or []},
        "draw_point": draw_point,
        "show_height": {key(e["key"]) for e in o.get("show_height") or []},
        "name": names,
        "name_trim": trimmed,
        "name_transliterate": transliterated,
    }


# --- matching ------------------------------------------------------------------------------------

def normalise(name: str | None) -> str:
    """Lower case, no accents or apostrophes, without generic words like Jbel or Adrar."""
    if not name:
        return ""
    s = unicodedata.normalize("NFKD", name)
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = re.sub(r"[’'`ʼ\-_.,()]", " ", s)
    words = [w for w in s.split() if w not in GENERIC]
    return " ".join(words)


def same_name(a: str, b: str, distance_m: float) -> bool:
    if not a or not b:
        return False
    if a == b:
        return distance_m <= SAME_NAME_M
    return distance_m <= SIMILAR_NAME_M and difflib.SequenceMatcher(None, a, b).ratio() >= SIMILAR_RATIO


def distance_m(a, b) -> float:
    """Great-circle distance between (lon, lat) points, in metres."""
    lon1, lat1, lon2, lat2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371008.8 * math.asin(math.sqrt(h))


class Groups:
    """Union-find over (source, id) keys. `apart`: pairs never joined directly."""

    def __init__(self, apart: set[frozenset] = frozenset()):
        self.parent: dict[tuple, tuple] = {}
        self.apart = apart

    def add(self, k):
        self.parent.setdefault(k, k)

    def find(self, k):
        while self.parent[k] != k:
            self.parent[k] = self.parent[self.parent[k]]
            k = self.parent[k]
        return k

    def union(self, a, b):
        if a in self.parent and b in self.parent and frozenset((a, b)) not in self.apart:
            self.parent[self.find(a)] = self.find(b)

    def groups(self) -> list[list[tuple]]:
        out: dict[tuple, list] = {}
        for k in self.parent:
            out.setdefault(self.find(k), []).append(k)
        return list(out.values())


def merge(gn: pd.DataFrame, wd: list[dict], ne: gpd.GeoDataFrame, overrides: dict,
          near=lambda xy: True, codes=PEAK_CODES) -> tuple[list[dict], dict]:
    """Merge the three sources into peak records. Returns (peaks, stats). `near([[lon, lat], ...])`:
    whether any of the points lies near the region's ranges. `codes`: GeoNames' codes for a peak."""
    peaks_gn = gn[gn["fcode"].isin(codes) | gn.index.isin(overrides.get("is_a_peak", set()))]
    wd_by = {it["qid"]: it for it in wd}
    ne_by = {int(r.ne_id): r for r in ne.itertuples()}
    stats = {"wikidata_not_peak": 0}

    skip = overrides["not_a_peak"]
    apart = overrides.get("not_same_peak", [])
    uf = Groups({frozenset((keys[0], k)) for keys in apart for k in keys[1:]})
    for g in peaks_gn.index:
        if ("geonames", g) not in skip:
            uf.add(("geonames", g))
    for q, it in wd_by.items():
        linked = [g for g in it["geonames"] if g in gn.index]
        if linked and not any(g in peaks_gn.index for g in linked):
            stats["wikidata_not_peak"] += 1  # GeoNames says hill, ridge, range...
            continue
        if ("wikidata", q) in skip:
            continue
        uf.add(("wikidata", q))
        for g in linked:
            uf.union(("wikidata", q), ("geonames", g))
    for n, r in ne_by.items():
        if ("ne", str(n)) in skip:
            continue
        uf.add(("ne", str(n)))
        if isinstance(r.wikidataid, str):
            uf.union(("ne", str(n)), ("wikidata", r.wikidataid))

    def where(key) -> list[list[float]]:
        src, i = key
        if src == "geonames":
            return [[float(gn.at[i, "lon"]), float(gn.at[i, "lat"])]]
        if src == "wikidata":
            return wd_by[i]["coords"]
        return [[ne_by[int(i)].geometry.x, ne_by[int(i)].geometry.y]]

    for keys in overrides["same_peak"]:
        missing = [k for k in keys if k not in uf.parent]
        if len(missing) == len(keys):
            continue  # a peak outside this region's sources
        if missing:
            found = [k for k in keys if k not in missing]
            if not any(near(where(k)) for k in found):
                continue  # a pair of another region, part of it in a dump this one loads (the Canaries in Spain's)
            raise ValueError(f"peak_overrides.yaml: {missing} of {keys} not found in the sources")
        for a, b in zip(keys, keys[1:]):
            uf.union(a, b)

    def record(keys):
        return describe(keys, peaks_gn, wd_by, ne_by, overrides.get("draw_at", set()),
                        overrides.get("draw_point", {}), overrides.get("show_height", set()))

    recs = [record(k) for k in uf.groups()]

    # Rule 2: a record without a GeoNames ID joins a nearby record with the same name.
    lonely = [r for r in recs if not r["source_ids"]["geonames"]]
    if lonely:
        pts = gpd.GeoSeries([shapely.Point(r["coord"]) for r in recs], crs="EPSG:4326").to_crs("EPSG:3857")
        tree = shapely.STRtree(pts.values)
        pos = {id(r): i for i, r in enumerate(recs)}
        for r in lonely:
            i = pos[id(r)]
            reach = SAME_NAME_M / math.cos(math.radians(r["coord"][1]))  # Mercator stretches distances
            for j in tree.query(pts.values[i], predicate="dwithin", distance=reach):
                o = recs[j]
                if j == i or o is r:
                    continue
                d = distance_m(r["coord"], o["coord"])
                if any(same_name(a, b, d) for a in r["match_names"] for b in o["match_names"]):
                    uf.union(r["keys"][0], o["keys"][0])
        recs = [record(k) for k in uf.groups()]
    # A pair kept apart must not end up joined through a third record.
    for keys in apart:
        for k in keys[1:]:
            if keys[0] in uf.parent and k in uf.parent and uf.find(keys[0]) == uf.find(k):
                raise ValueError(f"peak_overrides.yaml: not_same_peak {keys[0]} and {k} are still one peak "
                                 f"through other records")
    for r in recs:
        set_name(r, overrides.get("name", {}), peaks_gn, overrides.get("name_trim", set()),
                 overrides.get("name_transliterate", set()))
    return recs, stats


def capitalised(name: str | None) -> str | None:
    """Wikidata's French labels, and some English ones, start in lower case ("djebel Mghila",
    "piton Moustabismen"); map names do not (as terrain.py's `capitalised`). A name whose second
    letter is a capital keeps its lower-case prefix (eMpumalanga)."""
    if name and not name[1:2].isupper():
        name = name[:1].upper() + name[1:]
    return name


def without_qualifier(name: str) -> str | None:
    """A name without Wikipedia's qualifier at its end, "X, Y" (a comma and a space, all after the
    first comma: "Los Morretes, Tías (Lanzarote)") or "X (Y)", or None if it has none."""
    m = re.fullmatch(r"([^,()]+), .+|(.+?) \([^()]+\)", name)
    return (m.group(1) or m.group(2)).strip() if m else None


# English Wikipedia's romanization of Russian (WP:RUS), as the Latin names of Russian peaks in
# Wikidata mostly are (Kamenisty, Polovinny): "е" is "ye" at the start of a word and after a vowel
# or a sign, and "-ий" and "-ый" at the end of a word are "-y".
RUSSIAN_LATIN = dict(zip(
    "абвгдеёжзийклмнопрстуфхцчшщъыьэюя",
    ["a", "b", "v", "g", "d", "e", "yo", "zh", "z", "i", "y", "k", "l", "m", "n", "o", "p", "r", "s",
     "t", "u", "f", "kh", "ts", "ch", "sh", "shch", "", "y", "", "e", "yu", "ya"]))


def transliterated(name: str) -> str:
    """A Russian name in the Latin script by English Wikipedia's rules ("Тундровый": Tundrovy)."""
    name = re.sub(r"[иы]й(?![а-яё])", "ы", name, flags=re.IGNORECASE)   # -ий, -ый at the end of a word: -y
    out = []
    for i, c in enumerate(name):
        low = c.lower()
        latin = RUSSIAN_LATIN.get(low, c)
        if low == "е" and (i == 0 or not name[i - 1].isalpha() or name[i - 1].lower() in "аеёиоуыэюяъь"):
            latin = "ye"
        out.append(latin.capitalize() if c != low else latin)
    return "".join(out)


def set_name(rec: dict, names: dict, gn: pd.DataFrame, trimmed: set = frozenset(),
             transliterate: set = frozenset()) -> None:
    """A reviewed display name (peak_overrides.yaml `name`), set after matching so it cannot change
    which records merge. It must be a name one of the peak's own records gives (GeoNames name or
    alternate name, a Wikidata label, Natural Earth's names): the entry picks a name, it never
    makes one up. An entry with `trim: true` may instead give such a name without its qualifier
    (`without_qualifier`), where no record gives the bare name; one with `transliterate: true` a
    Russian label, without its qualifier, in the Latin script (`transliterated`), where no record
    spells it so."""
    hits = [(k, names[k]) for k in rec["keys"] if k in names]
    if not hits:
        return
    if len(hits) > 1:
        raise ValueError(f"peak_overrides.yaml: several `name` entries for one peak: {hits}")
    k, name = hits[0]
    given = set(rec["names"].values())
    for gid in (i for s, i in rec["keys"] if s == "geonames"):
        g = gn.loc[gid]
        given |= {g["name"], g["asciiname"], *g["alternatenames"].split(",")}
    if k in transliterate:
        russian = {without_qualifier(x) or x for x in given if x and re.search("[а-яё]", x, re.IGNORECASE)}
        if name not in {capitalised(transliterated(x)) for x in russian}:
            raise ValueError(f"peak_overrides.yaml: {name!r} (for {k[0]}:{k[1]}) is not a Russian name its "
                             f"sources give, in the Latin script")
    elif k in trimmed and name in given:
        print(f"  note: peak_overrides.yaml `trim` for {k[0]}:{k[1]} is no longer needed ({name!r} is given)")
    elif k in trimmed:
        cut = {without_qualifier(x) for x in given if x} - {None}
        if name not in cut | {capitalised(x) for x in cut}:   # map names start with a capital
            raise ValueError(f"peak_overrides.yaml: {name!r} (for {k[0]}:{k[1]}) is not a name its sources give "
                             f"without its qualifier")
    elif name not in given:
        raise ValueError(f"peak_overrides.yaml: {name!r} (for {k[0]}:{k[1]}) is not a name its sources give")
    if name == rec["name"]:
        print(f"  note: peak_overrides.yaml `name` for {k[0]}:{k[1]} is no longer needed ({name!r})")
    rec["name"] = name


def key_order(k):
    return (["geonames", "wikidata", "ne"].index(k[0]), k[1])


def latin(s: str) -> bool:
    """Whether every letter of `s` is in the Latin script."""
    return all(not c.isalpha() or "LATIN" in unicodedata.name(c, "") for c in s)


def wikimedia_label(s: str) -> bool:
    """A Wikimedia page title, not a name ("Category:Seespitz (Koralpe)", from Commons)."""
    return s.startswith("Category:")


def describe(keys, gn: pd.DataFrame, wd: dict, ne: dict, draw_at: set = frozenset(),
             draw_point: dict | None = None, show_height: set = frozenset()) -> dict:
    """One peak record from its merged source keys. `draw_at`: reviewed keys whose point is the
    peak's (peak_overrides.yaml); `draw_point`: which of a Wikidata item's points, from 1;
    `show_height`: reviewed keys whose stated height is shown first."""
    keys = sorted(keys, key=key_order)
    g_rows = gn.loc[[k[1] for k in keys if k[0] == "geonames"]]
    w_items = [wd[k[1]] for k in keys if k[0] == "wikidata"]
    n_rows = [ne[int(k[1])] for k in keys if k[0] == "ne"]

    # Primary record per source: GeoNames with a stated height first; Wikidata with most sitelinks.
    g = g_rows.sort_values("elevation", ascending=False, na_position="last").iloc[0] if len(g_rows) else None
    w = max(w_items, key=lambda it: (it["sitelinks"], -int(it["qid"][1:]))) if w_items else None
    n = n_rows[0] if n_rows else None

    at = [k for k in keys if k in draw_at]
    if len(at) > 1:
        raise ValueError(f"peak_overrides.yaml: several `draw_at` entries for one peak: {at}")
    if at:
        src, i = at[0]
        if src == "geonames":
            coord = [float(gn.at[i, "lon"]), float(gn.at[i, "lat"])]
        elif src == "wikidata":
            nth = (draw_point or {}).get(at[0], 1)
            if nth > len(wd[i]["coords"]):
                raise ValueError(f"peak_overrides.yaml: draw_at wikidata:{i} point {nth}, the item has "
                                 f"{len(wd[i]['coords'])}")
            coord = wd[i]["coords"][nth - 1]
        else:
            coord = [float(ne[int(i)].geometry.x), float(ne[int(i)].geometry.y)]
    elif g is not None:
        coord = [float(g["lon"]), float(g["lat"])]
    elif w is not None:
        coord = w["coords"][0]
    else:
        coord = [float(n.geometry.x), float(n.geometry.y)]

    names: dict[str, str] = {}
    for it in w_items:
        for lang, label in it["labels"].items():
            if not wikimedia_label(label):
                names.setdefault(lang, label)
    if n is not None:
        for lang in LANGS:
            v = getattr(n, f"name_{lang}", None)
            if isinstance(v, str) and v.strip():
                names.setdefault(lang, v.strip())
    # Without an English label, a label in the Latin script before one in another script: Reifhorn,
    # not its Chinese label, which the snapshot lists first (ADR 0011 stage 3); among them, in LANGS'
    # order, not in the order Wikidata lists them, which changes between snapshots.
    w_en = w["labels"].get("en") if w else None
    ordered = [names[lang] for lang in LANGS if lang in names] + [v for lang, v in names.items() if lang not in LANGS]
    name = (w_en if w_en and not wikimedia_label(w_en) else None) or (g["name"] if g is not None else None) \
        or names.get("en") or (n.name if n is not None and isinstance(n.name, str) else None) \
        or next((v for v in ordered if latin(v)), None) or next(iter(ordered), None)
    name = capitalised(name)

    heights, rejected = [], []
    for it in sorted(w_items, key=lambda it: (it is not w, it["qid"])):
        for v in sorted(set(it["heights_m"]), reverse=True):
            note = f"{it['qid']}, P2044 elevation above sea level"
            if v >= MIN_HEIGHT_M:
                heights.append({"value": round(v), "source": "wikidata", "note": note})
            else:
                rejected.append({"value": v, "source": "wikidata", "note": note})
    for gid, r in g_rows.iterrows():
        if pd.notna(r["elevation"]):
            h = {"value": int(r["elevation"]), "source": "geonames", "note": f"GeoNames {gid}, elevation"}
            (heights if h["value"] >= MIN_HEIGHT_M else rejected).append(h)
    for r in n_rows:
        if pd.notna(r.elevation):
            h = {"value": round(float(r.elevation)), "source": "natural_earth",
                 "note": f"Natural Earth elevation point {int(r.ne_id)}"}
            (heights if h["value"] >= MIN_HEIGHT_M else rejected).append(h)
    # Display order (ADR 0007): Wikidata, GeoNames, Natural Earth. Where merged Wikidata items
    # disagree, the value most records agree on comes first, then the best-known item's: a merged
    # bot item must not set the displayed height (Mount Speke: 4,890 m in its main item, 4,990 m
    # in a Cebuano bot item; Zerhoun: 1,118 m in one item and GeoNames, 1,025 m in the other).
    agree = Counter(h["value"] for h in heights)
    heights.sort(key=lambda h: (HEIGHT_SOURCES.index(h["source"]), -agree[h["value"]] if h["source"] == "wikidata" else 0))
    # A reviewed record's stated height first (`show_height`), where the rule above shows a merged
    # bot item's value that Copernicus contradicts and another record's fits.
    shown = [k for k in keys if k in show_height]
    if len(shown) > 1:
        raise ValueError(f"peak_overrides.yaml: several `show_height` entries for one peak: {shown}")
    if shown:
        src, i = shown[0]
        note = {"wikidata": f"{i}, P2044 elevation above sea level", "geonames": f"GeoNames {i}, elevation",
                "ne": f"Natural Earth elevation point {i}"}[src]
        first = next((h for h in heights if h["note"] == note), None)
        if first is None:
            raise ValueError(f"peak_overrides.yaml: show_height {src}:{i} has no stated height in this peak")
        heights.remove(first)
        heights.insert(0, first)

    model = None
    if g is not None and pd.notna(g["dem"]):
        model = {"value": int(g["dem"]), "source": "geonames_dem",
                 "note": "GeoNames dem: SRTM3 or GTOPO30 average around the point, not the summit"}

    match_names = {normalise(x) for x in [name, *(names.values()), *(g_rows["name"])] if x} - {""}
    return {
        "keys": keys,
        "name": name,
        "names": names,
        "kind": KIND.get(g["fcode"] if g is not None else (w["classes"][0] if w else ""), "mountain"),
        "coord": [round(coord[0], 5), round(coord[1], 5)],
        "heights": heights,
        "rejected_heights": rejected,
        "model_height": model,
        "sitelinks": max((it["sitelinks"] for it in w_items), default=0),
        "source_ids": {
            "geonames": int(g.name) if g is not None else None,
            "wikidata": w["qid"] if w else None,
            "ne": int(n.ne_id) if n is not None else None,
        },
        "match_names": match_names,
    }


# --- importance and map density -------------------------------------------------------------------

def importance(peak: dict) -> float:
    """How prominent a peak is, for map density and later difficulty tiers.

    Sitelinks (number of Wikipedias with an article) dominate; height and having a stated height
    break ties among the many peaks with one or no sitelink. Most single sitelinks are bot-made
    Cebuano/Swedish articles copied from GeoNames, so they count for little.
    """
    h = peak["heights"][0]["value"] if peak["heights"] else 0
    return round(2.0 * math.log2(1 + peak["sitelinks"]) + h / 1000 + (1.0 if peak["heights"] else 0.0), 3)


def min_zooms(coords: list, scores: list[float], spacing_px: float = SPACING_PX,
              floors: list[float] | None = None, hold: bool = False) -> list[float]:
    """First zoom at which each point is shown, so shown points stay `spacing_px` apart.

    `floors`: per point, the earliest zoom it may take. A point below its floor is not placed, so
    it cannot take the room of a more important point that is placed later.

    `hold`: a point past its floor, crowded out at this zoom but not at the next, keeps its room at
    this zoom, so a less important point near it cannot take it. Without it, the less important
    neighbour fills the gap one step before the crowding lets up, then crowds the better-known
    point out for several zooms more (Kyzyl Kum, ADR 0010 stage 5). A point crowded for longer
    holds nothing, so one blocked point does not empty the map around it.

    Zoom by zoom, points not yet shown are tried from most to least important; one is shown
    when no point already shown at this zoom is closer than SPACING_PX. A point shown at one
    zoom stays shown when zooming in. Points still crowded at ZOOM_MAX appear there anyway.
    """
    merc = gpd.GeoSeries([shapely.Point(c) for c in coords], crs="EPSG:4326").to_crs("EPSG:3857")
    xy = np.column_stack([merc.x, merc.y])
    order = sorted(range(len(coords)), key=lambda i: (-scores[i], i))
    result = [ZOOM_MAX] * len(coords)
    shown: list[int] = []
    for z in np.arange(ZOOM_MIN, ZOOM_MAX + ZOOM_STEP / 2, ZOOM_STEP):
        cell = spacing_px * EARTH_M / (WORLD_PX * 2 ** z)  # spacing in Mercator metres
        grid: dict[tuple[int, int], list[int]] = {}

        def put(i):
            grid.setdefault((int(xy[i, 0] // cell), int(xy[i, 1] // cell)), []).append(i)

        for i in shown:
            put(i)
        held: set[int] = set()
        for i in order:
            if result[i] < ZOOM_MAX or i in grid.get((int(xy[i, 0] // cell), int(xy[i, 1] // cell)), ()):
                continue
            if floors is not None and z < floors[i]:
                continue
            cx, cy = int(xy[i, 0] // cell), int(xy[i, 1] // cell)
            near = [j for dx in (-1, 0, 1) for dy in (-1, 0, 1) for j in grid.get((cx + dx, cy + dy), ())]
            if all(math.hypot(*(xy[j] - xy[i])) >= cell for j in near):
                result[i] = float(z)
                shown.append(i)
                put(i)
            elif hold and all(math.hypot(*(xy[j] - xy[i])) >= cell / 2 ** ZOOM_STEP
                              for j in near if j not in held):
                held.add(i)
                put(i)  # the grid is rebuilt at each zoom, so it holds the room at this zoom only
    return result


# --- build ---------------------------------------------------------------------------------------

def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def plain_key(k: tuple) -> tuple:
    """A merge key as the ID file names it."""
    return ("natural_earth" if k[0] == "ne" else k[0], k[1])


def apart_keys(recs: list[dict], not_same_peak: list[list[tuple]], known: dict) -> set[tuple]:
    """Keys to file anew in the ID file, under `<source>_apart`.

    A record kept apart from a wrong link (`not_same_peak`, every key after the first) is a feature of
    its own. Its keys in the ID file (its own, and those of records joined to it, such as its own
    Wikidata item) name the feature it was wrongly part of, which keeps that ID (ADR 0011 stage 3).
    A key already filed under another feature's ID was never part of the keeper's feature and keeps
    its own (Zwölferkogel, kept apart from Elferkogel, ADR 0011 stage 4).
    `known`: the ID file as read_ids gives it.
    """
    keeper = {k: known.get(plain_key(keys[0])) for keys in not_same_peak for k in keys[1:]}

    def was_part(k):
        return known.get(plain_key(k)) in (keeper[k], None)

    moved = set()
    for r in recs:
        for old in {keeper[k] for k in r["keys"] if k in keeper and was_part(k)}:
            moved |= {k for k in r["keys"] if (k in keeper and was_part(k))
                      or (old and known.get(plain_key(k)) == old)}
    return moved


def id_key(k: tuple, moved: set[tuple]) -> tuple:
    """A merge key as it is filed in the ID file; `moved` from apart_keys."""
    return (plain_key(k)[0] + "_apart" * (k in moved), k[1])


def build(region: dict, id_file: Path = ID_FILE, overrides_file: Path = OVERRIDES) -> dict:
    cfg = region["peaks"]
    src = manifest()
    gn_srcs = [src[s] for s in cfg["geonames"]]
    full = INTERIM / region["id"] / "mountains_full.geojson"
    outlines = gpd.read_file(full if full.exists() else OUT / region["id"] / "mountains.geojson").set_index("id")
    with (OUT / region["id"] / "mountains.json").open(encoding="utf-8") as f:
        feats = json.load(f)["features"]
    parent = {m["id"]: m["parent"] for m in feats}
    # SOIUSA's Alpine units (ADR 0018) hang under GMBA ranges but can reach beyond them.
    finer = {m["id"] for m in feats if m["source_ids"].get("soiusa")}
    # The region's top ranges (one, or Africa and the island groups): their union is the area peaks are kept
    # in, with the SOIUSA outlines, so a peak in an overhang outside every GMBA outline is kept.
    root = shapely.union_all(outlines.loc[[i for i in outlines.index
                                           if parent[i] not in outlines.index or i in finer]].geometry.values)
    if cfg.get("keep") == "focus":
        # Peaks anywhere on the focus land, not only in the ranges (Antarctica: Natural Earth's few range
        # outlines leave most of it out; ADR 0016).
        from pipeline.features.focus import focus  # here: focus.py imports this module

        root = shapely.union_all([root, focus(region)])
    elif cfg.get("keep"):
        raise ValueError(f"peaks: keep must be 'focus', not {cfg['keep']!r}")

    shapely.prepare(root)
    gn = read_geonames(gn_srcs)
    wd = read_wikidata(src[cfg["wikidata"]])
    ne = read_natural_earth(src[cfg["natural_earth"]], region["bbox"])
    ne = ne[shapely.dwithin(root, ne.geometry.values, REACH_DEG)]
    overrides = read_overrides(overrides_file)
    near = lambda xy: bool(shapely.dwithin(root, shapely.points(xy), REACH_DEG).any())  # noqa: E731
    recs, stats = merge(gn, wd, ne, overrides, near, PEAK_CODES | set(cfg.get("extra_codes", [])))

    pts = gpd.GeoSeries([shapely.Point(r["coord"]) for r in recs], crs="EPSG:4326")
    inside = pts.within(root).values
    recs = [r for r, k in zip(recs, inside) if k]
    pts = pts[inside].reset_index(drop=True)

    moved = apart_keys(recs, overrides["not_same_peak"], read_ids(id_file))
    reviewed = frozenset(id_key(k, moved) for keys in overrides["same_peak"] for k in keys)
    ids = assign_linked([[id_key(k, moved) for k in r["keys"]] for r in recs], id_file, may_merge=reviewed)
    for r, i in zip(recs, ids):
        r["id"] = i

    # Which ranges contain each peak; the deepest one is its range.
    hits = gpd.sjoin(gpd.GeoDataFrame(geometry=pts), outlines[["level", "geometry"]].reset_index(),
                     predicate="within")
    contain: dict[int, list[tuple[int, str]]] = {}
    for p, rid, lvl in zip(hits.index, hits["id"], hits["level"]):
        contain.setdefault(p, []).append((lvl, rid))

    from pipeline.features.naming import name_notes  # here: naming imports this module

    scores = [importance(r) for r in recs]
    zooms = min_zooms([r["coord"] for r in recs], scores, hold=True)

    peaks = []
    for n, r in enumerate(recs):
        ranges = [rid for _, rid in sorted(contain.get(n, []))]
        peaks.append({
            "id": r["id"],
            "type": "peak",
            "name": r["name"],
            "names": r["names"],
            "kind": r["kind"],
            "coord": r["coord"],
            "range": own_range(ranges, finer, parent),
            "facts": {
                **({"height_m": r["heights"]} if r["heights"] else {}),
                **({"model_height_m": [r["model_height"]]} if r["model_height"] else {}),
            },
            "rejected": [{"fact": "height_m", **h, "reason": f"below {MIN_HEIGHT_M} m: placeholder or unit mistake"}
                         for h in r["rejected_heights"]],
            "sitelinks": r["sitelinks"],
            "importance": scores[n],
            "min_zoom": zooms[n],
            "source_ids": r["source_ids"],
            **({"notes": nn} if (nn := name_notes([r["source_ids"]["wikidata"]])) else {}),
            "_ranges": ranges,
        })
    peaks.sort(key=lambda p: p["id"])

    by_range: dict[str, list[dict]] = {rid: [] for rid in outlines.index}
    for p in peaks:
        for rid in p.pop("_ranges"):
            by_range[rid].append(p)
    ranges = {}
    for rid in sorted(by_range):
        stated = sorted((p for p in by_range[rid] if "height_m" in p["facts"]),
                        key=lambda p: (-p["facts"]["height_m"][0]["value"], -p["sitelinks"], p["id"]))
        top = [p["id"] for p in stated[:TOP_PEAKS]]
        ranges[rid] = {
            "peaks": len(by_range[rid]),
            "peaks_with_height": len(stated),
            "highest_point": top[0] if top else None,
            "highest_peaks": top,
        }

    return {
        "region": region["id"],
        "rule": {
            "highest_point": "highest peak inside the outline with a stated height (ADR 0007)",
            "height_order": HEIGHT_SOURCES,
        },
        "sources": {s: {"manifest_id": s, "sha256": file_sha256(raw_file(src[s])),
                        "fetched": str(src[s].get("fetched"))}
                    for s in [*cfg["geonames"], cfg["wikidata"], cfg["natural_earth"]]},
        "stats": stats | {"peaks": len(peaks)},
        **({"note": " ".join(cfg["note"].split())} if cfg.get("note") else {}),
        "ranges": ranges,
        "peaks": peaks,
    }


def own_range(ranges: list[str], finer: set[str], parent: dict[str, str | None]) -> str | None:
    """A peak's range, the end of its breadcrumb, among the `ranges` containing it (shallowest first): the
    deepest GMBA range, then the deepest SOIUSA unit (`finer`) under that range; with no GMBA range, the
    deepest SOIUSA unit (owner's decision 2026-11-29, ADR 0018). Without SOIUSA units, the deepest range."""
    def above(rid):  # the ranges above `rid`, nearest first
        while (rid := parent.get(rid)) is not None:
            yield rid

    gmba = [r for r in ranges if r not in finer]
    if not gmba:
        return ranges[-1] if ranges else None
    under = [r for r in ranges if r in finer and gmba[-1] in above(r)]
    return under[-1] if under else gmba[-1]


MAP_FIELDS = ["id", "lon", "lat", "min_zoom", "name", "height_m", "ref", "range"]


def map_index(index: dict) -> dict:
    """What the app loads (peaks_map.json; ADR 0010): Asia's peaks.json is 63 MB, mostly heights with
    their provenance. The map only needs each peak's place, first zoom and tooltip (its name, or the
    source ID naming an unnamed peak, and the displayed height) and the range it lies in, one array per
    peak in MAP_FIELDS order. Full records go along only for the peaks a range's panel lists: each
    range's highest peaks. Any other peak's record is fetched when it is clicked (record_files)."""
    listed = {i for r in index["ranges"].values() for i in r["highest_peaks"]}
    points = []
    for p in index["peaks"]:
        if not drawable_point(*p["coord"]):
            continue  # beyond the map's edge at 85.05 S (Antarctica, ADR 0016); still in the panel's lists
        h = p["facts"].get("height_m")
        g, w = p["source_ids"]["geonames"], p["source_ids"]["wikidata"]
        ref = None if p["name"] else f"GeoNames {g}" if g else f"Wikidata {w}" if w else "no source name"
        points.append([p["id"], *p["coord"], p["min_zoom"], p["name"], h[0]["value"] if h else None, ref, p["range"]])
    return {
        "region": index["region"],
        **({"note": index["note"]} if "note" in index else {}),
        "ranges": index["ranges"],
        "fields": MAP_FIELDS,
        "points": points,
        "peaks": [p for p in index["peaks"] if p["id"] in listed],
    }


RECORD_FILES = 256  # Asia's records come to about 240 KB a file


def record_file(peak_id: str) -> int:
    """Which of peaks/<n>.json holds a peak's record: its ID's number modulo RECORD_FILES, so the app
    finds the file from the ID alone (recordFile in app/src/data.ts)."""
    return int(peak_id[1:]) % RECORD_FILES


def record_files(index: dict) -> dict[int, list[dict]]:
    """Every peak's record, without its rejected candidates, by file (record_file). The app fetches
    one file when a peak is clicked, for the peak's panel."""
    files: dict[int, list[dict]] = {}
    for p in index["peaks"]:
        files.setdefault(record_file(p["id"]), []).append({k: v for k, v in p.items() if k != "rejected"})
    return files


def write(index: dict, out_dir: Path) -> None:
    """peaks.json, the full records; peaks_map.json, what the app loads (map_index); and peaks/, the
    records it fetches on a click (record_files), written afresh so no file of an earlier run stays."""
    out_dir.mkdir(parents=True, exist_ok=True)
    records = out_dir / "peaks"
    if records.exists():
        shutil.rmtree(records)
    records.mkdir()
    files = [(out_dir / "peaks.json", index), (out_dir / "peaks_map.json", map_index(index))]
    files += [(records / f"{n}.json", {"peaks": ps}) for n, ps in sorted(record_files(index).items())]
    for path, data in files:
        with path.open("w", encoding="utf-8", newline="\n") as f:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            f.write("\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("region")
    ap.add_argument("--map-only", action="store_true", help="only rewrite peaks_map.json from peaks.json")
    args = ap.parse_args()
    region = load_region(args.region)
    out_dir = OUT / region["id"]
    if args.map_only:
        with (out_dir / "peaks.json").open(encoding="utf-8") as f:
            index = json.load(f)
    else:
        index = build(region)
    write(index, out_dir)
    s = index["stats"]
    with_h = sum("height_m" in p["facts"] for p in index["peaks"])
    print(f"{region['id']}: {s['peaks']} peaks ({with_h} with a stated height) -> {out_dir / 'peaks.json'}")
    print(f"  skipped {s['wikidata_not_peak']} Wikidata items that GeoNames types as hill, ridge or range")
    return 0


if __name__ == "__main__":
    sys.exit(main())
