"""The stricter rule for terrain points on the Asia map (owner's choice, 2026-10-06; as ADR 0009 stage 4
for Africa): a point needs an article in a Wikipedia other than Cebuano's. Checked on the built
terrain.json."""

from __future__ import annotations

import json

import pytest

from pipeline.config import OUT, load_region

TERRAIN_OUT = OUT / "asia" / "terrain.json"


def test_asia_terrain_asks_for_one_real_wikipedia():
    assert load_region("asia")["terrain"]["min_wikipedias"] == 1


@pytest.mark.skipif(not TERRAIN_OUT.exists(), reason="Asia terrain not built")
def test_asia_points_left_out_for_too_few_wikipedias():
    with TERRAIN_OUT.open(encoding="utf-8") as f:
        index = json.load(f)
    # Suna-Senrigahama (Aso) and Mesr Desert (Iran): Cebuano Wikipedia and Commons only.
    assert index["stats"]["points_left_out_few_wikipedias"] == ["Q31454863", "Q31861551"]
    by_qid = {f["source_ids"]["wikidata"]: f for f in index["features"] if f["source_ids"]["wikidata"]}
    assert not by_qid.keys() & {"Q31454863", "Q31861551"}
    # The Japanese plains ADR 0009 stage 4 named as at risk under a rule of two articles stay.
    names = {f["name"] for f in index["features"]}
    for name in ("Shōnai Plain", "Akita Plain", "Tottori Plain"):
        assert name in names, name
