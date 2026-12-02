"""Extract a region's mountain ranges from GMBA Mountain Inventory v2 (ADR 0003).

Writes, for one region from pipeline/regions.yaml:
  data/out/<region>/mountains.json     feature index: names, hierarchy, areas, source IDs,
                                       map fill colour, label point and label line (display.py),
                                       sitelinks, importance and difficulty tier (range_tiers.py)
  data/out/<region>/mountains.geojson  outlines (EPSG:4326) with fill colour, joined to the index by `id`

The region's top ranges (`gmba_root`, one or several) and everything below them are extracted.
Their ancestors are added to the index (not to the outlines), so the breadcrumb reaches the
continent. With several top ranges (Africa and the island groups GMBA files under the oceans), the
index also gets a top entry for the region itself, with no outline and no source: it only groups
them for the drill-down. Fails if the hierarchy check (gmba_check.py) finds a problem inside the region.

`gmba_exclude` leaves ranges and everything below them out (Asia leaves New Guinea, which GMBA
files under South-East Asia, for an Oceania map; ADR 0010). Their outlines are cut out of the
region's ranges above them, which in GMBA equal the union of their children (ADR 0003), so a parent
never covers what the map leaves out; its mapped area is measured without it.

With `mountains: simplify_deg` set in the region (one tolerance, degrees), the outlines are
simplified: the ranges without sub-ranges, which cover the map once, as one coverage
(shapely.coverage_simplify), so neighbours keep one shared border, with no gaps or overlaps; each
parent is then the union of its simplified sub-ranges, so its edge runs exactly along theirs when
both are drawn (ranges of several levels can be shown at once, app/src/shown.ts). Areas and label points always come from the full GMBA outlines, and the check runs on
those too; the full outlines are also written to data/interim for peaks.py.

Usage:
    uv run python -m pipeline.features.gmba atlas
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pyogrio
import shapely
import yaml

from pipeline.config import INTERIM, OUT, RAW, drawable, load_region
from pipeline.features import display, gmba_check, naming, ne_ranges, range_tiers
from pipeline.features.ids import ID_FILE, assign_ids, assign_linked
from pipeline.features.peaks import manifest

SHP = RAW / "gmba" / "GMBA_Inventory_v2.0_standard" / "GMBA_Inventory_v2.0_standard.shp"
MANIFEST_ID = "gmba_v2_standard"
EQUAL_AREA = "EPSG:6933"
SEP = " > "
LANGS = ["en", "fr", "de", "es", "pt", "ru", "zh", "ar"]
SUPPORT = {"Support polygon - unnamed": "unnamed", "Support polygon - named": "named"}
SIMPLE_GRID_DEG = 1e-4  # simplified outlines are rounded to this (~11 m)


def read_attributes(shp: Path = SHP) -> pd.DataFrame:
    """All GMBA records without geometry, with `gmba_id`, `path` and `parent_id` added."""
    a = pyogrio.read_dataframe(shp, encoding="utf-8", read_geometry=False)
    a["gmba_id"] = a["GMBA_V2_ID"].astype(int)
    a["path"] = a["Path_ID"].map(lambda s: [int(x) for x in s.split(SEP)])
    a["parent_id"] = a["path"].map(lambda p: p[-2] if len(p) > 1 else None).astype("Int64")
    return a


def read_outlines(ids=None, shp: Path = SHP) -> gpd.GeoDataFrame:
    """Outlines for the given GMBA IDs (all if None), repaired and reduced to polygons only."""
    where = None if ids is None else f"GMBA_V2_ID IN ({','.join(str(int(i)) for i in ids)})"
    g = pyogrio.read_dataframe(shp, encoding="utf-8", where=where, columns=["GMBA_V2_ID"])
    g["gmba_id"] = g.pop("GMBA_V2_ID").astype(int)
    g["geometry"] = [polygons_only(shapely.make_valid(geom)) for geom in g.geometry]
    return g.set_index("gmba_id", drop=False)


def polygons_only(geom):
    """make_valid can return a collection with stray lines or points; keep the polygon parts."""
    parts = [p for p in shapely.get_parts(geom) if p.geom_type in ("Polygon", "MultiPolygon")]
    return shapely.union_all(parts) if len(parts) > 1 else parts[0]


def roots(region: dict) -> list[int]:
    """The region's top GMBA ranges: `gmba_root` is one ID or a list."""
    r = region["gmba_root"]
    return [int(g) for g in (r if isinstance(r, list) else [r])]


