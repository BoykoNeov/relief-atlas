"""Hierarchy check for GMBA v2 (ADR 0003).

Attribute rules (fast, run worldwide):
  - a `Basic` (leaf) feature must not have children
  - the ancestor path must end with the feature's own ID, the parent must exist, sit one level
    up, and have the child's path minus its last entry
Geometry rule (after make_valid, in an equal-area projection):
  - no child may have more than TOLERANCE of its area outside its parent

Known and accepted: "De Long Mountains (nn)" (15806, Alaska) is `Basic` but has a child.

Usage:
    uv run python -m pipeline.features.gmba_check                  # attribute rules, worldwide
    uv run python -m pipeline.features.gmba_check --region atlas   # + geometry rule for a region
    uv run python -m pipeline.features.gmba_check --world          # + geometry rule worldwide (slow)
"""

from __future__ import annotations

import argparse
import sys

import pandas as pd

TOLERANCE = 1e-6
EQUAL_AREA = "EPSG:6933"
KNOWN = {15806}


def basic_with_children(attrs: pd.DataFrame) -> set[int]:
    parents = set(attrs["parent_id"].dropna().astype(int))
    return set(attrs.loc[(attrs["MapUnit"] == "Basic") & attrs["gmba_id"].isin(parents), "gmba_id"])


def path_problems(attrs: pd.DataFrame) -> dict[int, str]:
    by_id = attrs.set_index("gmba_id")
    out = {}
    for g, path, level, parent in zip(attrs["gmba_id"], attrs["path"], attrs["Hier_Lvl"], attrs["parent_id"]):
        if path[-1] != g:
            out[g] = f"path {path} does not end with own id"
        elif len(path) != level:
            out[g] = f"path length {len(path)} != level {level}"
        elif pd.notna(parent):
            parent = int(parent)
            if parent not in by_id.index:
                out[g] = f"parent {parent} missing"
            elif by_id.at[parent, "path"] != path[:-1]:
                out[g] = f"parent {parent} path {by_id.at[parent, 'path']} != {path[:-1]}"
    return out


def check_attributes(attrs: pd.DataFrame, only: set[int] | None = None, known: set[int] = KNOWN) -> list[str]:
    """Problems as messages; features in `known` are skipped, `only` limits the report."""
    def keep(g):
        return g not in known and (only is None or g in only)
    msgs = [f"{g}: Basic but has children" for g in sorted(basic_with_children(attrs)) if keep(g)]
    msgs += [f"{g}: {m}" for g, m in sorted(path_problems(attrs).items()) if keep(g)]
    return msgs


def outside_fractions(attrs: pd.DataFrame, outlines) -> pd.Series:
    """Share of each child's area outside its parent, for children whose parent outline is loaded."""
    proj = outlines.to_crs(EQUAL_AREA).geometry
    rows = attrs[attrs["parent_id"].notna() & attrs["gmba_id"].isin(proj.index)]
    rows = rows[rows["parent_id"].astype(int).isin(proj.index)]
    fractions = {}
    for g, parent in zip(rows["gmba_id"], rows["parent_id"].astype(int)):
        child = proj.at[g]
        fractions[g] = child.difference(proj.at[parent]).area / child.area
    return pd.Series(fractions, dtype=float)


def check_geometry(attrs: pd.DataFrame, outlines, tolerance: float = TOLERANCE) -> list[str]:
    f = outside_fractions(attrs, outlines)
    return [f"{g}: {v:.2e} of its area outside its parent" for g, v in f[f > tolerance].items()]


def main() -> int:
    from pipeline.config import load_region
    from pipeline.features.gmba import read_attributes, read_outlines, subtree

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--region", help="also run the geometry rule for this region")
    ap.add_argument("--world", action="store_true", help="also run the geometry rule worldwide")
    args = ap.parse_args()

    attrs = read_attributes()
    problems = check_attributes(attrs)
    print(f"attribute rules, {len(attrs)} features: {len(problems)} problem(s)")
    if args.world or args.region:
        rows = attrs if args.world else subtree(attrs, load_region(args.region)["gmba_root"])
        outlines = read_outlines(None if args.world else rows["gmba_id"])
        f = outside_fractions(rows, outlines)
        geo = check_geometry(rows, outlines)
        print(f"geometry rule, {len(f)} children: {len(geo)} problem(s); largest outside share {f.max():.1e}")
        problems += geo
    for p in problems:
        print("  " + p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
