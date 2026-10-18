"""Rivers for a region (ADR 0006): Natural Earth lines, gap-filled from HydroRIVERS, facts from Wikidata.

Sources, as listed under `rivers` in pipeline/regions.yaml:
  Natural Earth rivers  the basis: named lines with a Wikidata ID. Every river touching the
                        region extent (its focus land, if it has one: focus.py) is drawn. One river can be several rows (Tajo and Tejo,
                        a lake centreline across a reservoir); rows are grouped by Wikidata ID.
                        `natural_earth` names one file or a list: Europe adds Natural Earth's
                        Europe supplement, whose lines were checked one by one (ADR 0011, stage 6),
                        North America and Oceania theirs (ADR 0014 stage 14, ADR 0015 stage 4).
  HydroRIVERS           only for the rivers in river_gapfill.yaml, traced from a hand-picked mouth
                        segment (see that file). Entries not yet `checked` are left out. Four entries
                        (`joins`) add a stretch to a Natural Earth line: the Paraguay's upper course,
                        the Kagera's first stretch below Lake Rweru, the St. Lawrence below Cornwall
                        and the Aras's upper course above the Akhurian's mouth.
  Wikidata snapshot     stated length, basin area, mouth, tributaries, countries, names.

Reviewed fixes to Natural Earth's lines (a wrong Wikidata link, a canal in the rivers layer, a piece
that is another river) live in river_overrides.yaml and are applied as the lines are read.

Lengths: Natural Earth lines are generalised and run short (Moulouya: 447 km drawn, 520 km
stated), so the length shown is Wikidata's; the drawn line's geodesic length is kept as
"mapped length" and shown when Wikidata has none.

Writes data/out/<region>/rivers.json (index) and rivers.geojson (lines, joined by `id`).

Usage:
    uv run python -m pipeline.features.rivers atlas [--preview W:/temp/claude/rivers]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pyogrio
import shapely
import yaml
from pyproj import Geod
from shapely.geometry import mapping
from shapely.ops import linemerge, nearest_points, substring

from pipeline.config import OUT, REGIONS, load_region, read_in_bbox
from pipeline.features import naming
from pipeline.features.focus import focus
from pipeline.features.ids import ID_FILE, assign_linked
from pipeline.features.peaks import file_sha256, manifest, raw_file

GAPFILL = Path(__file__).with_name("river_gapfill.yaml")
OVERRIDES = Path(__file__).with_name("river_overrides.yaml")
LANGS = ["en", "fr", "de", "es", "pt", "ru", "zh", "ar"]
GEOD = Geod(ellps="WGS84")

# "Intermittent River" is the Europe supplement's spelling of "River (Intermittent)".
NE_CLASSES = {"River", "Lake Centerline", "River (Intermittent)", "Lake Centerline (Intermittent)",
              "Intermittent River"}
# Map line width comes from a scale rank (CLAUDE.md: max(0.45, 1.5 - 0.11 x rank)). Natural Earth
# ranks its Maghreb rivers 8-9; gap-filled rivers are of the same class, so they get 9, and the
# min_zoom Natural Earth gives its rank-9 rivers (Moulouya: 7.1).
GAPFILL_RANK = 9
# An entry may give another `rank` (a main arm of a large river); it then gets the min_zoom Natural
# Earth gives that rank (measured on its African rivers, 2026-09-28: every river of a rank has one).
# Ranks 1-5 measured on the whole file (2026-10-06), for `rank` on split entries: almost every row of
# a rank has one min_zoom (rank 4: 76 of 82 rows; rank 5: 70 of 83).
RANK_MIN_ZOOM = {1: 2.0, 2: 2.1, 3: 3.0, 4: 4.0, 5: 4.7, 6: 5.0, 7: 6.0, 8: 7.0, 9: 7.1}
# Douglas-Peucker tolerance for traced HydroRIVERS lines: 0.005 deg gives a mean point spacing of
# 3.4 km, the same as Natural Earth's Maghreb rivers (measured 2026-09-27), so the two look alike.
SIMPLIFY_DEG = 0.005
MOUTH_REACH_DEG = 0.05  # a mouth segment this close to the focus land is on it (the sources' coasts differ)
SOURCE_REACH_KM = 5   # a recorded source point must lie this close to a segment of the basin
SNAP_KM = 10          # a tributary's end is joined to the drawn river it flows into, if this close
CUT_KM = 3            # a split's cut point must lie this close to the Natural Earth line
PIECE_KM = 3          # ... and its piece point this close to the piece it picks, and no closer to the rest
TOUCH_DEG = 0.001     # a supplement's unlinked rows of one name this close are one river (about 100 m)
COORD_DIGITS = 5
TOP_TRIBUTARIES = 12  # listed in the index per river; the rest are counted

# HydroSHEDS licence, Exhibit B (Technical Documentation v1.4, p. 29): must be shown with any
# product using the data. Carried in rivers.json so the app shows it next to gap-filled rivers.
HYDROSHEDS_STATEMENT = (
    "This product Relief Atlas incorporates data from the HydroSHEDS version 1 database which is "
    "© World Wildlife Fund, Inc. (2006-2022) and has been used herein under license. WWF has not "
    "evaluated the data as altered and incorporated within Relief Atlas, and therefore gives no "
    "warranty regarding its accuracy, completeness, currency or suitability for any particular purpose. "
    "Portions of the HydroSHEDS v1 database incorporate data which are the intellectual property rights "
    "of © USGS (2006-2008), NASA (2000-2005), ESRI (1992-1998), CIAT (2004-2006), UNEP-WCMC (1993), "
    "WWF (2004), Commonwealth of Australia (2007), and Her Royal Majesty and the British Crown and are "
    "used under license. The HydroSHEDS v1 database and more information are available at "
    "https://www.hydrosheds.org."
)
HYDRORIVERS_CITATION = (
    "Lehner, B., Grill G. (2013): Global river hydrography and network routing: baseline data and new "
    "approaches to study the world's large river systems. Hydrological Processes, 27(15): 2171-2186."
)


# --- reading -------------------------------------------------------------------------------------

def read_gapfill(path: Path = GAPFILL) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return (yaml.safe_load(f) or {}).get("rivers") or []


def ne_path(src: dict) -> Path:
    z = raw_file(src)
    return z.with_suffix("") / (z.stem + ".shp")


def read_overrides(path: Path = OVERRIDES) -> dict:
    """{section: {ne_id: entry}}; `split` maps an ne_id to its entries, in file order; `drawn_as` maps
    a Wikidata item to its entry."""
    with path.open(encoding="utf-8") as f:
        o = yaml.safe_load(f) or {}
    out = {s: {int(e["ne_id"]): e for e in o.get(s) or []} for s in ("wikidata", "drop")}
    out["split"] = {}
    for e in o.get("split") or []:
        out["split"].setdefault(int(e["ne_id"]), []).append(e)
    out["drawn_as"] = {e["wikidata"]: e for e in o.get("drawn_as") or []}
    out["hide_fact"] = {e["wikidata"]: e for e in o.get("hide_fact") or []}
    return out


def hide_facts(facts: dict, entry: dict, where: str) -> None:
    """Leave out the stated values a reviewed `hide_fact` entry names (the Baliem's 70 km; ADR 0015,
    stage 2), as terrain.py does. A value the item no longer states stops the build: the entry needs a
    fresh look. The drawn line's computed length is ours and is never hidden."""
    for key, values in entry["hide"].items():
        stated = [x["value"] for x in facts.get(key, []) if x["source"] == "wikidata"]
        if stale := [v for v in values if v not in stated]:
            raise ValueError(f"river_overrides.yaml hides {key} {stale} of {where}, which it no longer states "
                             f"({stated}): review the `hide_fact` entry")
        facts[key] = [x for x in facts[key] if not (x["source"] == "wikidata" and x["value"] in values)]
        if not facts[key]:
            del facts[key]


