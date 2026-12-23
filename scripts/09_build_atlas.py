"""Bake all cell thumbnails into a single atlas image for map view.

Map view used to draw 10k <img>s into a canvas, which OOMed mobile
Safari. This script produces ONE image — laid out in the SOM grid —
so the client renders a single drawable.

Reads:
    data/som.json    cells with youtube_id + (x, y)

Writes:
    data/atlas.jpg   tile_size * grid_w  x  tile_size * grid_h, JPEG
    data/atlas.json  {tile_size, grid: [H, W], missing: <count>}

Each tile is YouTube's `mqdefault.jpg` (320x180), center-cropped to a
square, downsized to `--tile` px. Concurrent fetch with bounded
parallelism so we don't get rate-limited.

Usage:
    uv run scripts/09_build_atlas.py
    uv run scripts/09_build_atlas.py --tile 96 --workers 24
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from io import BytesIO
from pathlib import Path

import requests
from PIL import Image
from tqdm import tqdm

THUMB_URL = "https://i.ytimg.com/vi/{id}/mqdefault.jpg"
EMPTY_COLOR = (17, 17, 17)  # matches CSS map background


def fetch_tile(session: requests.Session, youtube_id: str, tile: int) -> Image.Image | None:
    try:
        r = session.get(THUMB_URL.format(id=youtube_id), timeout=10)
    except requests.RequestException:
        return None
    if r.status_code != 200 or not r.content:
        return None
    try:
        img = Image.open(BytesIO(r.content)).convert("RGB")
    except Exception:
        return None
    # Center-crop to square, then resize.
    s = min(img.width, img.height)
    left = (img.width - s) // 2
    top = (img.height - s) // 2
    img = img.crop((left, top, left + s, top + s))
    return img.resize((tile, tile), Image.LANCZOS)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--som", default="data/som.json", type=Path)
    ap.add_argument("--out-image", default="data/atlas.jpg", type=Path)
    ap.add_argument("--out-meta", default="data/atlas.json", type=Path)
    ap.add_argument("--tile", type=int, default=64, help="tile size in px")
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--quality", type=int, default=82)
    args = ap.parse_args()

    som = json.loads(args.som.read_text())
    H, W = som["grid"]
    tile = args.tile
    print(f"building {W * tile}x{H * tile} atlas ({tile}px tiles, {W}x{H} grid)")

    atlas = Image.new("RGB", (W * tile, H * tile), EMPTY_COLOR)
    tasks = [c for c in som["cells"] if c.get("youtube_id")]
    print(f"{len(tasks)} cells with a youtube_id")

    session = requests.Session()
    missing = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(fetch_tile, session, c["youtube_id"], tile): c
                   for c in tasks}
        for fut in tqdm(as_completed(futures), total=len(futures), desc="thumbs"):
            cell = futures[fut]
            img = fut.result()
            if img is None:
                missing += 1
                continue
            atlas.paste(img, (cell["x"] * tile, cell["y"] * tile))

    args.out_image.parent.mkdir(parents=True, exist_ok=True)
    atlas.save(args.out_image, format="JPEG", quality=args.quality, optimize=True)
    meta = {"tile_size": tile, "grid": [H, W], "missing": missing}
    args.out_meta.write_text(json.dumps(meta))

    size = args.out_image.stat().st_size
    print(f"wrote {args.out_image} ({size / 1024:.0f} KB)")
    print(f"wrote {args.out_meta}: {meta}")
    print(f"missing thumbnails: {missing} / {len(tasks)} ({missing/len(tasks):.1%})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
