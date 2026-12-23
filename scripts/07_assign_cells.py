"""Assign one video to each SOM cell and write the final map.

Reads:
    data/embeddings_final.npy    (N, 1152) float32   — video embeddings
    data/videos.jsonl                                 — video metadata
    data/som_weights.npy         (H, W, 1152)         — trained SOM

Writes:
    data/som.json
        {
          "grid": [H, W],
          "cells": [
            {"x": 0, "y": 0, "youtube_id": "...", "title": "...",
             "tags": [...]},
            ...
          ]
        }

Assignment strategy
-------------------
With one-video-per-cell, the natural formulation is a bijection between
N videos and H*W cells. When N <= H*W we leave some cells empty; when
N > H*W we drop the overflow videos.

We solve the assignment as a balanced bipartite matching against the
cosine distance matrix using scipy's linear_sum_assignment (Hungarian /
Jonker-Volgenant). This is O((min(N, H*W))^3) and tractable up to ~10k.
For larger corpora a greedy fallback is included.

Usage:
    uv run scripts/07_assign_cells.py
    uv run scripts/07_assign_cells.py --greedy  # skip Hungarian
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from scipy.optimize import linear_sum_assignment


def l2_normalize(x: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(x, axis=-1, keepdims=True)
    n[n == 0] = 1.0
    return x / n


def hungarian_assign(
    videos: np.ndarray, cells: np.ndarray
) -> list[tuple[int, int]]:
    """Return list of (video_idx, cell_idx) pairs."""
    cost = 1.0 - videos @ cells.T  # cosine distance, both L2-normalized
    n_videos, n_cells = cost.shape
    print(f"solving {n_videos}x{n_cells} assignment ...")
    rows, cols = linear_sum_assignment(cost)
    return list(zip(rows.tolist(), cols.tolist()))


def greedy_assign(
    videos: np.ndarray, cells: np.ndarray
) -> list[tuple[int, int]]:
    """Greedy nearest-neighbor: closest unused video to each cell, in
    order of cell distance to its nearest video. Fast but suboptimal."""
    cost = 1.0 - videos @ cells.T  # (V, C)
    n_videos, n_cells = cost.shape
    # For each cell, sort videos by distance.
    order_per_cell = np.argsort(cost, axis=0)  # (V, C) — col c gives video order for cell c
    cell_priority = cost.min(axis=0).argsort()  # cells whose nearest video is closest go first
    used_videos = np.zeros(n_videos, dtype=bool)
    pairs: list[tuple[int, int]] = []
    for c in cell_priority:
        for v in order_per_cell[:, c]:
            if not used_videos[v]:
                used_videos[v] = True
                pairs.append((int(v), int(c)))
                break
        if used_videos.sum() == n_videos:
            break
    return pairs


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--embeddings", default="data/embeddings_final.npy", type=Path)
    ap.add_argument("--videos", default="data/videos.jsonl", type=Path)
    ap.add_argument("--weights", default="data/som_weights.npy", type=Path)
    ap.add_argument("--out", default="data/som.json", type=Path)
    ap.add_argument("--greedy", action="store_true",
                    help="use greedy assignment instead of Hungarian")
    args = ap.parse_args()

    embeddings = np.load(args.embeddings).astype(np.float32)
    weights = np.load(args.weights).astype(np.float32)
    H, W, dim = weights.shape
    assert embeddings.shape[1] == dim, "embedding/SOM dim mismatch"

    with args.videos.open() as f:
        videos = [json.loads(line) for line in f]
    assert len(videos) == embeddings.shape[0], "videos.jsonl / embeddings length mismatch"

    emb_n = l2_normalize(embeddings)
    cells_flat = l2_normalize(weights.reshape(-1, dim))

    if args.greedy or len(videos) > 8000:
        pairs = greedy_assign(emb_n, cells_flat)
    else:
        pairs = hungarian_assign(emb_n, cells_flat)
    print(f"assigned {len(pairs)} videos to cells")

    cell_to_video: dict[int, int] = {c: v for v, c in pairs}

    out_cells = []
    for c in range(H * W):
        y, x = divmod(c, W)  # row-major: c = y*W + x
        if c in cell_to_video:
            v = videos[cell_to_video[c]]
            out_cells.append(
                {
                    "x": x, "y": y,
                    "youtube_id": v["youtube_id"],
                    "title": v["title"],
                    "tags": v.get("tags", []),
                }
            )
        else:
            out_cells.append({"x": x, "y": y, "youtube_id": None})

    payload = {"grid": [H, W], "cells": out_cells}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w") as f:
        json.dump(payload, f)
    filled = sum(1 for c in out_cells if c.get("youtube_id"))
    print(f"wrote {args.out}: {filled}/{H*W} cells filled")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