def _parts(geom) -> list:
    return [g for g in getattr(geom, "geoms", [geom]) if not g.is_empty]


def cut_piece(geom, entry: dict):
    """(rest, piece) of a Natural Earth line for one `split` entry of river_overrides.yaml. With `at`,
    the part nearest that point is cut there and the piece is the side passing `piece`; without it, the
    piece is the whole part passing `piece`. Stops when a point is not on the line, when a cut falls at
    a part's end, or when `piece` is near both sides, so a moved or redigitised line fails loudly."""
    parts, where = _parts(geom), f"river_overrides.yaml split {entry['ne_id']} ({entry['name']})"
    through = tuple(entry["piece"])
    if entry.get("at"):
        k = min(range(len(parts)), key=lambda i: parts[i].distance(shapely.Point(entry["at"])))
        part, d = parts[k], distance_km(parts[k], entry["at"])
        if d > CUT_KM:
            raise ValueError(f"{where}: cut point {entry['at']} is {d:.1f} km from the line")
        f = part.line_locate_point(shapely.Point(entry["at"]))
        sides = [substring(part, 0, f), substring(part, f, part.length)]
        if min(length_km(s) for s in sides) < 1:
            raise ValueError(f"{where}: cut point {entry['at']} is at an end of the line")
        candidates, others = sides, parts[:k] + parts[k + 1:]
    else:
        candidates, others = parts, []
    near = [distance_km(c, through) for c in candidates]
    i = min(range(len(candidates)), key=near.__getitem__)
    if near[i] > PIECE_KM or sum(d <= PIECE_KM for d in near) > 1:
        raise ValueError(f"{where}: piece point {list(through)} does not pick one piece "
                         f"({', '.join(f'{d:.1f}' for d in near)} km)")
    rest = others + [c for j, c in enumerate(candidates) if j != i]
    return (shapely.MultiLineString(rest) if len(rest) > 1 else rest[0] if rest else None), candidates[i]


def apply_splits(ne: gpd.GeoDataFrame, splits: dict) -> gpd.GeoDataFrame:
    """Cut the pieces of `split` entries off their Natural Earth rows. A piece becomes a row of its
    own river (`wikidata`), or is dropped (null). It keeps the row's scale rank and first zoom, so the
    map draws it as before, unless the entry gives a higher `rank` (ADR 0012, stage 11); never its
    names, and it claims no Natural Earth ID: the row keeps that (`piece_of` names it)."""
    ne = ne.assign(piece_of=0)
    if not splits:
        return ne
    names = [c for c in ne.columns if c == "name" or c.startswith("name_")]
    # The main file can give one ID to several rows (the Roper's two, ADR 0015 stage 2): an entry then
    # applies to the row its cut point (or, without one, its piece point) lies on, and to one row only.
    repeated = Counter(int(i) for i in ne["ne_id"])
    applied: Counter = Counter()
    rows, pieces = [], []
    for r in ne.to_dict("records"):
        geom = r["geometry"]
        for n, e in enumerate(splits.get(int(r["ne_id"]), [])):
            if repeated[int(r["ne_id"])] > 1:
                if geom is None or distance_km(geom, e.get("at") or e["piece"]) > CUT_KM:
                    continue
                applied[(int(r["ne_id"]), n)] += 1
            geom, piece = cut_piece(geom, e)
            rank = {}
            if e.get("rank") is not None:
                rank = dict(zip(("scalerank", "min_zoom"), lower_rank(e, r["scalerank"], "split")))
            if e["wikidata"]:
                pieces.append(r | {c: None for c in names} | rank | {"geometry": piece, "wikidataid": e["wikidata"],
                                                                       "piece_of": int(r["ne_id"])})
            if geom is None:
                break
        if geom is not None:
            rows.append(r | {"geometry": geom})
    for i, es in splits.items():
        for n, e in enumerate(es):
            if repeated[i] > 1 and applied[(i, n)] != 1:
                raise ValueError(f"river_overrides.yaml split {i} ({e['name']}): the ID has {repeated[i]} rows; "
                                 f"the entry's point lies on {applied[(i, n)]} of them, not one")
    return gpd.GeoDataFrame(rows + pieces, columns=ne.columns, geometry="geometry", crs=ne.crs)


