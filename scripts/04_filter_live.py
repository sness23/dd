"""Liveness-filter the resolved YouTube IDs via oEmbed.

YouTube's oEmbed endpoint returns 200 + JSON metadata for live videos,
401/403 for private, 404 for deleted. We use it both to filter dead
videos and to grab the title cheaply.

Endpoint:
    https://www.youtube.com/oembed?url=https://youtube.com/watch?v=<id>&format=json

Concurrent, resumable. Writes data/live.jsonl with {youtube_id, title,
author} for survivors.

Usage:
    uv run scripts/04_filter_live.py --workers 32
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests
from tqdm import tqdm

OEMBED_URL = "https://www.youtube.com/oembed"


def probe(session: requests.Session, youtube_id: str) -> dict | None:
    try:
        r = session.get(
            OEMBED_URL,
            params={
                "url": f"https://www.youtube.com/watch?v={youtube_id}",
                "format": "json",
            },
            timeout=10,
        )
    except requests.RequestException:
        return None
    if r.status_code != 200:
        return None
    try:
        data = r.json()
    except json.JSONDecodeError:
        return None
    return {
        "youtube_id": youtube_id,
        "title": data.get("title", ""),
        "author": data.get("author_name", ""),
    }


def load_done(path: Path) -> set[str]:
    if not path.exists():
        return set()
    done: set[str] = set()
    with path.open() as f:
        for line in f:
            try:
                done.add(json.loads(line)["youtube_id"])
            except (json.JSONDecodeError, KeyError):
                continue
    return done


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--resolved", default="data/resolved.jsonl", type=Path)
    ap.add_argument("--out", default="data/live.jsonl", type=Path)
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    done = load_done(args.out)
    print(f"{len(done)} already probed")

    to_do: list[str] = []
    seen: set[str] = set()
    with args.resolved.open() as f:
        for line in f:
            rec = json.loads(line)
            yid = rec.get("youtube_id")
            if not yid or yid in done or yid in seen:
                continue
            seen.add(yid)
            to_do.append(yid)
    if args.limit:
        to_do = to_do[: args.limit]

    if not to_do:
        print("nothing to do")
        return 0

    session = requests.Session()
    session.headers["User-Agent"] = "dikdik-livecheck/0.1"
    args.out.parent.mkdir(parents=True, exist_ok=True)
    alive = 0
    with args.out.open("a") as f_out:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = {pool.submit(probe, session, yid): yid for yid in to_do}
            for fut in tqdm(as_completed(futures), total=len(futures), desc="oembed"):
                result = fut.result()
                if result is not None:
                    f_out.write(json.dumps(result) + "\n")
                    alive += 1

    print(f"{alive} of {len(to_do)} videos still live ({alive/len(to_do):.1%})", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
