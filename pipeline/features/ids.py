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
    if not path.exists():
        return {}
    with path.open(encoding="utf-8", newline="") as f:
        return {(r["source"], r["source_id"]): r["id"] for r in csv.DictReader(f)}


def _number(internal_id: str) -> int:
    return int(internal_id.removeprefix(PREFIX))


def _sort_key(key: tuple[str, str]) -> tuple:
    source, source_id = key
    return (source, int(source_id)) if source_id.isdigit() else (source, float("inf"), source_id)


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