def natural_earth_ids(cfg: dict) -> list[str]:
    """Manifest IDs of a region's Natural Earth river files: one, or a list (Europe adds Natural
    Earth's Europe supplement, ADR 0011 stage 6)."""
    ids = cfg["natural_earth"]
    return [ids] if isinstance(ids, str) else list(ids)


def read_natural_earth(src: dict | list[dict], bbox=None, overrides: dict | None = None) -> gpd.GeoDataFrame:
    """River lines of one Natural Earth file or several, with the reviewed fixes of
    river_overrides.yaml applied (the main file can repeat an `ne_id`: it gives a river and its
    intermittent stretch one ID, Amu Darya). Supplements, the files after the first, are made to key
    each row once (ADR 0014, stage 14), since the fixes and the feature IDs are keyed on `ne_id`:
    - Natural Earth's North America supplement reuses two IDs of the main file for other lines,
      unnamed and unlinked in both. A supplement row without a name or a link whose `ne_id` an earlier
      file has is left out (the main file's 1730008699 is the Thelon's head).
    - It also gives one ID to many rows of different rivers (618 IDs, 2,438 rows; 1159107059 is a
      Washita row and a Washita lake centreline, 1159107235 the Eno's and the Flat's). Each row of a
      supplement whose `ne_id` repeats in that file gets `ne_id` x 1000 + its order among those rows
      in the file (1, 2…), so 1159107235001 is a row of its own. Europe's supplement repeats none.
    - The Australia supplement gives its South Esk row the ID of the main file's South Esk row, a
      shorter line (ADR 0015, stage 4). A supplement row with a name or a link whose `ne_id` an earlier
      file has is numbered the same way (1746287225001), so the two rows are keyed apart."""
    o = read_overrides() if overrides is None else overrides
    parts, seen = [], set()
    for k, s in enumerate([src] if isinstance(src, dict) else src):
        p = (read_in_bbox(ne_path(s), bbox, encoding="utf-8", fid_as_index=True) if bbox
             else pyogrio.read_dataframe(ne_path(s), encoding="utf-8", fid_as_index=True))
        # The whole file's IDs, so a bbox read keys its rows as a full read does.
        whole = pyogrio.read_dataframe(ne_path(s), columns=["ne_id", "name", "wikidataid"], read_geometry=False,
                                       fid_as_index=True)
        ids = whole["ne_id"]
        if k:
            shared = ids.isin(seen)
            named = whole["name"].fillna("").ne("") | whole["wikidataid"].fillna("").ne("")
            p = p[~p.index.isin(ids.index[shared & ~named])].copy()
            rep = ids[ids.duplicated(keep=False) | ids.isin(ids[shared & named])]
            numbered = rep.astype("int64") * 1000 + rep.groupby(rep).cumcount() + 1
            at = p.index.isin(numbered.index)
            p.loc[at, "ne_id"] = numbered.loc[p.index[at]].to_numpy()
        seen |= set(ids)
        parts.append(p.assign(ne_file=k).reset_index(drop=True))
    ne = (gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), geometry="geometry", crs=parts[0].crs)
          if len(parts) > 1 else parts[0])
    # Rows without a geometry (19 in the North America supplement, a few named: Catawba, Berens) draw nothing.
    ne = ne[ne["featurecla"].isin(NE_CLASSES) & ~ne["ne_id"].astype(int).isin(o["drop"])
            & ~(ne.geometry.isna() | ne.geometry.is_empty)].reset_index(drop=True)
    fix = [o["wikidata"].get(int(i)) for i in ne["ne_id"]]
    ne["wikidataid"] = [(e["wikidata"] or None) if e else q for e, q in zip(fix, ne["wikidataid"])]
    for i, e in enumerate(fix):
        if e and e.get("rank") is not None:
            ne.loc[i, ["scalerank", "min_zoom"]] = lower_rank(e, ne.at[i, "scalerank"], "wikidata")
    return apply_splits(ne, o.get("split", {}))


def lower_rank(e: dict, line_rank: int, section: str) -> tuple[int, float]:
    """(scale rank, first zoom) for an entry's `rank`, which may only make a line or piece less
    important than Natural Earth ranks it (ADR 0012, stage 11)."""
    if e["rank"] <= line_rank or e["rank"] not in RANK_MIN_ZOOM:
        raise ValueError(f"river_overrides.yaml {section} {e['ne_id']} ({e['name']}): rank {e['rank']} "
                         f"must be a known rank, higher (less important) than its line's {line_rank}")
    return e["rank"], RANK_MIN_ZOOM[e["rank"]]


def read_wikidata(src: dict) -> dict:
    from pipeline.sources.wikidata import english_from_mul

    with raw_file(src).open(encoding="utf-8") as f:
        return english_from_mul(json.load(f))


def hydrorivers_ids(cfg: dict) -> list[str]:
    """Manifest IDs of a region's HydroRIVERS files: one (Africa) or a list (Asia spans four of
    HydroSHEDS' regions, ADR 0010). Empty for a region without."""
    ids = cfg.get("hydrorivers") or []
    return [ids] if isinstance(ids, str) else list(ids)


def hydrorivers_shp(src: dict) -> Path:
    return next(raw_file(src).with_suffix("").rglob("HydroRIVERS_*.shp"))


def read_hydrorivers(srcs: list[dict], bbox) -> gpd.GeoDataFrame:
    """The segments of every file in the extent, as one table. HydroSHEDS' regions split along
    drainage divides, so no river runs from one file into another, and each file numbers its segments
    from its own region code (Africa 1xxxxxxx, Asia 4xxxxxxx), so IDs do not repeat (checked)."""
    parts = [read_in_bbox(hydrorivers_shp(s), bbox) for s in srcs]
    segs = pd.concat(parts, ignore_index=True) if len(parts) > 1 else parts[0]
    if segs["HYRIV_ID"].duplicated().any():
        raise ValueError("HydroRIVERS files share segment IDs")
    return gpd.GeoDataFrame(segs, geometry="geometry").set_index("HYRIV_ID", drop=False)