def subtree(attrs: pd.DataFrame, root: int | list[int]) -> pd.DataFrame:
    """The root range(s) and every range below them (exact ID match on the ancestor path)."""
    tops = set(root) if isinstance(root, list) else {root}
    return attrs[attrs["path"].map(lambda p: not tops.isdisjoint(p))]


def ancestors(attrs: pd.DataFrame, root: int | list[int]) -> pd.DataFrame:
    above: set[int] = set()
    for r in root if isinstance(root, list) else [root]:
        above |= set(attrs.loc[attrs["gmba_id"] == r, "path"].iloc[0][:-1])
    return attrs[attrs["gmba_id"].isin(above)]


# Neighbouring outlines that overlap along their shared border, by a sliver too small to be a choice of
# GMBA's: the first loses what it shares with the others. Montagnes Noires (Haiti) and the Cordillera
# Central (Hispaniola) share about 100 m² in pieces along the border (ADR 0014). The first is snapped to
# the others within SLIVER_SNAP_DEG (about 1 m) first, so the shared border then matches exactly. Any
# other overlap still stops the build.
SLIVERS = {11638: [11241]}
SLIVER_SNAP_DEG = 1e-5
# A parent's part outside its sub-ranges counts when larger than this share of it (less is rounding).
REST_SHARE = 1e-3


def simplified(inside: pd.DataFrame, outlines: gpd.GeoDataFrame, tolerances: list[float]) -> dict[int, object]:
    """Outlines simplified as one coverage of the ranges without sub-ranges, each parent the union of its
    simplified sub-ranges.

    A parent in GMBA equals the union of its children (ADR 0003), so the ranges without sub-ranges, at
    whatever level, cover the map once. They are simplified together at the finest tolerance
    (`tolerances[-1]`, degrees); each parent is then built from its children, so its outline runs exactly
    along theirs. Ranges of several levels are drawn at once (ticked ones, app/src/shown.ts) and upper
    levels are seen zoomed in: a parent simplified on its own, more coarsely, drew straight lines across
    its sub-ranges' finer edges. Where a parent's sub-ranges do not fill it (GMBA's unnamed "De Long
    Mountains (nn)" filler in Alaska holds only the Lisburne Hills, 5% of it), the part left over joins
    the coverage as a piece of its own, so the parent keeps its extent.
    """
    ids = list(inside["gmba_id"])
    paths = inside["path"] if "path" in inside else [[g] for g in ids]
    known = set(ids)
    children: dict[int, list[int]] = {}
    for g, path in zip(ids, paths):
        if len(path) > 1 and path[-2] in known:
            children.setdefault(path[-2], []).append(g)
    leaves: list = [g for g in ids if g not in children]
    # Neighbours' shared borders match to within a fraction of a millimetre, not exactly; on a 1e-6
    # degree grid (~0.1 m) they coincide, as coverage_simplify needs.
    geoms = list(shapely.set_precision(outlines.loc[leaves].geometry.values, 1e-6))
    for g, kids in children.items():
        whole = shapely.set_precision(outlines.at[g, "geometry"], 1e-6)
        rest = shapely.difference(whole, shapely.set_precision(
            shapely.union_all(outlines.loc[kids].geometry.values), 1e-6))
        rest = shapely.set_precision(rest, 1e-6)
        if not rest.is_empty and rest.area > REST_SHARE * whole.area:
            leaves.append(("rest", g))
            geoms.append(polygons_only(rest))
    pos = {g: i for i, g in enumerate(leaves)}
    for g, others in SLIVERS.items():
        if g in pos and all(o in pos for o in others):
            cut = shapely.union_all([geoms[pos[o]] for o in others])
            snapped = shapely.snap(geoms[pos[g]], cut, SLIVER_SNAP_DEG)
            geoms[pos[g]] = shapely.set_precision(shapely.difference(snapped, cut), 1e-6)
    if not shapely.coverage_is_valid(geoms):
        raise ValueError("GMBA ranges without sub-ranges overlap; cannot simplify them as one coverage")
    simple = shapely.set_precision(shapely.coverage_simplify(geoms, tolerances[-1]), SIMPLE_GRID_DEG)
    out = dict(zip(leaves, simple))

    def build(g: int):
        if g not in out:
            parts = [build(c) for c in children[g]] + ([out[("rest", g)]] if ("rest", g) in out else [])
            out[g] = polygons_only(shapely.set_precision(shapely.union_all(parts), SIMPLE_GRID_DEG))
        return out[g]

    for g in ids:
        build(g)
    return {g: out[g] for g in ids}


