"""`uv run pytest --changed`: the whole suite except the slow tests that the uncommitted changes cannot
affect. Plain `uv run pytest` still runs everything.

The slow tests (listed below by name, from a timed run of 2026-10-16) rebuild a map's peaks, rivers,
terrain or basemap in memory, or read a large built file; together they take about 13 of the suite's
15 minutes. Each is filed under the layers whose fix files or built files it reads. A slow test runs
when its own file changed or a fix file of one of its layers did; any other change (pipeline code
included: the layers' modules import from one another) runs it too unless the change is known to touch
no layer (docs, the app). Layers are chosen per file, never per map: the fix files'
section comments do not name the map reliably, and a river entry can be drawn on two maps.

The tests that check a review read the built files in data/out, so re-run the map's data step before
the tests; `--changed` warns when no map's built file is newer than a changed fix file (no map rebuilt).

`--changed-paths a,b` takes the list of changed files instead of asking git (to try the rule).
"""

from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Slow tests: "file::test" or "file::fixture=name" (every test there using that module fixture).
SLOW = {
    "tests/test_asia.py::test_asia_rivers_stage2": {"rivers"},                       # 386 s
    "tests/test_asia.py::test_africa_river_snapshot_is_not_widened_by_asia": {"rivers"},
    "tests/test_asia.py::test_asia_terrain_reviewed_fixes": {"terrain"},
    "tests/test_terrain.py::fixture=atlas": {"terrain"},
    "tests/test_africa_review.py::fixture=africa_terrain": {"terrain"},
    "tests/test_europe_terrain_review.py::fixture=index": {"terrain"},
    "tests/test_south_america_terrain.py::fixture=index": {"terrain"},
    "tests/test_north_america_terrain.py::fixture=index": {"terrain"},
    "tests/test_europe_rivers_20.py::test_band_rivers_are_on_the_europe_map_only": {"rivers"},
    "tests/test_europe.py::test_terek_is_on_the_europe_map_only": {"rivers"},
    "tests/test_africa_review.py::test_africa_rivers_stage3": {"rivers"},
    "tests/test_rivers.py::fixture=atlas": {"rivers"},
    "tests/test_rivers.py::test_atlas_unchecked_rivers_are_left_out": {"rivers"},
    "tests/test_basemap.py::test_atlas_low_zoom_render": {"basemap"},
    "tests/test_basemap.py::test_strips_draw_the_same_tiles_as_one_piece": {"basemap"},
    "tests/test_peaks.py::fixture=atlas": {"peaks"},                                  # 56 s
    "tests/test_asia_peaks_lesser.py::fixture=peaks": {"peaks"},
    "tests/test_asia_peaks_near.py::fixture=peaks": {"peaks"},
    "tests/test_asia_peaks_1_2km.py::fixture=peaks": {"peaks"},
    "tests/test_europe_peaks_lesser.py::test_lesser_peak_overrides": {"peaks"},
    "tests/test_europe_peaks_lesser.py::test_lesser_peaks_built": {"peaks"},
    "tests/test_gmba.py::fixture=atlas": {"mountains"},
    "tests/test_africa_asia_cleanup.py::fixture=asia_peaks": {"peaks"},
    "tests/test_europe_americas_cleanup.py::fixture=peaks": {"peaks"},
    "tests/test_europe_americas_decisions.py::fixture=peaks": {"peaks"},
    "tests/test_africa_asia_decisions.py::test_shown_heights_where_two_records_agree": {"peaks"},
    "tests/test_peak_qualifiers.py::fixture=peaks": {"peaks"},
    "tests/test_soiusa.py::fixture=measured": {"soiusa"},                          # reads GMBA
    "tests/test_soiusa_map.py::test_europe_build_is_reproducible": {"mountains", "soiusa"},  # Europe's mountains
    "tests/test_range_colours.py::test_touching_ranges_never_share_a_colour": {"mountains"},  # 21 s, all maps
}

# What a changed fix file can affect. Only data files: the layers' code imports from one another
# (rivers.py from peaks.py), so a changed .py file, like any file matched by none of these, runs every
# slow test.
LAYER_FILES = {
    "peaks": ["pipeline/features/peak_overrides.yaml"],
    "rivers": ["pipeline/features/river_overrides.yaml", "pipeline/features/river_gapfill.yaml"],
    "terrain": ["pipeline/features/terrain_overrides.yaml", "pipeline/features/local_words.yaml"],
    "basemap": ["pipeline/raster/basemap.yaml"],
    "soiusa": ["pipeline/features/soiusa_links.yaml", "pipeline/features/soiusa_names.yaml"],
}
# Touch no layer's results: no slow test runs for them (the quick tests still run).
NO_LAYER = ["docs/", "app/", "CLAUDE.md", ".gitignore", "Start Relief Atlas.bat"]
# Built files a review test reads, per layer, to compare with the changed fix files' times.
BUILT = {"peaks": "peaks.json", "rivers": "rivers.json", "terrain": "terrain.json"}