def gapfill_in(region: dict, src: dict, entries: list[dict] | None = None) -> list[dict]:
    """The gap-fill entries of the region (the list covers every region): their mouth segment lies
    in its extent, and on its focus land if it has one (mouths_on_land). `src`: the manifest. Reads
    only HydroRIVERS' mouth segments there. None for a region without `hydrorivers`."""
    files = tuple(hydrorivers_shp(src[s]) for s in hydrorivers_ids(region["rivers"]))
    if not files:
        return []
    entries = read_gapfill() if entries is None else entries
    segs = mouth_segments(files, region["bbox"], {e["mouth"] for e in entries})
    return mouths_on_land([e for e in entries if e["mouth"] in segs.index], segs, region)


_MOUTH_SEGS: dict = {}   # (files, bbox) -> (the mouth IDs looked for, the segments found among them)


def mouth_segments(files: tuple[Path, ...], bbox, mouths: set[int]):
    """HydroRIVERS geometry by ID of the segments in the extent that are among `mouths` or the gap-fill
    file's mouths. Reading the files takes up to a minute for Asia's four, so what was found is kept for
    the next call on the same extent (the tests ask for one region several times)."""
    key = (files, tuple(bbox))
    hit = _MOUTH_SEGS.get(key)
    if hit is None or not mouths <= hit[0]:
        segs = gpd.pd.concat([read_in_bbox(f, bbox, columns=["HYRIV_ID"]) for f in files]).set_index("HYRIV_ID").geometry
        wanted = frozenset(mouths | {e["mouth"] for e in read_gapfill()})
        hit = _MOUTH_SEGS[key] = (wanted, segs[segs.index.isin(wanted)])
    return hit[1]


def mouths_on_land(entries: list[dict], segs, region: dict) -> list[dict]:
    """The entries whose mouth segment (in `segs`, HydroRIVERS geometry by ID) is on the region's focus
    land, or that name the region under `also_on`; all of them for a region without focus land. A river
    belongs to the map its mouth lies on (ADR 0010, stage 2): extents overlap (Asia's takes in eastern
    Europe, Europe's Turkey and the Middle East), and HydroRIVERS' Europe file serves both maps (ADR 0011)."""
    land = focus(region)
    if land is None or not entries:
        return entries
    shapely.prepare(land)
    near = shapely.dwithin(land, segs.loc[[e["mouth"] for e in entries]].values, MOUTH_REACH_DEG)
    return [e for e, ok in zip(entries, near) if ok or region["id"] in e.get("also_on", [])]


def in_region(src: dict | list[dict], region: dict) -> gpd.GeoDataFrame:
    """Natural Earth river rows touching the region: its focus land if it has one, else its bbox."""
    ne = read_natural_earth(src, region["bbox"])
    land = focus(region)
    if land is None:
        return ne
    shapely.prepare(land)
    return ne[shapely.intersects(land, ne.geometry.values)]


def wanted_qids(snapshot: str) -> list[str]:
    """Every river the Wikidata snapshot `snapshot` (manifest ID) must cover: Natural Earth rivers
    with a Wikidata ID in the extent of each region using it, and the gap-fill rivers in it. Called by
    pipeline/sources/wikidata.py."""
    with REGIONS.open(encoding="utf-8") as f:
        regions = yaml.safe_load(f)["regions"]
    src = manifest()
    qids = set()
    for name, r in regions.items():
        if r.get("rivers", {}).get("wikidata") == snapshot:
            ne = in_region([src[i] for i in natural_earth_ids(r["rivers"])], {"id": name, **r})
            qids |= {q for q in ne["wikidataid"] if isinstance(q, str) and q}
            qids |= {e["wikidata"] for e in gapfill_in({"id": name, **r}, src)}
    return sorted(qids, key=lambda q: int(q[1:]))


# --- geometry ------------------------------------------------------------------------------------

def length_km(geom) -> float:
    return sum(GEOD.geometry_length(part) for part in getattr(geom, "geoms", [geom])) / 1000


def distance_km(geom, pt) -> float:
    """Geodesic distance from a point to the nearest point of a line (short distances)."""
    near = nearest_points(geom, shapely.Point(pt))[0]
    return GEOD.inv(near.x, near.y, *pt)[2] / 1000


def round_coords(geom):
    return shapely.set_precision(geom, 10 ** -COORD_DIGITS)


def label_point(geom) -> list[float]:
    """Middle of the longest part, where a label along the river reads best."""
    part = max(getattr(geom, "geoms", [geom]), key=lambda g: g.length)
    p = part.interpolate(0.5, normalized=True)
    return [round(p.x, COORD_DIGITS), round(p.y, COORD_DIGITS)]


# --- HydroRIVERS tracing -------------------------------------------------------------------------

