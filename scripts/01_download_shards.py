"""Download N shards from the YouTube-8M video-level dataset.

YT-8M is distributed as ~3,844 TFRecord shards listed in a download plan.
We fetch the plan, take the first N filenames (deterministic), and download
each one to data/shards/. Existing files with the correct MD5 are skipped,
so this is resumable.

Usage:
    uv run scripts/01_download_shards.py --num 10
    uv run scripts/01_download_shards.py --num 10 --mirror eu
    uv run scripts/01_download_shards.py --partition video/validate --num 5
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

from tqdm import tqdm

PLAN_URL_TEMPLATE = "http://data.yt8m.org/2/download_plans/{kind}_{split}.json"
SHARD_URL_TEMPLATE = "http://{mirror}.data.yt8m.org/2/{kind}/{split}/{filename}"


def md5sum(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch_plan(kind: str, split: str) -> dict[str, str]:
    url = PLAN_URL_TEMPLATE.format(kind=kind, split=split)
    print(f"fetching download plan: {url}")
    with urllib.request.urlopen(url) as r:
        plan = json.loads(r.read())
    return plan["files"]


def download(url: str, dest: Path) -> None:
    with urllib.request.urlopen(url) as r:
        total = int(r.headers.get("Content-Length") or 0)
        with tqdm(total=total, unit="B", unit_scale=True, desc=dest.name) as bar:
            with dest.open("wb") as f:
                while chunk := r.read(1 << 20):
                    f.write(chunk)
                    bar.update(len(chunk))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--num", type=int, default=10, help="how many shards to download")
    ap.add_argument("--mirror", default="us", choices=["us", "eu", "asia"])
    ap.add_argument(
        "--partition",
        default="video/train",
        help="e.g. video/train, video/validate, video/test",
    )
    ap.add_argument("--out", default="data/shards", type=Path)
    args = ap.parse_args()

    kind, split = args.partition.split("/")
    args.out.mkdir(parents=True, exist_ok=True)

    files = fetch_plan(kind, split)
    # Deterministic order so reruns pick the same shards.
    selected = sorted(files.items())[: args.num]
    print(f"selected {len(selected)} of {len(files)} shards")

    for filename, expected_md5 in selected:
        dest = args.out / filename
        if dest.exists() and md5sum(dest) == expected_md5:
            print(f"skip {filename} (already present, md5 ok)")
            continue
        url = SHARD_URL_TEMPLATE.format(
            mirror=args.mirror, kind=kind, split=split, filename=filename
        )
        download(url, dest)
        actual = md5sum(dest)
        if actual != expected_md5:
            print(
                f"md5 mismatch for {filename}: expected {expected_md5}, got {actual}",
                file=sys.stderr,
            )
            return 1

    print(f"done. {len(selected)} shards in {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