def qid(url) -> str | None:
    return url.rstrip("/").rsplit("/", 1)[-1] if isinstance(url, str) and url else None


def linked_qids(url) -> list[str]:
    """Every Wikidata ID in a GMBA `WikiDataUR` field. Two hold more than a URL: Haramoshi Range's names two
    items ("…/Q31757794 / Q31757785", the Haramosh Group and Range), Tagula Island's ends in "*"."""
    return re.findall(r"Q[1-9][0-9]*", url) if isinstance(url, str) else []


def text(v) -> str | None:
    return v.strip() if isinstance(v, str) and v.strip() else None


def build(region: dict, shp: Path = SHP, id_file: Path = ID_FILE) -> tuple[dict, gpd.GeoDataFrame]:
    """Return (index, outlines) for a region. Assigns internal IDs in `id_file`."""
    from pipeline.features import soiusa  # here: soiusa.py imports this module
    from pipeline.features.focus import focus  # here: focus.py imports this module

    tops = roots(region)
    equal_area = region.get("equal_area", EQUAL_AREA)
    # Natural Earth's ranges where GMBA has none (Antarctica, ne_ranges.py), keyed beside GMBA's IDs by
    # minus their first NE_ID. Their tops are roots too.
    ner = ne_ranges.read(region, focus(region), equal_area) if region.get("ne_ranges") else []
    ne_by = {r.key: r for r in ner}
    ne_tops = [r.key for r in ner if r.parent is None]
    frame = region.get("top_frame")
    frame = ne_tops if frame == "ne_ranges" else frame or []
    if (stray := set(frame) - set(tops + ne_tops)) or (frame and len(tops + ne_tops) == 1):
        raise ValueError(f"top_frame must name some of several gmba_root IDs: {sorted(stray) or frame}")
    attrs = read_attributes(shp)
    excluded = [int(g) for g in region.get("gmba_exclude", [])]
    above, inside = region_rows(attrs, region)
    rows = pd.concat([above, inside])

    problems = gmba_check.check_attributes(attrs, only=set(inside["gmba_id"]))
    outlines = read_outlines(inside["gmba_id"], shp)
    problems += gmba_check.check_geometry(inside, outlines)
    if problems:
        raise ValueError("hierarchy check failed:\n  " + "\n  ".join(problems))
    cut_from = cut_excluded(attrs, outlines, excluded, shp) if excluded else {}

    area = (outlines.to_crs(equal_area).area / 1e6).to_dict() | {k: r.area_km2 for k, r in ne_by.items()}
    ids = assign_ids("gmba", rows["gmba_id"], id_file)
    internal = {g: ids[str(g)] for g in rows["gmba_id"]}
    if ner:
        linked = assign_linked([[("natural_earth", str(i)) for i in r.ne_ids] for r in ner], id_file)
        internal |= {r.key: i for r, i in zip(ner, linked)}
    in_region = set(inside["gmba_id"])
    # SOIUSA's finer Alpine groups under GMBA's Alpine ranges (ADR 0018), keyed by their SOIUSA keys.
    units = alpine_units(region) if region.get("soiusa") else []
    if stray := {u.gmba for u in units} - in_region:
        raise ValueError(f"SOIUSA units under GMBA ranges outside the region: {sorted(stray)}")
    if units:
        internal |= assign_ids("soiusa", [u.key for u in units], id_file)
        ea = gpd.GeoSeries([u.geometry for u in units], crs="EPSG:4326").to_crs(equal_area).area / 1e6
        area |= dict(zip((u.key for u in units), ea.values))

    children: dict[int, list[int]] = {g: [] for g in rows["gmba_id"]}
    for g, parent in zip(rows["gmba_id"], rows["parent_id"]):
        if pd.notna(parent) and int(parent) in children:
            children[int(parent)].append(g)
    children |= {r.key: [ner[c].key for c in r.children] for r in ner}
    for u in units:
        children[u.key] = []
    for u in units:
        children[u.parent_gmba if u.parent_gmba is not None else u.parent_key].append(u.key)

    def by_size(gs):
        return sorted(gs, key=lambda g: (-area.get(g, 0.0), g))

    geoms = outlines.geometry.to_dict() | {k: r.geometry for k, r in ne_by.items()} | {u.key: u.geometry for u in units}
    unnamed = {g for g, kind in zip(inside["gmba_id"], inside["Feature"]) if SUPPORT.get(kind) == "unnamed"}
    groups = ([by_size(tops + ne_tops)] + [by_size(children[g]) for g in inside["gmba_id"] if children[g]]
              + [by_size(children[r.key]) for r in ner if r.children]
              + [by_size(children[u.key]) for u in units if children[u.key]])
    parent = {c: p for p, cs in children.items() for c in cs}
    # Parents the app draws under their children, whose outlines need not fill them (app/src/shown.ts).
    stacked = {r.key for r in ner if r.children} | {u.parent_gmba for u in units if u.parent_gmba is not None}
    tolerance = region.get("mountains", {}).get("simplify_deg")
    if isinstance(tolerance, (int, float)):
        tolerance = [tolerance]
    drawn = simplified(inside, outlines, tolerance) if tolerance else geoms
    # Touching is judged on the drawn outlines too: simplified, two ranges can touch on the map that do not
    # quite in GMBA (the Pennine Alps and two Lepontine groups, 2026-12-02).
    fill = display.range_colours(groups, geoms, unnamed, parent, stacked, drawn=drawn | {u.key: u.drawn for u in units})

    features = []
    for r in rows.sort_values(["Hier_Lvl", "gmba_id"]).itertuples():
        g = r.gmba_id
        facts = {}
        if g in in_region:
            without = f" without {cut_from[g]}" if g in cut_from else ""
            facts["mapped_area_km2"] = [
                {"value": round(float(area[g]), 1), "source": "computed",
                 "note": f"GMBA v2 outline{without}, equal-area {equal_area}"},
                {"value": round(float(r.Area), 1), "source": "gmba_v2", "note": "GMBA Area field"},
            ]
        features.append({
            "id": internal[g],
            "type": "mountain_range",
            "name": text(r.MapName),
            "names": {lang: n for lang in LANGS if (n := text(getattr(r, f"Name_{lang.upper()}")))},
            "local_names": text(r.LocalNames),
            "gmba_kind": text(r.Feature),
            "support": SUPPORT.get(r.Feature),
            "level": int(r.Hier_Lvl),
            "parent": internal.get(int(r.parent_id)) if pd.notna(r.parent_id) else None,
            "children": [internal[c] for c in by_size(children[g])],
            "in_region": g in in_region,
            # Ancestors list only the children that lie in this region.
            "children_complete": g in in_region,
            "countries": naming.countries([c.strip() for c in r.CountryISO.split(",")] if text(r.CountryISO)
                                          else naming.GMBA_COUNTRIES.get(int(g), []), geoms.get(g)),
            # Ancestors get none: GMBA's Atlantic Ocean group, above the Falklands, is on the Africa map too.
            **({"claims": c} if g in in_region and (c := naming.claims(geoms.get(g))) else {}),
            "facts": facts,
            "source_ids": {"gmba": int(g), "wikidata": qid(r.WikiDataUR)},
        })
        if g in in_region:
            features[-1]["display"] = {
                "fill": fill[g],
                "label": None if g in unnamed else display.label_point(geoms[g]),
                "line": None if g in unnamed or r.Feature in display.NO_LINE_KINDS else display.label_line(geoms[g]),
            }

    for r in ner:
        geom = drawable(r.geometry)
        features.append({
            "id": internal[r.key],
            "type": "mountain_range",
            "name": r.name,
            "names": r.names,
            "local_names": None,
            "gmba_kind": None,
            "support": None,
            "level": 2 if r.parent is None else 3,
            "parent": None if r.parent is None else internal[ner[r.parent].key],
            "children": [internal[c] for c in by_size(children[r.key])],
            "in_region": True,
            "children_complete": True,
            "countries": naming.antarctic_countries(r.geometry),
            **({"claims": c} if (c := naming.antarctic_claims(r.geometry)) else {}),
            "facts": {"mapped_area_km2": [{"value": round(r.area_km2, 1), "source": "computed",
                                           "note": f"Natural Earth outline, equal-area {equal_area}"}]},
            "source_ids": {"gmba": None, "natural_earth": r.ne_ids, "wikidata": r.wikidata},
            # Drawn, and so labelled, only where the map can draw (config.drawable).
            "display": {"fill": fill[r.key], "label": display.label_point(geom), "line": display.label_line(geom)},
        })

    level = dict(zip(rows["gmba_id"], rows["Hier_Lvl"].astype(int)))
    reviewed = soiusa.load_names() if units else {}
    if unknown := sorted(set(reviewed) - {u.key for u in units}):
        # A mistyped key would leave its unit unchecked without a word (ADR 0018).
        raise ValueError(f"soiusa_names.yaml names units the map does not draw: {unknown}")
    for u in units:
        depth = level[u.gmba] + (1 if u.parent_gmba is not None else 2)
        level[u.key] = depth
        checked = reviewed.get(u.key)
        features.append({
            "id": internal[u.key],
            "type": "mountain_range",
            "name": checked["name"] if checked else u.italian,
            "names": (checked or {}).get("names") or {"it": u.italian},
            "local_names": None,
            "gmba_kind": None,
            "support": None,
            "soiusa_kind": u.kind,
            # Unchecked: SOIUSA's Italian name, shown in Explore and left out of the quiz (ADR 0018).
            "name_checked": bool(checked),
            "level": depth,
            "parent": internal[u.parent_gmba if u.parent_gmba is not None else u.parent_key],
            "children": [internal[c] for c in by_size(children[u.key])],
            "in_region": True,
            "children_complete": True,
            "countries": soiusa.countries(u.geometry),
            "facts": {"mapped_area_km2": [{"value": round(float(area[u.key]), 1), "source": "computed",
                                           "note": f"{soiusa.OVERHANG_NOTE}, equal-area {equal_area}"}]},
            "source_ids": {"gmba": None, "soiusa": u.key, "wikidata": (checked or {}).get("wikidata")},
            **({"note": soiusa.KLAGENFURT_NOTE} if u.klagenfurt else {}),
            "display": {"fill": fill[u.key], "label": display.label_point(u.geometry),
                        "line": display.label_line(u.geometry)},
        })

    # Wikipedias, importance and difficulty tier (range_tiers.py, ADR 0017 stage 2).
    linked = {internal[g]: linked_qids(u) for g, u in zip(rows["gmba_id"], rows["WikiDataUR"])}
    linked |= {internal[u.key]: [q] for u in units if (q := (reviewed.get(u.key) or {}).get("wikidata"))}
    linked |= {internal[r.key]: [r.wikidata] if r.wikidata else [] for r in ner}
    range_tiers.apply(features, linked, range_tiers.read_counts(region, manifest()))

    # Several top ranges get a top entry for the region: no outline, no source, only a grouping. One top
    # range is the top itself; a `top_note` then goes on it, saying what the map holds (North America,
    # ADR 0014).
    all_tops = tops + ne_tops
    root = internal[all_tops[0]]
    if len(all_tops) == 1 and region.get("top_note"):
        next(f for f in features if f["id"] == root)["note"] = " ".join(region["top_note"].split())
    if len(all_tops) > 1:
        root = region["id"]
        top_ids = {internal[g] for g in all_tops}
        for f in features:
            if f["id"] in top_ids:
                f["parent"] = root
        features.insert(0, {
            "id": root, "type": "region", "name": region.get("top_name", region["name"]), "names": {},
            "local_names": None, "gmba_kind": None, "support": None, "level": 0, "parent": None,
            "children": [internal[g] for g in by_size(all_tops)], "in_region": True, "children_complete": True,
            "countries": [], "facts": {}, "source_ids": {"gmba": None, "wikidata": None},
            "sitelinks": None, "wikipedias": None, "importance": None, "tier": None,
            "note": " ".join(region.get("top_note", "").split()),
            # The roots the app frames the top entry on, where not all of them (Oceania, ADR 0015; Antarctica's
            # mainland, ADR 0016).
            **({"frame": [internal[g] for g in by_size(frame)]} if frame else {}),
        })

    index = {
        "region": region["id"],
        "name": region["name"],
        "bbox": region["bbox"],
        "root": root,
        "sources": {"gmba": source_info(), **({"natural_earth": ne_source_info(region)} if ner else {})},
        "features": features,
    }
    names = rows.set_index("gmba_id")
    geo = gpd.GeoDataFrame(
        {
            "id": [internal[g] for g in outlines.index],
            "gmba_id": outlines.index.astype(int),
            "level": [int(names.at[g, "Hier_Lvl"]) for g in outlines.index],
            "name": [text(names.at[g, "MapName"]) for g in outlines.index],
            "fill": [fill[g] for g in outlines.index],
        },
        geometry=[drawn[g] for g in outlines.index],
        crs="EPSG:4326",
    ).sort_values(["level", "gmba_id"])
    if tolerance:  # kept for peaks.py; write() puts them in data/interim
        geo["full_geometry"] = [geoms[g] for g in geo["gmba_id"]]
    if ner:
        # Natural Earth's outlines are drawn as they are (already coarse), cut where the map ends; the full
        # ones, to the pole, go to peaks.py. Their `gmba_id` is minus their first NE_ID.
        more = gpd.GeoDataFrame({"id": [internal[r.key] for r in ner], "gmba_id": [r.key for r in ner],
                                 "level": [2 if r.parent is None else 3 for r in ner], "name": [r.name for r in ner],
                                 "fill": [fill[r.key] for r in ner]},
                                geometry=[shapely.set_precision(drawable(r.geometry), SIMPLE_GRID_DEG) for r in ner],
                                crs="EPSG:4326")
        if tolerance:
            more["full_geometry"] = [r.geometry for r in ner]
        geo = gpd.GeoDataFrame(pd.concat([geo, more], ignore_index=True), crs="EPSG:4326")
    if units:
        # SOIUSA's outlines, simplified as their own coverage (soiusa.map_units), drawn over their GMBA range;
        # no GMBA ID.
        more = gpd.GeoDataFrame({"id": [internal[u.key] for u in units], "gmba_id": pd.array([None] * len(units), "Int64"),
                                 "level": [level[u.key] for u in units], "name": [u.italian for u in units],
                                 "fill": [fill[u.key] for u in units]},
                                geometry=[u.drawn for u in units], crs="EPSG:4326")
        if tolerance:
            more["full_geometry"] = [u.geometry for u in units]
        geo["gmba_id"] = geo["gmba_id"].astype("Int64")
        geo = gpd.GeoDataFrame(pd.concat([geo, more], ignore_index=True), crs="EPSG:4326")
    return index, geo