class Network:
    """HydroRIVERS segments as a tree: every segment has one downstream neighbour (NEXT_DOWN)."""

    def __init__(self, segs: gpd.GeoDataFrame):
        self.segs = segs
        self.upland = segs["UPLAND_SKM"].to_dict()
        self.down = segs["NEXT_DOWN"].to_dict()
        self.up: dict[int, list[int]] = {}
        for i, d in self.down.items():
            self.up.setdefault(d, []).append(i)

    def upstream(self, mouth: int) -> list[int]:
        """Mouth first, then at each fork the branch with the larger upstream area."""
        path = [mouth]
        while self.up.get(path[-1]):
            path.append(max(self.up[path[-1]], key=lambda i: (self.upland[i], -i)))
        return path

    def basin(self, mouth: int) -> set[int]:
        seen, todo = set(), [mouth]
        while todo:
            i = todo.pop()
            seen.add(i)
            todo.extend(self.up.get(i, []))
        return seen

    def from_source(self, mouth: int, source) -> list[int]:
        """Path from the segment nearest `source` (inside the mouth's basin) down to the mouth, mouth first."""
        # Looked up by IDs of the index's own type: Asia's files read as int32, and a list of Python
        # ints made pandas convert all 3 million IDs on every call (0.3 s each, half the Asia build).
        basin = pd.Index(sorted(self.basin(mouth)), dtype=self.segs.index.dtype)
        geoms = self.segs.loc[basin, "geometry"]
        # Candidates by distance in degrees first, then the nearest few measured properly.
        planar = shapely.distance(geoms.values, shapely.Point(source))
        nearest = geoms.index[planar.argsort()[:10]]
        start = int(min(nearest, key=lambda i: (distance_km(geoms[i], source), i)))
        d = distance_km(geoms[start], source)
        if d > SOURCE_REACH_KM:
            raise ValueError(f"source {source} is {d:.1f} km from the nearest segment of basin {mouth}")
        path = [start]
        while path[-1] != mouth:
            path.append(self.down[path[-1]])
        return path[::-1]

    def line(self, path: list[int]):
        """One line from mouth-first segment IDs, drawn from source to mouth."""
        merged = linemerge([self.segs.at[i, "geometry"] for i in path])
        if merged.geom_type != "LineString":
            raise ValueError(f"segments {path[0]}..{path[-1]} do not form one line")
        mouth_end = self.segs.at[path[0], "geometry"].coords[-1]
        if shapely.Point(merged.coords[0]).distance(shapely.Point(mouth_end)) < 1e-9:
            merged = shapely.reverse(merged)
        return merged


def trace(entry: dict, net: Network) -> list[int]:
    if entry["mouth"] not in net.upland:
        raise ValueError(f"{entry['name']}: mouth segment {entry['mouth']} not in HydroRIVERS")
    if entry.get("source"):
        return net.from_source(entry["mouth"], entry["source"])
    return net.upstream(entry["mouth"])


def snap_to(line, target):
    """Extend a line's downstream end to the nearest point of `target` if it stops short."""
    end = shapely.Point(line.coords[-1])
    to = nearest_points(target, end)[0]
    d = GEOD.inv(end.x, end.y, to.x, to.y)[2] / 1000
    if 0 < d <= SNAP_KM:
        return shapely.LineString([*line.coords, (to.x, to.y)])
    return line


# --- Wikidata facts ------------------------------------------------------------------------------

def label(item: dict | None) -> str | None:
    if not item:
        return None
    labels = item.get("labels") or {}
    # Without an English label, the first in LANGS' order, not in the order Wikidata lists them, which
    # changes between snapshots (ADR 0009 stage 6).
    return next((labels[lang] for lang in LANGS if labels.get(lang)), None) or next(iter(labels.values()), None)


def checked_display_name(name: str, item: dict, where: str) -> str:
    """A reviewed display name (`display_name` in river_gapfill.yaml, or on a `split` or `wikidata`
    entry in river_overrides.yaml), for an item whose English label is
    wrong or carries a qualifier. It must be one of the item's own labels, or one with a trailing
    qualifier removed ("Mwenezi (rivière)", "Koko River, Rusizi District") or a leading word for river
    ("Rivière Ruvubu", in any case), or that name followed by "River" ("río Gualjaina": "Gualjaina
    River"; ADR 0012, stage 11): the entry picks a name, it never makes one up (ADR 0009, stages 5
    and 6)."""
    labels = set((item.get("labels") or {}).values())
    bare = {b: x for x in labels if (b := re.sub(r"^(Rio|Río|Rivière|Fleuve)\s+", "", x, flags=re.IGNORECASE)) != x}
    given = (labels | {re.sub(r"\s*\([^)]*\)$", "", x).strip() for x in labels} | {x.split(",")[0].strip() for x in labels}
             | set(bare) | {f"{b} River" for b in bare})
    if name not in given:
        raise ValueError(f"display_name {name!r} for {where} is not a name its Wikidata labels give")
    if name == label(item):
        print(f"  note: display_name for {where} is no longer needed ({name!r})")
    return name


def wikidata_facts(it: dict) -> dict:
    q = it["qid"]
    facts = {}
    if it["length_km"]:
        facts["length_km"] = [{"value": round(v), "source": "wikidata", "note": f"{q}, P2043 length"}
                              for v in sorted(set(it["length_km"]), reverse=True)]
    if it["basin_km2"]:
        facts["basin_km2"] = [{"value": round(v), "source": "wikidata", "note": f"{q}, P2053 drainage basin area"}
                              for v in sorted(set(it["basin_km2"]), reverse=True)]
    return facts


# --- build ---------------------------------------------------------------------------------------

def natural_earth_rivers(ne: gpd.GeoDataFrame) -> list[dict]:
    """Rows grouped into rivers: by Wikidata ID, else by name and Natural Earth river number. A
    supplement's named rows without a link are grouped by name and by touching: the North America
    supplement gives one river's rows different river numbers, which drew one river as two or three
    of the same name (ADR 0014, stage 14)."""
    groups: dict[tuple, list] = {}
    unlinked: dict[str, list] = {}
    for r in ne.itertuples():
        q = r.wikidataid if isinstance(r.wikidataid, str) and r.wikidataid else None
        if not q and getattr(r, "ne_file", 0) and isinstance(r.name, str) and r.name:
            unlinked.setdefault(r.name, []).append(r)
            continue
        groups.setdefault(("wikidata", q) if q else ("ne", r.name, r.rivernum), []).append(r)
    for name, rows in unlinked.items():
        parts: list[list] = []
        for r in rows:
            hit = [p for p in parts if any(r.geometry.distance(x.geometry) < TOUCH_DEG for x in p)]
            parts = [p for p in parts if not any(p is h for h in hit)] + [[r, *(x for h in hit for x in h)]]
        for p in parts:
            groups[("ne", name, min(int(x.ne_id) for x in p))] = p
    out = []
    for key, rows in groups.items():
        rows.sort(key=lambda r: int(r.ne_id))
        geom = shapely.unary_union([r.geometry for r in rows])
        if geom.geom_type == "MultiLineString":
            geom = linemerge(geom)
        out.append({
            "wikidata": key[1] if key[0] == "wikidata" else None,
            "ne_ids": [int(r.ne_id) for r in rows if not r.piece_of],
            "ne_pieces": [int(r.piece_of) for r in rows if r.piece_of],   # cut off these rows (split)
            "geometry": geom,
            "rank": int(min(r.scalerank for r in rows)),
            "ne_min_zoom": float(min(r.min_zoom for r in rows)),
            "ne_name": next((r.name_en for r in rows if isinstance(r.name_en, str) and r.name_en), rows[0].name),
            "names": {lang: v.strip() for lang in LANGS for r in rows
                      if isinstance(v := getattr(r, f"name_{lang}", None), str) and v.strip()},
            # Natural Earth's own names for the line, which a `display_name` on an unlinked row may pick.
            "ne_names": {v.strip() for r in rows for c in ("name", "name_alt", "name_en")
                         if isinstance(v := getattr(r, c, None), str) and v.strip()},
            "provenance": "natural_earth",
        })
    return out


