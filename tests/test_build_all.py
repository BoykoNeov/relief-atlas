"""The one-command build (pipeline/build_all.py) stays in step with the app and the pipeline."""

import importlib.util
import re
import subprocess
import sys
from pathlib import Path

from pipeline import build_all

ROOT = Path(__file__).resolve().parents[1]


def test_regions_match_the_apps_region_switch():
    text = (ROOT / "app" / "src" / "region.ts").read_text(encoding="utf-8")
    shown = re.findall(r'\{ id: "([a-z_]+)"', text)
    assert build_all.REGIONS == shown


def test_every_step_is_a_real_module():
    for label, module, produces in build_all.REGION_STEPS:
        assert importlib.util.find_spec(module) is not None, f"{label}: {module} not found"
        assert "/" not in produces


def test_list_runs_and_names_every_step():
    result = subprocess.run(
        [sys.executable, "-m", "pipeline.build_all", "--list", "antarctica"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    for label, _, _ in build_all.REGION_STEPS:
        assert f"antarctica: {label}" in result.stdout


def test_unknown_region_is_refused():
    result = subprocess.run(
        [sys.executable, "-m", "pipeline.build_all", "atlas"],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert result.returncode != 0
    assert "unknown continent" in result.stderr
