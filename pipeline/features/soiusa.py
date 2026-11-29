"""SOIUSA's division of the Alps (ARPA Piemonte's outlines), and its match to GMBA's Alpine ranges (ADR 0018).

Stage 1 reads the snapshot (`soiusa_arpa`), keys the 873 groups, merges them into supergroups and
subsections, lists sibling overlaps, and matches each subsection to the GMBA range it corresponds to.
The decided match is the reviewed file `soiusa_links.yaml`; `check_links` stops when the measured match
no longer fits it, so a change in GMBA or ARPA shows up instead of moving units silently. Nothing here
writes map output yet (stage 2).

Codes. `CODICE` reads `<half>/<sector>-<section>.<subsection>-<supergroup>.<group>`, e.g.
`II/C-31.III-A.1` (Gruppo di Sella). ARPA's typing varies: `I/B-7.II.-F.15` (a stray dot),
`II/A-17.III.A.1` (a dot for the dash), `II/B-21.V-A.1\\r\\nII/B-21.V-A.` (the code twice, on two
lines), `II/B-27.III-B.` (no group number), and ARPA's Klagenfurt additions `II/A-19.I-` and
`II/A-19.II-` (no supergroup or group). `parse_code` reads them all into one form; every parsed
subsection and supergroup code must name one subsection and supergroup only (`STS`, `SPG`).

Keys (proposed in stage 1, for the owner):
- a subsection: its code, `II/C-31.III`;
- a supergroup: its code, `II/C-31.III-A`; without a letter (Klagenfurt), the subsection's code and the
  supergroup's name, `II/A-19.I Piana di Klagenfurt occidentale`;
- a group: its code, `II/C-31.III-A.1`; when the code has no group number or is shared by two groups,
  the code (or supergroup key) and the group's name, `II/C-34.I-E.9 Gruppo del Tricorno`.
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import geopandas as gpd
import pandas as pd
import shapely
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from pipeline.features import gmba  # noqa: E402

SNAPSHOT = ROOT / "data" / "raw" / "soiusa" / "groups.geojson"
LINKS = Path(__file__).with_name("soiusa_links.yaml")
EQUAL_AREA = gmba.EQUAL_AREA
ALPS_GMBA = 10001  # GMBA's "European Alps"
OVERLAP_KM2 = 1.0  # siblings may share less than this (digitising slivers)
LINK_TOLERANCE = 0.02  # a decided link's measured shares may move this much

CODE = re.compile(
    r"(?P<half>I{1,2})/(?P<sector>[A-E])-(?P<section>\d+)\.(?P<sub>[IVX]+)\.?[-.]"
    r"(?P<sg>[A-Z]?)\.?(?P<group>\d*)"
)


@dataclass(frozen=True)
class Code:
    half: str
    sector: str
    section: int
    sub: str
    sg: str  # "" for ARPA's Klagenfurt groups
    group: str  # "" where the code has no group number

    @property
    def subsection(self) -> str:
        return f"{self.half}/{self.sector}-{self.section}.{self.sub}"

    @property
    def supergroup(self) -> str | None:
        return f"{self.subsection}-{self.sg}" if self.sg else None

    @property
    def text(self) -> str:
        """The code in its regular form; a missing part is left empty, as ARPA writes it."""
        tail = f"-{self.sg}" + (f".{self.group}" if self.group else ".") if self.sg else "-"
        return self.subsection + tail


def parse_code(raw: str) -> Code:
    first = raw.strip().splitlines()[0].strip()
    m = CODE.fullmatch(first)
    if not m:
        raise ValueError(f"unreadable SOIUSA code {raw!r}")
    return Code(m["half"], m["sector"], int(m["section"]), m["sub"], m["sg"], m["group"])


def group_key(row, shared: bool) -> str:
    """A group's key: its code; with its name where the code is shared or lacks a group number."""
    if row.group_no and not shared:
        return row.code
    base = row.code.rstrip(".-") if row.sg_letter else row.subsection
    return f"{base} {row.group_name}"


