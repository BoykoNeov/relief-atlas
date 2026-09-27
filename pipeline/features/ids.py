"""Stable internal feature IDs (ADR 0004).

The mapping from source IDs to internal IDs lives in `feature_ids.csv`, next to this file and
committed to git: it cannot be regenerated, because quiz progress is keyed on internal IDs.
The file is append-only. Known source IDs keep their internal ID; new ones get the next number,
in sorted order, so two fresh runs over the same input produce the same file.

Internal IDs are opaque ("f000001"). They encode neither the source nor the feature type.
"""

from __future__ import annotations

import csv
from pathlib import Path

ID_FILE = Path(__file__).with_name("feature_ids.csv")
FIELDS = ["id", "source", "source_id"]
PREFIX = "f"
WIDTH = 6


def read_ids(path: Path = ID_FILE) -> dict[tuple[str, str], str]:
    """{(source, source_id): internal ID}. Fails when the file gives one source ID two internal IDs."""
    if not path.exists():
        return {}
    out: dict[tuple[str, str], str] = {}
    with path.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            k = (r["source"], r["source_id"])
            if out.setdefault(k, r["id"]) != r["id"]:
                raise ValueError(f"{path.name}: {k} has two IDs, {out[k]} and {r['id']}")
    return out


def _number(internal_id: str) -> int:
    return int(internal_id.removeprefix(PREFIX))


def _sort_key(key: tuple[str, str]) -> tuple:
    source, source_id = key
    return (source, int(source_id)) if source_id.isdigit() else (source, float("inf"), source_id)


def assign_linked(groups: list[list[tuple[str, str]]], path: Path = ID_FILE,
                  may_merge: frozenset = frozenset()) -> list[str]:
    """Internal IDs for features known under several source IDs (e.g. one peak in GeoNames and Wikidata).

    Each group lists one feature's (source, source_id) keys, preferred key first. A group reuses
    the internal ID of any key already in `path`; a new group gets the next number (in order of
    preferred key). Every key of a group is recorded, so the feature keeps its ID when it is later
    found under only one of them. Fails when a group's keys already point to two different IDs
    (two features merged) or two groups resolve to the same ID (one feature split): both would
    silently move quiz progress, so they need a decision.

    `may_merge`: keys that a reviewed decision (e.g. peak_overrides.yaml) joined on purpose. A
    group containing one of them may merge IDs: it keeps the lowest, and the others stay in the
    file, unused, so the result is the same on every run.
    """
    known = read_ids(path)
    groups = [[(s, str(i)) for s, i in g] for g in groups]
    owner: dict[tuple[str, str], list] = {}
    for g in groups:
        for k in set(g):
            if owner.setdefault(k, g) is not g:
                raise ValueError(f"{k} is in two features, {owner[k]} and {g}: one source ID must be one feature")
    resolved: list[str | None] = []
    for g in groups:
        found = {known[k] for k in g if k in known}
        if len(found) > 1:
            if not may_merge.intersection(g):
                raise ValueError(f"keys {g} already have different IDs {sorted(found)}: features merged")
            found = {min(found, key=_number)}
        resolved.append(found.pop() if found else None)
    seen: dict[str, list] = {}
    for g, i in zip(groups, resolved):
        if i:
            if i in seen:
                raise ValueError(f"{i} is claimed by {seen[i]} and {g}: feature split")
            seen[i] = g

    nxt = max((_number(i) for i in known.values()), default=0) + 1
    order = sorted((n for n, i in enumerate(resolved) if i is None), key=lambda n: _sort_key(groups[n][0]))
    for n in order:
        resolved[n] = f"{PREFIX}{nxt:0{WIDTH}d}"
        nxt += 1
    new_rows = [(k, i) for g, i in zip(groups, resolved) for k in g if k not in known]
    new_rows.sort(key=lambda r: (_number(r[1]), _sort_key(r[0])))
    if new_rows:
        is_new_file = not path.exists()
        with path.open("a", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
            if is_new_file:
                w.writeheader()
            for (src, sid), internal in new_rows:
                w.writerow({"id": internal, "source": src, "source_id": sid})
    return resolved  # type: ignore[return-value]


def assign_ids(source: str, source_ids, path: Path = ID_FILE) -> dict[str, str]:
    """Return {source_id: internal_id} for `source_ids`, appending new ones to `path`."""
    known = read_ids(path)
    wanted = {(source, str(s)) for s in source_ids}
    new = sorted(wanted - known.keys(), key=_sort_key)
    if new:
        nxt = max((_number(i) for i in known.values()), default=0) + 1
        is_new_file = not path.exists()
        with path.open("a", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
            if is_new_file:
                w.writeheader()
            for n, (src, sid) in enumerate(new, start=nxt):
                internal = f"{PREFIX}{n:0{WIDTH}d}"
                w.writerow({"id": internal, "source": src, "source_id": sid})
                known[(src, sid)] = internal
    return {sid: known[(src, sid)] for src, sid in wanted}
