"""Build everything the app needs, from nothing, in one command.

    uv run python -m pipeline.build_all                 # all seven continents (many hours)
    uv run python -m pipeline.build_all europe          # one continent (a good first try)
    uv run python -m pipeline.build_all --list          # show the steps without running them

Order: download the sources (pipeline/sources/fetch.py, about 5.6 GB), copy the map font, then for
each continent: its land, mountains, rivers, plains/plateaus/deserts, peaks and the relief basemap.
Each continent's steps write to data/out/<region>/.

Safe to stop and start again: a step whose output file already exists is skipped (`--redo` runs
them all again), and the downloader skips files it already has. A step that fails stops the build
and prints which one, so the same command picks up from there after the cause is fixed.

The Atlas region (north-west Africa) is not built: the app no longer shows it.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "out"

# What the app's region switch shows, in its order (app/src/region.ts).
REGIONS = ["africa", "asia", "europe", "south_america", "north_america", "oceania", "antarctica"]

# (label, module, file the step writes under data/out/<region>/). The order matters:
# mountains first (peaks and terrain read them), land first of all.
REGION_STEPS = [
    ("land", "pipeline.features.focus", "land.geojson"),
    ("mountains", "pipeline.features.gmba", "mountains.json"),
    ("rivers", "pipeline.features.rivers", "rivers.json"),
    ("plains, plateaus, deserts", "pipeline.features.terrain", "terrain.json"),
    ("peaks", "pipeline.features.peaks", "peaks_map.json"),
    ("relief basemap", "pipeline.raster.basemap", "basemap.pmtiles"),
]

MIN_FREE_GB = 12  # raw sources 5.6 GB, working files 0.7 GB, output 0.6 GB, plus room to spare


def run(cmd: list[str], label: str) -> None:
    print(f"\n=== {label}\n    $ {' '.join(cmd)}", flush=True)
    started = time.monotonic()
    result = subprocess.run(cmd, cwd=ROOT)
    minutes = (time.monotonic() - started) / 60
    if result.returncode != 0:
        print(f"\nFAILED: {label} (exit code {result.returncode}, after {minutes:.1f} min).")
        print("Fix the cause and run the same command again: finished steps are skipped.")
        sys.exit(result.returncode)
    print(f"    done in {minutes:.1f} min", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("regions", nargs="*", help=f"continents to build (default: all of {', '.join(REGIONS)})")
    ap.add_argument("--list", action="store_true", help="show the steps and which are already done, then stop")
    ap.add_argument("--redo", action="store_true", help="run every step again, even if its output exists")
    ap.add_argument("--skip-fetch", action="store_true", help="do not run the downloader (sources already in data/raw)")
    args = ap.parse_args()

    regions = args.regions or REGIONS
    unknown = [r for r in regions if r not in REGIONS]
    if unknown:
        ap.error(f"unknown continent {', '.join(unknown)}; choose from {', '.join(REGIONS)}")

    py = [sys.executable]
    steps: list[tuple[str, list[str], Path | None]] = []
    if not args.skip_fetch:
        steps.append(("download the data sources", py + ["pipeline/sources/fetch.py"], None))
    steps.append(("copy the map font", py + ["-m", "pipeline.build.fonts"], OUT / "fonts" / "OFL.txt"))
    for region in regions:
        for label, module, produces in REGION_STEPS:
            steps.append((f"{region}: {label}", py + ["-m", module, region], OUT / region / produces))

    if args.list:
        for label, cmd, produces in steps:
            state = "done   " if produces and produces.exists() else "to do  "
            print(f"{state} {label}")
        return 0

    free_gb = shutil.disk_usage(ROOT).free / 1e9
    if free_gb < MIN_FREE_GB:
        print(f"Only {free_gb:.0f} GB free on this drive; the build needs about {MIN_FREE_GB} GB. Free some space first.")
        return 1

    for label, cmd, produces in steps:
        if produces and produces.exists() and not args.redo:
            print(f"skip: {label} (already built: {produces.relative_to(ROOT)})")
            continue
        run(cmd, label)

    print("\nBuild finished. Start the app with 'Start Relief Atlas.bat' (Windows) or 'npm run dev --prefix app'.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