def read(path: Path = SNAPSHOT) -> gpd.GeoDataFrame:
    """The groups, with parsed codes and keys, outlines repaired; stops on inconsistent codes."""
    with path.open(encoding="utf-8") as f:
        data = json.load(f)
    rows = []
    for feat in data["features"]:
        p = feat["properties"]
        code = parse_code(p["CODICE"])
        rows.append({
            "raw_code": p["CODICE"], "code": code.text, "subsection": code.subsection,
            "sg_letter": code.sg, "group_no": code.group,
            "half_name": p["PT"].strip(), "sector_name": p["SR"].strip(),
            "section_name": " ".join(p["SZ"].split()), "section_no": code.section,
            "subsection_name": p["STS"].strip(), "supergroup_name": p["SPG"].strip(),
            "group_name": p["GR"].strip(), "objectid": p["OBJECTID"],
            "geometry": gmba.polygons_only(shapely.make_valid(shapely.geometry.shape(feat["geometry"]))),
        })
    g = gpd.GeoDataFrame(rows, geometry="geometry", crs="EPSG:4326")
    g["supergroup"] = [
        f"{s}-{l}" if l else f"{s} {n}" for s, l, n in zip(g["subsection"], g["sg_letter"], g["supergroup_name"])
    ]
    shared = g["code"].duplicated(keep=False)
    g["key"] = [group_key(r, dup) for r, dup in zip(g.itertuples(), shared)]
    if g["key"].duplicated().any():
        raise ValueError(f"duplicate SOIUSA keys: {sorted(g.loc[g['key'].duplicated(), 'key'])}")
    # A code names one unit. ARPA sometimes adds "i.s.a." ("in the broad sense") to a supergroup's
    # name on some of its groups only (Monti di Tennen, Gruppo dell'Adamello): such variants are
    # listed by `name_variants`, and the unit takes the name most of its groups give.
    for level, name in LEVEL_NAMES.items():
        g[name] = g.groupby(level)[name].transform(lambda s: s.value_counts().index[0])
    return g


LEVEL_NAMES = {"subsection": "subsection_name", "supergroup": "supergroup_name", "section_no": "section_name"}


def name_variants(path: Path = SNAPSHOT) -> dict[str, list[str]]:
    """Units whose groups give their name in more than one form, as ARPA writes them."""
    with path.open(encoding="utf-8") as f:
        feats = [x["properties"] for x in json.load(f)["features"]]
    seen: dict[str, set[str]] = {}
    for p in feats:
        c = parse_code(p["CODICE"])
        for key, name in ((c.subsection, p["STS"]), (c.supergroup, p["SPG"]), (str(c.section), p["SZ"])):
            if key:
                seen.setdefault(key, set()).add(" ".join(name.split()))
    return {k: sorted(v) for k, v in sorted(seen.items()) if len(v) > 1}


def klagenfurt(groups: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """ARPA's additions on the Klagenfurt plain: the groups whose code has no supergroup letter."""
    return groups[groups["sg_letter"] == ""]


def merged(groups: gpd.GeoDataFrame, level: str) -> gpd.GeoDataFrame:
    """One outline per unit of `level` ("supergroup", "subsection" or "section_no"), from its groups."""
    agg = {LEVEL_NAMES[level]: "first", "key": "count"}
    if level == "supergroup":
        agg["subsection"] = "first"  # the subsection it lies in
    out = groups.dissolve(by=level, aggfunc=agg)
    out = out.rename(columns={LEVEL_NAMES[level]: "name", "key": "groups"})
    out["geometry"] = [gmba.polygons_only(shapely.make_valid(geom)) for geom in out.geometry]
    return out


def overlaps(units: gpd.GeoDataFrame, min_km2: float = OVERLAP_KM2) -> list[tuple[str, str, float]]:
    """Pairs of units whose outlines share more than `min_km2`, measured in equal area."""
    ea = units.to_crs(EQUAL_AREA)
    tree = shapely.STRtree(ea.geometry.values)
    left, right = tree.query(ea.geometry.values, predicate="intersects")
    out = []
    keys = list(ea.index)
    for i, j in zip(left, right):
        if i < j:
            km2 = shapely.intersection(ea.geometry.iloc[i], ea.geometry.iloc[j]).area / 1e6
            if km2 > min_km2:
                out.append((keys[i], keys[j], round(km2, 2)))
    return sorted(out, key=lambda t: -t[2])


def gmba_alps(shp: Path = gmba.SHP) -> gpd.GeoDataFrame:
    """GMBA's ranges under the Alps, raw outlines (not the map's simplified ones), with names and levels."""
    attrs = gmba.subtree(gmba.read_attributes(shp), ALPS_GMBA)
    outlines = gmba.read_outlines(attrs["gmba_id"], shp)
    kids = set(attrs["parent_id"].dropna().astype(int))
    a = attrs.set_index("gmba_id")
    return gpd.GeoDataFrame({
        "name": a["Name_EN"].fillna(a["MapName"]), "level": a["Hier_Lvl"].astype(int),
        "parent": a["parent_id"], "leaf": [i not in kids for i in a.index], "feature": a["Feature"],
        "geometry": outlines.loc[a.index].geometry.values,
    }, index=a.index, crs=outlines.crs)


def shares(units: gpd.GeoDataFrame, ranges: gpd.GeoDataFrame) -> pd.DataFrame:
    """Every overlapping (unit, range) pair: shared km², share of the unit, share of the range, IoU."""
    u = units.to_crs(EQUAL_AREA)
    r = ranges.to_crs(EQUAL_AREA)
    tree = shapely.STRtree(r.geometry.values)
    ui, ri = tree.query(u.geometry.values, predicate="intersects")
    rows = []
    for i, j in zip(ui, ri):
        a, b = u.geometry.iloc[i], r.geometry.iloc[j]
        inter = shapely.intersection(a, b).area
        if inter <= 0:
            continue
        rows.append({"unit": u.index[i], "gmba": int(r.index[j]), "km2": inter / 1e6,
                     "of_unit": inter / a.area, "of_range": inter / b.area,
                     "iou": inter / (a.area + b.area - inter)})
    return pd.DataFrame(rows)


def match(subsections: gpd.GeoDataFrame, ranges: gpd.GeoDataFrame) -> pd.DataFrame:
    """For each subsection, its best GMBA range by IoU among the finest ranges, with the runner-up."""
    s = shares(subsections, ranges[ranges["leaf"]])
    s = s.sort_values(["unit", "iou"], ascending=[True, False])
    best = s.groupby("unit").head(1).set_index("unit")
    second = s.groupby("unit").nth(1).set_index("unit")
    best["second"] = second["gmba"].reindex(best.index).astype("Int64")
    best["second_of_unit"] = second["of_unit"].reindex(best.index)
    # one-to-one: the range's own best subsection is this one, and they nearly coincide
    back = s.sort_values("iou", ascending=False).groupby("gmba").head(1).set_index("gmba")["unit"]
    best["mutual"] = [back.get(g) == u for u, g in zip(best.index, best["gmba"])]
    return best


def load_links(path: Path = LINKS) -> dict:
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f)["links"]