def alpine_units(region: dict) -> list:
    """SOIUSA's units for a region with `soiusa` (its `simplify_deg`). Stops when the reviewed links
    (soiusa_links.yaml) no longer fit the measured match, as `python -m pipeline.features.soiusa` does."""
    from pipeline.features import soiusa  # here: soiusa.py imports this module

    groups = soiusa.read()
    links = soiusa.load_links()
    problems = soiusa.check_links(soiusa.merged(groups, "subsection"), soiusa.merged(groups, "supergroup"),
                                  soiusa.gmba_alps(), links)
    if problems:
        raise ValueError("soiusa_links.yaml no longer fits:" + "".join(f"\n  {p}" for p in problems))
    return soiusa.map_units(groups, links, float(region["soiusa"]["simplify_deg"]))


def region_rows(attrs: pd.DataFrame, region: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(ancestors, inside): GMBA's records above the region's top ranges, and the top ranges with
    everything below them but what `gmba_exclude` leaves out."""
    tops = roots(region)
    inside = subtree(attrs, tops)
    if excluded := [int(g) for g in region.get("gmba_exclude", [])]:
        inside = inside[~inside["gmba_id"].isin(subtree(attrs, excluded)["gmba_id"])]
    return ancestors(attrs, tops), inside


def wanted_qids(snapshot: str) -> list[str]:
    """The Wikidata items the ranges' snapshot `snapshot` (manifest ID, with the `region` it is for) must
    cover: those GMBA links the region's ranges and their ancestors to, and on a map with `ne_ranges`, those
    Natural Earth links its range polygons in the region's bbox to. Called by pipeline/sources/wikidata.py."""
    region = load_region(manifest()[snapshot]["region"])
    above, inside = region_rows(read_attributes(), region)
    qids = {q for u in pd.concat([above, inside])["WikiDataUR"] for q in linked_qids(u)}
    if region.get("ne_ranges"):
        qids |= ne_ranges.linked_qids(region)
    if region.get("soiusa"):
        from pipeline.features import soiusa  # here: soiusa.py imports this module

        # The items the reviewed SOIUSA names link (ADR 0018).
        qids |= {q for e in soiusa.load_names().values() if (q := e.get("wikidata"))}
    return sorted(qids, key=lambda q: int(q[1:]))


def cut_excluded(attrs: pd.DataFrame, outlines: gpd.GeoDataFrame, excluded: list[int], shp: Path) -> dict[int, str]:
    """Cut the excluded ranges out of the region's outlines above them, in place. Returns, per range
    cut, the names of what was cut out of it."""
    names = attrs.set_index("gmba_id")["MapName"]
    cut = read_outlines(excluded, shp)
    done: dict[int, list[str]] = {}
    for x in excluded:
        for g in attrs.loc[attrs["gmba_id"] == x, "path"].iloc[0][:-1]:
            if g in outlines.index:
                outlines.loc[g, "geometry"] = polygons_only(shapely.make_valid(
                    shapely.difference(outlines.at[g, "geometry"], cut.at[x, "geometry"])))
                done.setdefault(g, []).append(text(names[x]) or f"GMBA {x}")
    return {g: " and ".join(n) for g, n in done.items()}


def source_info() -> dict:
    manifest = Path(__file__).resolve().parents[1] / "sources" / "manifest.yaml"
    with manifest.open(encoding="utf-8") as f:
        src = yaml.safe_load(f)["sources"][MANIFEST_ID]
    return {"manifest_id": MANIFEST_ID, "version": src["version"], "sha256": src["sha256"]}


def ne_source_info(region: dict) -> dict:
    sid = region["ne_ranges"]["source"]
    manifest = Path(__file__).resolve().parents[1] / "sources" / "manifest.yaml"
    with manifest.open(encoding="utf-8") as f:
        src = yaml.safe_load(f)["sources"][sid]
    return {"manifest_id": sid, "version": src["version"], "sha256": src["sha256"]}


def write(index: dict, geo: gpd.GeoDataFrame, out_dir: Path, interim_dir: Path | None = None) -> None:
    """The index and the map's outlines to `out_dir`. Where the map's outlines are simplified, the
    full ones go to `interim_dir` as mountains_full.geojson (peaks.py counts peaks in ranges with them)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "mountains.json").open("w", encoding="utf-8", newline="\n") as f:
        json.dump(index, f, ensure_ascii=False, indent=1, allow_nan=False)
        f.write("\n")
    outputs = [(geo.drop(columns="full_geometry", errors="ignore"), out_dir / "mountains.geojson")]
    if interim_dir is not None:
        (interim_dir / "mountains_full.geojson").unlink(missing_ok=True)
        if "full_geometry" in geo:
            interim_dir.mkdir(parents=True, exist_ok=True)
            full = geo.drop(columns="geometry").set_geometry("full_geometry", crs="EPSG:4326").rename_geometry("geometry")
            outputs.append((full, interim_dir / "mountains_full.geojson"))
    for data, target in outputs:
        target.unlink(missing_ok=True)
        pyogrio.write_dataframe(data, target, driver="GeoJSON",
                                layer_options={"RFC7946": "YES", "COORDINATE_PRECISION": 6})


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("region")
    args = ap.parse_args()
    region = load_region(args.region)
    index, geo = build(region)
    out_dir = OUT / region["id"]
    write(index, geo, out_dir, INTERIM / region["id"])
    n_in = sum(f["in_region"] and f["type"] == "mountain_range" for f in index["features"])
    print(f"{region['id']}: {n_in} ranges + {len(index['features']) - n_in} ancestors -> {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