def gapfill_rivers(entries: list[dict], net: Network, ne_all_qids: set[str]) -> tuple[list, list, list]:
    """Traced rivers for the checked entries; (rivers, stretches that join a Natural Earth river
    (`joins`), unchecked entry names)."""
    out, joins, unchecked = [], [], []
    for e in entries:
        if e["mouth"] not in net.upland:
            continue  # a river of another region: its mouth is outside this region's extent
        if e.get("joins"):
            if e["joins"] != "natural_earth" or e["wikidata"] not in ne_all_qids:
                raise ValueError(f"river_gapfill.yaml: {e['name']} joins {e['joins']}, but Natural Earth "
                                 f"has no line of {e['wikidata']}")
        elif e["wikidata"] in ne_all_qids:
            raise ValueError(f"river_gapfill.yaml: {e['name']} ({e['wikidata']}) is in Natural Earth; remove it")
        path = trace(e, net)
        if not e.get("checked"):
            unchecked.append(e["name"])
            continue
        line = net.line(path)
        (joins if e.get("joins") else out).append({
            "wikidata": e["wikidata"],
            "hyriv": {"mouth": e["mouth"], "segments": len(path)},
            "geometry": line.simplify(SIMPLIFY_DEG, preserve_topology=True),
            "rank": e.get("rank", GAPFILL_RANK),
            "ne_min_zoom": RANK_MIN_ZOOM[e.get("rank", GAPFILL_RANK)],
            "ne_name": e["name"],
            "names": {},
            "provenance": "hydrorivers",
            "checked": str(e["checked"]),
            "checked_by": e.get("checked_by"),
            "flows_into": e.get("flows_into"),
            "note": " ".join(e["note"].split()) if e.get("note") else None,
            "display_name": e.get("display_name"),
        })
    return out, joins, unchecked


def unlinked_display_names(rivers: list[dict], entries: dict) -> None:
    """Reviewed display names on unlinked Natural Earth lines (`display_name` on a `wikidata: null` entry
    of river_overrides.yaml). Such a line has no labels to pick from: the name must be one of Natural
    Earth's own names for it (name, name_alt, name_en), and is shown on the river the row belongs to
    ("Ponton Creek", Natural Earth's other name for its "Ponton"; ADR 0015, owner's decisions 2026-10-18)."""
    for n, e in entries.items():
        if e.get("display_name") and not e["wikidata"]:
            for r in (r for r in rivers if not r["wikidata"] and n in r.get("ne_ids", [])):
                if e["display_name"] not in r["ne_names"]:
                    raise ValueError(f"display_name {e['display_name']!r} for Natural Earth row {n} is not a "
                                     f"name Natural Earth gives it ({sorted(r['ne_names'])})")
                r["display_name"] = e["display_name"]


def join_trace(river: dict, stretch: dict) -> None:
    """Add a traced stretch (`joins` in river_gapfill.yaml) to its river's Natural Earth line. A
    stretch above the line (the Paraguay's, the Kagera's) has its lower end joined to the nearest end
    of the line (ADR 0012, stage 10). A stretch below it (the St. Lawrence's, ADR 0014 stage 11) is cut
    where the line's nearest end lies closest to it and starts there. Either end must lie within
    CUT_KM, so a moved line or a wrong mouth segment fails loudly."""
    line, lower = stretch["geometry"], stretch["geometry"].coords[-1]
    ends = [p for part in _parts(river["geometry"]) for p in (part.coords[0], part.coords[-1])]
    near = min(ends, key=lambda p: GEOD.inv(*p, *lower)[2])
    d = GEOD.inv(*near, *lower)[2] / 1000
    river["traced_part"] = "upper course"
    if d <= CUT_KM:
        if d:
            line = shapely.LineString([*line.coords, near])
    else:
        river["traced_part"] = "lower course"
        top = min(ends, key=lambda p: distance_km(line, p))
        if (d := distance_km(line, top)) > CUT_KM:
            raise ValueError(f"river_gapfill.yaml: {stretch['ne_name']} lies {d:.1f} km from its Natural Earth line")
        below = substring(line, line.project(shapely.Point(top)), line.length)
        line = shapely.LineString([top, *below.coords])
    river["geometry"] = linemerge([*_parts(river["geometry"]), line])
    river["provenance"] = "natural_earth+hydrorivers"
    river["hyriv"] = stretch["hyriv"]
    river |= {k: stretch[k] for k in ("checked", "checked_by", "note")}


