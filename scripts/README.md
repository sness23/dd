# Phase 0 — data pipeline

End-to-end: from raw YouTube-8M TFRecord shards to a clean
`data/videos.jsonl` + `data/embeddings_final.npy` ready for SOM
training in Phase 1.

## One-time setup

```bash
uv sync
```

## Run the pipeline

Each step is resumable. If it crashes, just rerun the same command.

```bash
# 0. Label vocabulary (~3,600 labels, ~4 MB)
uv run scripts/00_fetch_vocab.py

# 1. Download N shards from data.yt8m.org/2/video/train.
#    Each shard ~5 MB and ~1,000 videos. 12 shards ≈ 12k raw videos.
uv run scripts/01_download_shards.py --num 12

# 2. Parse TFRecords -> data/records.jsonl + data/embeddings.npy
uv run scripts/02_parse_shards.py

# 3. Resolve YT-8M anonymized IDs -> real YouTube IDs.
#    Smoke test on 1 shard: ~92% resolution rate.
uv run scripts/03_resolve_ids.py --workers 16

# 4. Liveness filter via YouTube oEmbed.
#    Captures title + author for survivors.
#    Smoke test: ~93% of resolved are live.
uv run scripts/04_filter_live.py --workers 16

# 5. Join everything, cap at 10k.
uv run scripts/05_build_subset.py --max 10000
```

Final outputs:
- `data/videos.jsonl` — `{youtube_id, title, author, tags}` per line
- `data/embeddings_final.npy` — float32 `(N, 1152)`, row i matches
  line i of `videos.jsonl`. First 1024 dims are mean RGB
  (Inception), last 128 are mean audio (VGG-style).

## Expected yield

Combined resolve × liveness rate is ~86% on the smoke test. To end
up with ~10k videos:

```
target / 0.86 / ~1000_per_shard ≈ 12 shards
```

Bump `--num` higher if yield runs lower than expected (link rot
might be worse on a bigger sample) or if you want a bigger corpus.

## Intermediate files (in `data/`, gitignored)

```
shards/*.tfrecord     raw downloaded shards
label_vocab.csv       label index -> human name
records.jsonl         parsed yt8m_id + labels (one per video)
embeddings.npy        (N, 1152) float32 — order matches records.jsonl
resolved.jsonl        yt8m_id -> youtube_id (or null on failure)
live.jsonl            youtube_id + title + author (survivors only)
videos.jsonl          FINAL — clean records for SOM input
embeddings_final.npy  FINAL — embeddings aligned with videos.jsonl
```

## Sanity-check the output

```bash
wc -l data/videos.jsonl
head -3 data/videos.jsonl
python3 -c "import numpy as np; a = np.load('data/embeddings_final.npy'); print(a.shape, a.dtype)"
```

---

# Phase 1 — SOM training

Produces `data/som.json`, the static asset the web client will consume.

```bash
# 6. Train the SOM. Default grid 100x100 (good for ~10k videos).
#    For the smoke-test corpus of ~40 videos: --grid 7x7 --iters 5000
uv run scripts/06_train_som.py --grid 100x100 --iters 100000

# 7. Assign one video per cell via Hungarian matching.
#    Auto-falls-back to greedy if corpus > 8000.
uv run scripts/07_assign_cells.py

# 8. (Phase 5) Encode each video's title+tags for cross-modal search.
#    Uses sentence-transformers/all-MiniLM-L6-v2. Output is the
#    static asset the browser fetches on its first search.
uv run scripts/08_embed_text.py

# 9. Bake all cell thumbnails into one atlas image for the map view.
#    See PLAN-mapview.md for why. ~3-5 min for 10k thumbnails.
uv run scripts/09_build_atlas.py
```

Outputs:
- `data/som_weights.npy` — float32 `(H, W, 1152)`, the trained cell
  centroids. Kept around for Phase 5 search (text query → BMU).
- `data/som.json` — the map itself:
  ```json
  {
    "grid": [100, 100],
    "cells": [
      {"x": 0, "y": 0, "youtube_id": "...", "title": "...", "tags": [...]},
      {"x": 1, "y": 0, "youtube_id": null},
      ...
    ]
  }
  ```
  Cells are in row-major order: index `i = y * W + x`.

## Inspect the resulting map

```bash
python3 -c "
import json
with open('data/som.json') as f: d = json.load(f)
filled = [c for c in d['cells'] if c.get('youtube_id')]
print(f'{len(filled)} / {len(d[\"cells\"])} cells filled')
for c in sorted(filled, key=lambda c: (c['y'], c['x']))[:10]:
    tags = ', '.join(c['tags'][:3])
    print(f'  ({c[\"x\"]},{c[\"y\"]}): {c[\"title\"][:50]:50s}  [{tags}]')
"
```

