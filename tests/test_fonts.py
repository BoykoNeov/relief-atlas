"""The map's label font (ADR 0013): the files the app serves, their weights, and whether they hold every
character the map labels. Skips when the fonts are not fetched or a map's outputs are not built."""

from __future__ import annotations

import json
import unicodedata

import pytest
from fontTools.ttLib import TTFont

from pipeline.build import fonts
from pipeline.config import OUT
from pipeline.sources.fetch import RAW, load_manifest

MANIFEST = load_manifest()
FILES = {s: RAW / MANIFEST[s]["path"] for s in fonts.SOURCES}
MAPS = ["africa", "asia", "europe", "south_america"]  # app/src/region.ts

needs_fonts = pytest.mark.skipif(
    not all(p.exists() for p in FILES.values()), reason="fonts not fetched (pipeline/sources/fetch.py)")


@needs_fonts
def test_build_copies_checked_files(tmp_path):
    written = fonts.build(tmp_path)
    assert sorted(p.name for p in written) == sorted(p.name for p in FILES.values())
    for src_id, path in FILES.items():
        assert fonts.sha256(tmp_path / path.name) == MANIFEST[src_id]["sha256"]


@needs_fonts
@pytest.mark.parametrize("src_id, weight, italic", [
    ("font_eb_garamond_medium", 500, False),
    ("font_eb_garamond_semibold", 600, False),
    ("font_eb_garamond_medium_italic", 500, True),
])
def test_static_weights(src_id, weight, italic):
    """MapLibre gives a font file no weight of its own, so each weight must be its own static file."""
    font = TTFont(FILES[src_id])
    assert "fvar" not in font, "a variable font draws at its default weight only"
    assert font["OS/2"].usWeightClass == weight
    assert bool(font["OS/2"].fsSelection & 1) == italic


def labelled_names(region: str) -> list[str]:
    """Every name the map can draw as text: ranges with a label point, plains, plateaus and deserts,
    rivers and named peaks (ADR 0013, stage 2)."""
    d = OUT / region
    mountains = json.loads((d / "mountains.json").read_text(encoding="utf-8"))["features"]
    terrain = json.loads((d / "terrain.json").read_text(encoding="utf-8"))["features"]
    rivers = json.loads((d / "rivers.json").read_text(encoding="utf-8"))["rivers"]
    peaks = json.loads((d / "peaks_map.json").read_text(encoding="utf-8"))
    return ([f["name"] for f in mountains if f.get("display", {}).get("label") and f.get("name")]
            + [t["name"] for t in terrain] + [r["name"] for r in rivers]
            + [p[4] for p in peaks["points"] if p[4]])  # PeakPoint: id, lon, lat, min_zoom, name, ...


def left_to_browser(ch: str) -> bool:
    """Scripts EB Garamond does not cover, which MapLibre draws with the browser's own fonts: Chinese
    and Arabic peak names, and full-width signs in them (one source writes "Gunung Chondong （Ulu
    Kinta)"). Any other character missing from the font fails the test (ADR 0013)."""
    return unicodedata.name(ch, "").startswith(("CJK ", "ARABIC ", "FULLWIDTH "))


@needs_fonts
@pytest.mark.skipif(not all((OUT / r / "peaks_map.json").exists() for r in MAPS), reason="maps not built")
def test_font_covers_labels():
    chars: dict[str, str] = {}
    for region in MAPS:
        for name in labelled_names(region):
            for ch in name:
                chars.setdefault(ch, f"{region}: {name}")
    for src_id in ("font_eb_garamond_medium", "font_eb_garamond_semibold", "font_eb_garamond_medium_italic"):
        cmap = TTFont(FILES[src_id]).getBestCmap()
        missing = {ch: where for ch, where in chars.items() if ord(ch) not in cmap and not left_to_browser(ch)}
        assert not missing, f"{src_id} lacks {missing}"
