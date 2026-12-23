"""Train a Self-Organizing Map on the video embeddings.

Reads:
    data/embeddings_final.npy    (N, 1152) float32

Writes:
    data/som_weights.npy         (grid_h, grid_w, 1152) float32

The SOM is fit with minisom using a Gaussian neighborhood and a linearly
decaying learning rate. We L2-normalize embeddings before training so
that cosine-like similarity dominates the BMU assignment.

Default grid: 100x100 (matches the SPEC). For a smaller corpus override
with --grid; an empty SOM is wasteful, so a good rule is grid_h * grid_w
should be close to N (slightly larger keeps room for cells to specialize).

Usage:
    uv run scripts/06_train_som.py --grid 100x100 --iters 100000
    uv run scripts/06_train_som.py --grid 7x7 --iters 5000   # smoke test
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from minisom import MiniSom


def parse_grid(spec: str) -> tuple[int, int]:
    h, w = spec.lower().split("x")
    return int(h), int(w)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--embeddings", default="data/embeddings_final.npy", type=Path)
    ap.add_argument("--out", default="data/som_weights.npy", type=Path)
    ap.add_argument("--grid", default="100x100", help="HxW, e.g. 100x100 or 7x7")
    ap.add_argument("--iters", type=int, default=100_000)
    ap.add_argument("--sigma", type=float, default=0.0,
                    help="initial neighborhood radius (0 = max(grid)/2)")
    ap.add_argument("--lr", type=float, default=0.5, help="initial learning rate")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    embeddings = np.load(args.embeddings).astype(np.float32)
    n, dim = embeddings.shape
    print(f"loaded {n} embeddings of dim {dim}")

    # L2-normalize so BMU uses direction more than magnitude.
    norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    embeddings = embeddings / norms

    grid_h, grid_w = parse_grid(args.grid)
    sigma = args.sigma or max(grid_h, grid_w) / 2.0
    print(f"training SOM {grid_h}x{grid_w}, iters={args.iters}, sigma={sigma}, lr={args.lr}")

    som = MiniSom(
        grid_h, grid_w, dim,
        sigma=sigma,
        learning_rate=args.lr,
        neighborhood_function="gaussian",
        random_seed=args.seed,
    )
    som.pca_weights_init(embeddings)
    som.train(embeddings, args.iters, verbose=False)

    weights = som.get_weights().astype(np.float32)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    np.save(args.out, weights)
    print(f"wrote weights of shape {weights.shape} to {args.out}")

    # Quantization error gives a sense of how well videos fit cells.
    qe = som.quantization_error(embeddings)
    print(f"quantization error: {qe:.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