def check_links(subsections: gpd.GeoDataFrame, supergroups: gpd.GeoDataFrame, ranges: gpd.GeoDataFrame,
                links: dict) -> list[str]:
    """Problems between the measured match and the reviewed links: empty when they agree.

    Every subsection must have an entry and every entry a subsection. An entry links the subsection to
    one range (`gmba`) or, where GMBA divides it, each of its supergroups to one (`split`, every one of
    its supergroups named). Each link must still measure as recorded: its shares within LINK_TOLERANCE.
    """
    problems = []
    for code in sorted(set(subsections.index) - set(links)):
        problems.append(f"{code}: no entry in soiusa_links.yaml")
    for code in sorted(set(links) - set(subsections.index)):
        problems.append(f"{code}: in soiusa_links.yaml but not in the snapshot")
    measured = {}  # (unit, recorded link) for every link to measure
    for code, e in links.items():
        if code not in subsections.index:
            continue
        if e.get("gmba") is not None:
            measured[code] = e
            continue
        if not e.get("split"):
            problems.append(f"{code}: neither gmba nor split")
            continue
        own = set(supergroups.index[supergroups["subsection"] == code])
        if set(e["split"]) != own:
            problems.append(f"{code}: split names {sorted(e['split'])}, its supergroups are {sorted(own)}")
        measured.update({sg: link for sg, link in e["split"].items() if sg in own})
    s = pd.concat([shares(subsections, ranges), shares(supergroups, ranges)]).set_index(["unit", "gmba"])
    for unit, e in measured.items():
        if (unit, e["gmba"]) not in s.index:
            problems.append(f"{unit}: no longer overlaps GMBA {e['gmba']}")
            continue
        m = s.loc[(unit, e["gmba"])]
        for field in ("of_unit", "iou"):
            if abs(m[field] - e[field]) > LINK_TOLERANCE:
                problems.append(f"{unit}: {field} {m[field]:.2f}, recorded {e[field]:.2f} (GMBA {e['gmba']})")
    return problems


def main() -> int:
    groups = read()
    subs = merged(groups, "subsection")
    ranges = gmba_alps()
    problems = check_links(subs, merged(groups, "supergroup"), ranges, load_links())
    for p in problems:
        print(p)
    print(f"{len(groups)} groups, {len(subs)} subsections; links {'ok' if not problems else 'DIFFER'}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
