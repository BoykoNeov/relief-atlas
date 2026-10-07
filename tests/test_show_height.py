"""`show_height`: a reviewed record whose stated height a peak shows first (2026-10-07)."""
import pytest

from tests.test_europe import NO_NE, _gn, _overrides, _wd


def test_show_height_puts_the_named_records_height_first():
    from pipeline.features import peaks

    # Shivapuri: a merged Wikidata item's 1,731 m would show before GeoNames' 2,700 m.
    gn = _gn([{"geonameid": "1", "name": "Shivapuri", "lon": "85.39", "lat": "27.81", "elevation": "2700"}])
    wd = [_wd("Q5", [[85.39, 27.81]], geonames=["1"], heights=[1731])]
    recs, _ = peaks.merge(gn, wd, NO_NE, _overrides())
    assert recs[0]["heights"][0]["value"] == 1731
    recs, _ = peaks.merge(gn, wd, NO_NE, _overrides(show_height={("geonames", "1")}))
    assert [h["value"] for h in recs[0]["heights"]] == [2700, 1731]


def test_show_height_on_a_record_without_a_height_stops_the_build():
    from pipeline.features import peaks

    gn = _gn([{"geonameid": "1", "name": "A", "lon": "0", "lat": "0", "elevation": ""}])
    wd = [_wd("Q5", [[0, 0]], geonames=["1"], heights=[1000])]
    with pytest.raises(ValueError, match="no stated height"):
        peaks.merge(gn, wd, NO_NE, _overrides(show_height={("geonames", "1")}))