def pytest_addoption(parser):
    g = parser.getgroup("changed", "run only the slow tests the uncommitted changes can affect")
    g.addoption("--changed", action="store_true", help="skip slow tests whose layers did not change")
    g.addoption("--changed-paths", default=None, help="comma-separated changed files (instead of git)")


def changed_files(config) -> list[str]:
    given = config.getoption("--changed-paths")
    if given is not None:
        return [p.strip().replace("\\", "/") for p in given.split(",") if p.strip()]

    def git(*args):
        return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True,
                              check=True).stdout.splitlines()
    # Staged and unstaged changes against the last commit, deletions and both sides of a rename,
    # and new files not yet added.
    return sorted(set(git("diff", "HEAD", "--name-only", "--no-renames"))
                  | set(git("ls-files", "--others", "--exclude-standard")))


def layers_of(path: str) -> set[str] | None:
    """The layers a changed file can affect; None: any (shared code, sources, tests' own setup)."""
    if any(path == p or path.startswith(p) for p in NO_LAYER):
        return set()
    if path.startswith("tests/") and path != "tests/conftest.py":
        return set()          # a changed test file runs itself whole (see `selected`)
    hit = {layer for layer, pats in LAYER_FILES.items()
           if any(path == p or (p.endswith("/") and path.startswith(p)) for p in pats)}
    return hit or None


def slow_layers(item) -> set[str] | None:
    file = item.nodeid.split("::")[0]
    name = item.originalname or item.name
    found = SLOW.get(f"{file}::{name}")
    for fixture in item.fixturenames:
        found = found or SLOW.get(f"{file}::fixture={fixture}")
    return found


def pytest_configure(config):
    config._changed_report = []


def pytest_collection_modifyitems(config, items):
    if not config.getoption("--changed") and config.getoption("--changed-paths") is None:
        return
    report = config._changed_report
    paths = changed_files(config)
    per_path = {p: layers_of(p) for p in paths}
    unknown = [p for p, layers in per_path.items() if layers is None]
    layers = set().union(*[v for v in per_path.values() if v]) if per_path else set()
    test_files = {p for p in paths if p.startswith("tests/") and p.endswith(".py")}
    report.append(f"--changed: {len(paths)} changed file(s); layers: {', '.join(sorted(layers)) or 'none'}")
    if not paths:
        report.append("--changed: nothing uncommitted, so no slow test runs. It reads uncommitted changes only: "
                      "run it before committing; for a change already committed, run the whole suite or "
                      "pass its files with --changed-paths")
    if unknown:
        report.append("--changed: every slow test runs, for " + ", ".join(unknown))
        warn_stale(paths, report)
        return
    keep, skip = [], []
    for item in items:
        slow = slow_layers(item)
        if slow is None or slow & layers or item.nodeid.split("::")[0] in test_files:
            keep.append(item)
        else:
            skip.append(item)
    if skip:
        config.hook.pytest_deselected(items=skip)
        items[:] = keep
    report.append(f"--changed: {len(skip)} slow test(s) left out, "
                  f"{sum(1 for i in keep if slow_layers(i) is not None)} slow test(s) run")
    warn_stale(paths, report)


def warn_stale(paths: list[str], report: list[str]) -> None:
    """Warn when no map's built file of a layer is newer than its changed fix files: no map was rebuilt
    since the edit. (Only the map an edit is for gets rebuilt, so the others are always older.)"""
    for layer, built in BUILT.items():
        changed = [ROOT / p for p in paths if p in LAYER_FILES[layer] and (ROOT / p).exists()]
        if not changed or not (ROOT / "data" / "out").is_dir():
            continue
        newest = max(p.stat().st_mtime for p in changed)
        times = [(d / built).stat().st_mtime for d in (ROOT / "data" / "out").iterdir() if (d / built).exists()]
        if times and max(times) < newest:
            report.append(f"--changed: WARNING no map's {built} was built after the {layer} fix files were edited; "
                          f"the review tests read the old files: re-run the {layer} step for the map the edit is for")


def pytest_report_collectionfinish(config, start_path, items):
    return config._changed_report
