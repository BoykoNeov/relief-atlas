"""Copy the map's label font into data/out/fonts, where the app serves it (ADR 0013).

MapLibre draws map labels from these files itself (the style's `font-faces`), so no glyph files are
built. One static file per weight and style the labels use; the OFL licence text goes with them.

Usage:
    uv run python pipeline/sources/fetch.py font_eb_garamond_medium font_eb_garamond_semibold \
        font_eb_garamond_medium_italic font_eb_garamond_ofl
    uv run python -m pipeline.build.fonts
"""

from __future__ import annotations

import hashlib
import shutil
import sys
from pathlib import Path

from pipeline.sources.fetch import RAW, ROOT, load_manifest

OUT = ROOT / "data" / "out" / "fonts"
# Manifest IDs of the files the app serves; app/src/MapView.tsx names each file in `font-faces`.
SOURCES = [
    "font_eb_garamond_medium",
    "font_eb_garamond_semibold",
    "font_eb_garamond_medium_italic",
    "font_eb_garamond_ofl",
]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(out: Path = OUT) -> list[Path]:
    """Copy each font file, checked against the manifest, into `out`. Returns the files written."""
    manifest = load_manifest()
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for src_id in SOURCES:
        src = manifest[src_id]
        path = RAW / src["path"]
        if not path.exists():
            raise SystemExit(f"{src_id}: {path} is missing; run pipeline/sources/fetch.py {src_id}")
        if sha256(path) != src["sha256"]:
            raise SystemExit(f"{src_id}: {path} does not match the manifest's sha256; fetch it again")
        dest = out / path.name
        shutil.copyfile(path, dest)
        written.append(dest)
    return written


def main() -> int:
    for path in build():
        print(f"  {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
