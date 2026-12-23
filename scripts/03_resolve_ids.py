"""Resolve YT-8M anonymized IDs to real YouTube IDs.

For each 4-char anonymized id (e.g. "nXSc"), hit:
    http://data.yt8m.org/2/j/i/nX/nXSc.js

Response is JSONP:  i("nXSc","dQw4w9WgXcQ");
Some lookups 404 (videos that were already removed at YT-8M build time);
those are dropped here. The remaining `youtube_id` then goes to the
oEmbed liveness filter in step 4.

Concurrent with a thread pool. Resumable: existing entries in the output
file are skipped on re-run.

Usage:
    uv run scripts/03_resolve_ids.py --workers 32
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests
from tqdm import tqdm

LOOKUP_URL = "http://data.yt8m.org/2/j/i/{prefix}/{id}.js"
JSONP_RE = re.compile(r'i\("([^"]+)","([^"]+)"\)')


def lookup(session: requests.Session, yt8m_id: str) -> str | None:
    url = LOOKUP_URL.format(prefix=yt8m_id[:2], id=yt8m_id)
    try:
        r = session.get(url, timeout=10)
    except requests.RequestException:
        return None
    if r.status_code != 200:
        return None
    m = JSONP_RE.search(r.text)
    return m.group(2) if m else None


def load_done(path: Path) -> set[str]:
    if not path.exists():
        return set()
    done: set[str] = set()
    with path.open() as f:
        for line in f:
            try:
                done.add(json.loads(line)["yt8m_id"])
            except (json.JSONDecodeError, KeyError):
                continue
    return done


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--records", default="data/records.jsonl", type=Path)
    ap.add_argument("--out", default="data/resolved.jsonl", type=Path)
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--limit", type=int, default=0, help="0 = no limit")
    args = ap.parse_args()

    done = load_done(args.out)
    print(f"{len(done)} already resolved")

    to_do: list[str] = []
    with args.records.open() as f:
        for line in f:
            yt8m_id = json.loads(line)["yt8m_id"]
            if yt8m_id not in done:
                to_do.append(yt8m_id)
    if args.limit:
        to_do = to_do[: args.limit]

    if not to_do:
        print("nothing to do")
        return 0

    session = requests.Session()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    resolved = 0
    with args.out.open("a") as f_out:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = {pool.submit(lookup, session, yid): yid for yid in to_do}
            for fut in tqdm(as_completed(futures), total=len(futures), desc="resolve"):
                yt8m_id = futures[fut]
                youtube_id = fut.result()
                f_out.write(
                    json.dumps({"yt8m_id": yt8m_id, "youtube_id": youtube_id}) + "\n"
                )
                if youtube_id:
                    resolved += 1

    print(f"resolved {resolved} of {len(to_do)} ({resolved/len(to_do):.1%})", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
