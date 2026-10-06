"""Clean-up 2026-10-06 (africa-kagera): a `note:` left between two comment blocks of
river_gapfill.yaml, which YAML silently gave to whichever entry came last before the Asia section
(the Weyib's note, shown on the Ruvyironza since stage 5), is back on its entry; no reviewed YAML file
may repeat a key in one mapping, since the loader keeps the last value without a word."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from pipeline.config import OUT
from pipeline.features import rivers

PIPELINE = Path(rivers.__file__).resolve().parents[1]


class _StrictLoader(yaml.SafeLoader):
    """SafeLoader that records keys repeated within one mapping."""

    repeated: list = []


def _mapping(loader, node, deep=False):
    keys = [loader.construct_object(k, deep=deep) for k, _ in node.value]
    loader.repeated += [(k, node.start_mark.line + 1) for k in set(keys) if keys.count(k) > 1]
    return yaml.SafeLoader.construct_mapping(loader, node, deep)


_StrictLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _mapping)


@pytest.mark.parametrize("path", sorted(PIPELINE.rglob("*.yaml")), ids=lambda p: p.name)
def test_no_key_repeated_in_one_mapping(path):
    _StrictLoader.repeated = []
    with path.open(encoding="utf-8") as f:
        yaml.load(f, Loader=_StrictLoader)
    assert _StrictLoader.repeated == [], f"{path.name}: repeated keys (key, line): {_StrictLoader.repeated}"


def check_weyib_note(path: Path = rivers.GAPFILL) -> None:
    entries = rivers.read_gapfill(path)
    # Only the Weyib carries its note (traced 650 km, Wikidata 450 km), wherever entries are added.
    assert [e["wikidata"] for e in entries if "24,862" in (e.get("note") or "")] == ["Q1717927"]
    assert "Gitega" in {e["wikidata"]: e for e in entries}["Q1878289"]["note"]   # Ruvyironza's own


def test_weyib_and_ruvyironza_keep_their_own_notes():
    check_weyib_note()


@pytest.mark.skipif(not (OUT / "africa" / "rivers.json").exists(), reason="Africa rivers not built")
def test_africa_output_notes():
    by_qid = {r["source_ids"]["wikidata"]: r for r in json.loads((OUT / "africa" / "rivers.json").read_text("utf-8"))["rivers"]
              if r["source_ids"].get("wikidata")}
    assert "24,862 km²" in by_qid["Q1717927"]["note"]
    assert "Gitega" in by_qid["Q1878289"]["note"]