def build(region: dict, id_file: Path = ID_FILE, gapfill_file: Path = GAPFILL) -> dict:
    cfg = region["rivers"]
    src = manifest()
    ne_src, wd_src = [src[i] for i in natural_earth_ids(cfg)], src[cfg["wikidata"]]
    wd = read_wikidata(wd_src)
    items = {it["qid"]: it for it in wd["items"]}
    others = wd["others"]

    # Whole rivers: every row of a river that touches the extent, also rows outside it.
    ne = read_natural_earth(ne_src)
    touching = set(in_region(ne_src, region)["ne_id"])
    qids = set(ne.loc[ne["ne_id"].isin(touching), "wikidataid"].dropna()) - {""}
    rivers = natural_earth_rivers(ne[ne["ne_id"].isin(touching) | ne["wikidataid"].isin(qids)])
    # A line with no name in any language and no Wikidata item can't be labelled, looked up or
    # asked about, so it is left out (eight in Africa; ADR 0009).
    unnamed = [r for r in rivers if not r["wikidata"] and not isinstance(r["ne_name"], str) and not r["names"]]
    rivers = [r for r in rivers if not any(r is u for u in unnamed)]
    ne_all = set(ne["wikidataid"].dropna()) - {""}
    traced, joined, unchecked = [], [], []
    if hydrorivers_ids(cfg):  # a region without it traces no rivers
        net = Network(read_hydrorivers([src[s] for s in hydrorivers_ids(cfg)], region["bbox"]))
        entries = [e for e in read_gapfill(gapfill_file) if e["mouth"] in net.upland]
        traced, joined, unchecked = gapfill_rivers(mouths_on_land(entries, net.segs.geometry, region), net, ne_all)
    for stretch in joined:
        river = next((r for r in rivers if r["wikidata"] == stretch["wikidata"]), None)
        if river is None:
            raise ValueError(f"river_gapfill.yaml: {stretch['ne_name']} joins a river not drawn on this map")
        join_trace(river, stretch)
    rivers += traced

    missing = [r["wikidata"] for r in rivers if r["wikidata"] and r["wikidata"] not in items]
    if missing:
        raise ValueError(f"Wikidata snapshot lacks {missing}: delete {raw_file(wd_src)} and run "
                         f"pipeline/sources/fetch.py {cfg['wikidata']}")

    # A line moved off another river's feature (`moved_from`) keeps no claim to that feature's ID
    # through its Natural Earth key; the feature it now belongs to is found by its Wikidata ID (Ruki).
    # A line moved off and linked to no item (`wikidata: null`) is a river of its own, found by a key of
    # its own (the "Verde" of Chihuahua, which Natural Earth linked to Oaxaca's Río Verde; North America).
    moved = {n for n, e in read_overrides()["wikidata"].items() if e.get("moved_from")}
    keys = [[("wikidata", r["wikidata"])] * bool(r["wikidata"])
            + [("natural_earth", str(n)) for n in r.get("ne_ids", []) if int(n) not in moved]
            + [("natural_earth_moved", str(n)) for n in r.get("ne_ids", []) if int(n) in moved and not r["wikidata"]]
            + ([("hydrorivers", str(r["hyriv"]["mouth"]))] if "hyriv" in r else []) for r in rivers]
    # A relinked line joins the river it belongs to, which may merge two IDs (Kunene, Bandama).
    reviewed = frozenset(("wikidata", e["wikidata"]) for e in read_overrides()["wikidata"].values() if e["wikidata"])
    for r, i in zip(rivers, assign_linked(keys, id_file, may_merge=reviewed)):
        r["id"] = i
    by_qid = {r["wikidata"]: r for r in rivers if r["wikidata"]}
    # Reviewed display names replace a wrong English label wherever the river is named; a piece cut
    # off a Natural Earth line takes its entry's (Ruvubu), a line its `wikidata` entry's (Desaguadero).
    o = read_overrides()
    for e in [*(e for es in o["split"].values() for e in es), *o["wikidata"].values()]:
        if e.get("display_name") and e["wikidata"] in by_qid:
            by_qid[e["wikidata"]]["display_name"] = e["display_name"]
    unlinked_display_names(rivers, o["wikidata"])
    # A `drawn_as` entry's `note` is shown on the river whose line it is drawn as (the Salí, the
    # Dulce's upper course under another name).
    for e in o["drawn_as"].values():
        if e.get("note") and e["drawn_as"] in by_qid:
            r = by_qid[e["drawn_as"]]
            r["note"] = " ".join(filter(None, [r.get("note"), " ".join(e["note"].split())]))
    shown = {r["wikidata"]: checked_display_name(r["display_name"], items.get(r["wikidata"], {}),
                                                 f"{r['ne_name']} ({r['wikidata']})")
             for r in rivers if r.get("display_name") and r["wikidata"]}

    # Which drawn river each one flows into: `flows_into` from the gap-fill list or from a relinked
    # line's entry in river_overrides.yaml (Auob), its Wikidata
    # mouth, or, for a river whose item gives no mouth, a drawn river listing it as a tributary. A
    # river's own mouth wins over other items' tributary lists, which have errors: the Bia lists the
    # Ankobra (both reach the sea), the Red Volta the White Volta, into which it flows (ADR 0009,
    # stage 3). Tributaries' downstream ends are joined to that river's line.
    # An item not drawn whose water is a drawn river's line (`drawn_as`: the Solimões, the Amazon's
    # course above the Rio Negro) stands for that river as a mouth (ADR 0012, stage 11).
    relinked_into = {e["wikidata"]: e["flows_into"] for e in o["wikidata"].values() if e.get("flows_into")}
    drawn_as = {q: e["drawn_as"] for q, e in o["drawn_as"].items() if q not in by_qid}
    for r in rivers:
        it = items.get(r["wikidata"], {})
        into = r.get("flows_into") or relinked_into.get(r["wikidata"])
        parents = [by_qid[q] for q in [into, *(drawn_as.get(m, m) for m in it.get("mouth", []))] if q in by_qid]
        if not it.get("mouth"):
            parents += [p for p in rivers if r["wikidata"] and r["wikidata"] in items.get(p["wikidata"], {}).get("tributaries", [])
                        and p not in parents and p is not r]
        r["parent"] = parents[0]["id"] if parents else None
        if parents and r["provenance"] == "hydrorivers":
            r["geometry"] = snap_to(r["geometry"], parents[0]["geometry"])

    def ref(q: str) -> dict:
        it = items.get(q) or others.get(q) or {}
        d = drawn_as.get(q, q)
        return {"wikidata": q, "name": shown.get(q) or label(it), **({"id": by_qid[d]["id"]} if d in by_qid else {})}

    # First map zoom a river is drawn at: Natural Earth's min_zoom, shifted (regions.yaml); without
    # a shift every river is drawn at every zoom.
    shift = cfg.get("zoom_shift")
    for r in rivers:
        r["min_zoom"] = 0.0 if shift is None else round(max(0.0, r["ne_min_zoom"] - shift), 1)

    index, features = [], []
    for r in sorted(rivers, key=lambda r: r["id"]):
        it = items.get(r["wikidata"], {"qid": r["wikidata"], "length_km": [], "basin_km2": [], "labels": {},
                                         "sitelinks": 0, "mouth": [], "tributaries": [], "flows_in": [],
                                         "countries": []})
        geom = round_coords(r["geometry"])
        mapped = {"value": round(length_km(r["geometry"])), "source": "computed",
                  "note": "geodesic length of the drawn line"
                          + {"hydrorivers": " (HydroRIVERS, traced)",
                             "natural_earth+hydrorivers": f" (Natural Earth, its {r.get('traced_part')} traced from HydroRIVERS)"
                             }.get(r["provenance"], " (Natural Earth)")}
        facts = wikidata_facts(it) if r["wikidata"] else {}
        if hidden := o["hide_fact"].get(r["wikidata"]):
            hide_facts(facts, hidden, f"{r['ne_name']} ({r['wikidata']})")
            r["note"] = " ".join(filter(None, [r.get("note"), " ".join(hidden["public_note"].split())]))
        facts.setdefault("length_km", []).append(mapped)
        nested = {p["wikidata"] for p in rivers if p["parent"] == r["id"] and p["wikidata"]}
        tribs = sorted(set(it["tributaries"]) | set(it["flows_in"]) | nested,
                       key=lambda q: (q not in by_qid, -(items.get(q) or {}).get("sitelinks", 0), int(q[1:])))
        names = {**r["names"], **(it.get("labels") or {})}
        index.append({
            "id": r["id"],
            "type": "river",
            "name": shown.get(r["wikidata"]) or label(it) or r.get("display_name") or r["ne_name"],
            "names": {lang: names[lang] for lang in LANGS if lang in names},
            "parent": r["parent"],
            "children": sorted(p["id"] for p in rivers if p["parent"] == r["id"]),
            "geometry_source": r["provenance"],
            "rank": r["rank"],
            "min_zoom": r["min_zoom"],
            "facts": facts,
            "mouth": [ref(q) for q in it["mouth"]],
            "tributaries": [ref(q) for q in tribs[:TOP_TRIBUTARIES]],
            "tributaries_total": len(tribs),
            "countries": naming.countries([label(others.get(q)) or q for q in it["countries"]], r["geometry"]),
            **({"claims": c} if (c := naming.claims(r["geometry"]) + naming.name_notes(it["mouth"])) else {}),
            "sitelinks": it["sitelinks"],
            "label": label_point(geom),
            "source_ids": {"wikidata": r["wikidata"], "ne": r.get("ne_ids", []),
                           **({"ne_pieces": r["ne_pieces"]} if r.get("ne_pieces") else {}),
                           "hyriv": r["hyriv"]["mouth"] if "hyriv" in r else None},
            **({"checked": r["checked"], "checked_by": r["checked_by"]} if "checked" in r else {}),
            **({"note": r["note"]} if r.get("note") else {}),
        })
        features.append({"type": "Feature", "properties": {"id": r["id"], "rank": r["rank"], "min_zoom": r["min_zoom"]},
                         "geometry": mapping(geom)})

    hydro = bool(traced or joined)
    sources = [*natural_earth_ids(cfg), cfg["wikidata"]] + (hydrorivers_ids(cfg) if hydro else [])
    return {
        "region": region["id"],
        "rule": {
            "length": "Wikidata stated length; the drawn line's geodesic length as 'mapped length' otherwise",
            "gapfill": "HydroRIVERS, only rivers in river_gapfill.yaml marked checked (ADR 0006)",
        },
        "sources": {s: {"manifest_id": s, "sha256": file_sha256(raw_file(src[s])),
                        "fetched": str(src[s].get("fetched"))} for s in sources},
        "attribution": {"hydrosheds": HYDROSHEDS_STATEMENT, "hydrorivers": HYDRORIVERS_CITATION} if hydro else {},
        **({"note": " ".join(cfg["note"].split())} if cfg.get("note") else {}),
        "stats": {"rivers": len(index), "natural_earth": len(index) - len(traced),
                  "hydrorivers": len(traced), **({"joined": [s["ne_name"] for s in joined]} if joined else {}),
                  "unchecked": unchecked,
                  "unnamed_left_out": [n for u in unnamed for n in u["ne_ids"]]},
        "rivers": index,
        "_geojson": {"type": "FeatureCollection", "features": features},
    }


