"""Fetch the YT-8M label vocabulary CSV.

Maps integer label indices to human-readable names (e.g. 47 -> "Football").
Used by step 5 to turn raw label lists into readable tags.

Usage:
    uv run scripts/00_fetch_vocab.py
"""

from __future__ import annotations

import argparse
import urllib.request
from pathlib import Path

VOCAB_URL = "https://research.google.com/youtube8m/csv/2/vocabulary.csv"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default="data/label_vocab.csv", type=Path)
    args = ap.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    print(f"downloading {VOCAB_URL}")
    urllib.request.urlretrieve(VOCAB_URL, args.out)
    size = args.out.stat().st_size
    print(f"wrote {args.out} ({size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
