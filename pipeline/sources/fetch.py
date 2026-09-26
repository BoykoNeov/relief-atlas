"""Fetch data sources listed in manifest.yaml into data/raw/.

Safe to re-run: a file that is already present with the recorded sha256 is skipped.
Remote-only sources (read via /vsicurl/) are never downloaded; with --check-remote
their size is compared with the manifest.

Usage:
    uv run python pipeline/sources/fetch.py              # all download sources
    uv run python pipeline/sources/fetch.py gmba_v2_standard
    uv run python pipeline/sources/fetch.py --check-remote
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import zipfile
from pathlib import Path

import requests
import yaml

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = Path(__file__).with_name("manifest.yaml")
RAW = ROOT / "data" / "raw"
CHUNK = 1 << 20


def load_manifest() -> dict:
    with MANIFEST.open(encoding="utf-8") as f:
        return yaml.safe_load(f)["sources"]


def file_hashes(path: Path) -> tuple[str, str]:
    sha, md5 = hashlib.sha256(), hashlib.md5()
    with path.open("rb") as f:
        while chunk := f.read(CHUNK):
            sha.update(chunk)
            md5.update(chunk)
    return sha.hexdigest(), md5.hexdigest()


def download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".part")
    with requests.get(url, stream=True, timeout=60) as r:
        r.raise_for_status()
        total = int(r.headers.get("Content-Length", 0))
        done = 0
        with part.open("wb") as f:
            for chunk in r.iter_content(CHUNK):
                f.write(chunk)
                done += len(chunk)
                if total:
                    print(f"\r  {done / 1e6:7.1f} / {total / 1e6:.1f} MB", end="", flush=True)
        print()
    part.replace(dest)


def verify(src_id: str, src: dict, path: Path) -> bool:
    """True if the file matches every checksum the manifest records."""
    if src.get("bytes") and path.stat().st_size != src["bytes"]:
        print(f"  size mismatch: {path.stat().st_size} != {src['bytes']}")
        return False
    sha, md5 = file_hashes(path)
    if src.get("server_md5") and md5 != src["server_md5"]:
        print(f"  md5 mismatch: {md5} != {src['server_md5']}")
        return False
    if src.get("sha256"):
        if sha != src["sha256"]:
            print(f"  sha256 mismatch: {sha} != {src['sha256']}")
            return False
    else:
        print(f"  no sha256 recorded yet; record in manifest.yaml under {src_id}:")
        print(f"    sha256: {sha}")
    return True


def extract(path: Path) -> None:
    target = path.with_suffix("")
    if target.is_dir() and any(target.iterdir()):
        print(f"  already extracted: {target.relative_to(ROOT)}")
        return
    with zipfile.ZipFile(path) as z:
        z.extractall(target)
    print(f"  extracted to {target.relative_to(ROOT)}")


def fetch(src_id: str, src: dict) -> bool:
    path = RAW / src["path"]
    print(f"{src_id}: {path.relative_to(ROOT)}")
    if path.exists() and src.get("sha256") and verify(src_id, src, path):
        print("  present, checksum ok, skipping download")
    else:
        if path.exists():
            print("  present but unverified, re-downloading")
        download(src["url"], path)
        if not verify(src_id, src, path):
            return False
    if src.get("extract"):
        extract(path)
    return True


def check_remote(src_id: str, src: dict) -> bool:
    r = requests.head(src["url"], allow_redirects=True, timeout=30)
    size = int(r.headers.get("Content-Length", -1))
    ok = r.ok and size == src.get("bytes")
    print(f"{src_id}: HTTP {r.status_code}, {size} bytes {'ok' if ok else 'MISMATCH'}")
    return ok


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ids", nargs="*", help="source ids (default: all)")
    ap.add_argument("--check-remote", action="store_true", help="check remote-only sources instead")
    args = ap.parse_args()

    sources = load_manifest()
    unknown = set(args.ids) - set(sources)
    if unknown:
        print(f"unknown source ids: {', '.join(sorted(unknown))}")
        return 2
    selected = {k: v for k, v in sources.items() if not args.ids or k in args.ids}

    wanted = "remote" if args.check_remote else "download"
    run = check_remote if args.check_remote else fetch
    ok = all([run(k, v) for k, v in selected.items() if v["access"] == wanted])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