def write(index: dict, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    geo = index.pop("_geojson")
    for name, data in (("rivers.json", index), ("rivers.geojson", geo)):
        with (out_dir / name).open("w", encoding="utf-8", newline="\n") as f:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            f.write("\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("region")
    ap.add_argument("--preview", type=Path, help="also draw every gap-fill trace, checked or not, as PNGs here")
    args = ap.parse_args()
    # River names go to the console; a Windows code page lacks letters such as ş (Yeşilırmak).
    sys.stdout.reconfigure(errors="replace")
    region = load_region(args.region)
    index = build(region)
    out_dir = OUT / region["id"]
    write(index, out_dir)
    s = index["stats"]
    print(f"{region['id']}: {s['rivers']} rivers ({s['natural_earth']} Natural Earth, "
          f"{s['hydrorivers']} gap-filled) -> {out_dir / 'rivers.json'}")
    if s.get("joined"):
        print(f"  traced and joined to a Natural Earth line: {', '.join(s['joined'])}")
    if s["unnamed_left_out"]:
        print(f"  left out, no name: Natural Earth lines {s['unnamed_left_out']}")
    if s["unchecked"]:
        print(f"  left out, not yet checked: {', '.join(s['unchecked'])}")
    if args.preview:
        from pipeline.features.river_preview import render
        for p in render(region, args.preview):
            print(f"  preview: {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
