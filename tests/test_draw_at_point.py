"""`draw_at` with `point`: a peak drawn at a Wikidata item's second (or later) point (2026-10-06)."""
import pytest

from tests.test_europe import NO_NE, _gn, _overrides, _wd


def test_draw_at_point_picks_the_items_nth_point():
    from pipeline.features import peaks

    gn = _gn([{"geonameid": "1", "name": "Loolmalasin", "lon": "35.75", "lat": "-3.05", "elevation": ""}])
    wd = [_wd("Q5", [[35.70, -3.10], [35.77, -3.04]], geonames=["1"], heights=[3682])]
    o = _overrides(draw_at={("wikidata", "Q5")}, draw_point={("wikidata", "Q5"): 2})
    recs, _ = peaks.merge(gn, wd, NO_NE, o)
    assert recs[0]["coord"] == [35.77, -3.04]
    recs, _ = peaks.merge(gn, wd, NO_NE, _overrides(draw_at={("wikidata", "Q5")}))
    assert recs[0]["coord"] == [35.70, -3.10]                          # the first point by default


def test_draw_at_point_beyond_the_items_points_stops_the_build():
    from pipeline.features import peaks

    gn = _gn([{"geonameid": "1", "name": "A", "lon": "0", "lat": "0", "elevation": ""}])
    wd = [_wd("Q5", [[1, 1]], geonames=["1"])]
    o = _overrides(draw_at={("wikidata", "Q5")}, draw_point={("wikidata", "Q5"): 2})
    with pytest.raises(ValueError, match="point 2"):
        peaks.merge(gn, wd, NO_NE, o)


def test_read_overrides_refuses_two_points_for_one_key(tmp_path):
    from pipeline.features import peaks

    f = tmp_path / "o.yaml"
    f.write_text("draw_at:\n  - {key: 'wikidata:Q5', point: 2, why: a}\n  - {key: 'wikidata:Q5', why: b}\n",
                 encoding="utf-8")
    with pytest.raises(ValueError, match="two different points"):
        peaks.read_overrides(f)
    f.write_text("draw_at:\n  - {key: 'wikidata:Q5', point: 2, why: a}\n  - {key: 'wikidata:Q5', point: 2, why: b}\n",
                 encoding="utf-8")
    assert peaks.read_overrides(f)["draw_point"] == {("wikidata", "Q5"): 2}
    f.write_text("draw_at:\n  - {key: 'geonames:1', point: 2, why: a}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Wikidata items only"):
        peaks.read_overrides(f)
