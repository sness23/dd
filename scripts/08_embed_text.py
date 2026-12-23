"""Sentence-encode each video's title+tags for cross-modal search.

The 8M visual/audio embeddings won't match a text query directly, so
we precompute a parallel TEXT embedding space using MiniLM. At query
time the browser encodes the query into the same space and does
nearest-neighbor against this table.

Reads:
    data/videos.jsonl

Writes:
    data/text_embeddings.bin   raw float32 (N, 384), row-major
    data/text_embeddings.json  {n, dim, model, ids: [youtube_id, ...]}

The .bin is just contiguous Float32; the browser fetches it as an
ArrayBuffer and reshapes. Cosine sim is dot product because we
normalize at encoding time.

Usage:
    uv run scripts/08_embed_text.py
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
BROWSER_MODEL = "Xenova/all-MiniLM-L6-v2"  # ONNX republish — keep in sync


def build_text(rec: dict) -> str:
    title = (rec.get("title") or "").strip()
    tags = ", ".join(rec.get("tags", []))
    if tags:
        return f"{title} | {tags}"
    return title


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--videos", default="data/videos.jsonl", type=Path)
    ap.add_argument("--out-bin", default="data/text_embeddings.bin", type=Path)
    ap.add_argument("--out-meta", default="data/text_embeddings.json", type=Path)
    ap.add_argument("--batch", type=int, default=32)
    args = ap.parse_args()

    rows = []
    with args.videos.open() as f:
        for line in f:
            rows.append(json.loads(line))

    texts = [build_text(r) for r in rows]
    ids = [r["youtube_id"] for r in rows]
    print(f"encoding {len(texts)} texts with {MODEL_NAME}")

    model = SentenceTransformer(MODEL_NAME)
    emb = model.encode(
        texts,
        batch_size=args.batch,
        show_progress_bar=True,
        normalize_embeddings=True,
        convert_to_numpy=True,
    ).astype(np.float32)

    n, dim = emb.shape
    args.out_bin.parent.mkdir(parents=True, exist_ok=True)
    emb.tofile(args.out_bin)
    with args.out_meta.open("w") as f:
        json.dump({"n": n, "dim": dim, "model": BROWSER_MODEL, "ids": ids}, f)

    print(f"wrote {args.out_bin} ({args.out_bin.stat().st_size} bytes)")
    print(f"wrote {args.out_meta} (n={n}, dim={dim})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
