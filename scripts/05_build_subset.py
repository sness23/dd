"""Build the final v0 corpus: videos.jsonl + embeddings_final.npy.

Joins:
    records.jsonl     yt8m_id -> labels + row index into embeddings.npy
    resolved.jsonl    yt8m_id -> youtube_id
    live.jsonl        youtube_id -> title, author
    label_vocab.csv   label index -> human-readable name

Caps at N videos. Output is what Phase 1 (SOM training) consumes.

Output formats:
    data/videos.jsonl
        one line per video:
        {"youtube_id": "...", "title": "...", "author": "...", "tags": [...]}
    data/embeddings_final.npy
        float32 (M, 1152), row i matches line i of videos.jsonl

Usage:
    uv run scripts/05_build_subset.py --max 10000
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np


def load_label_vocab(path: Path) -> dict[int, str]:
    vocab: dict[int, str] = {}
    with path.open() as f:
        reader = csv.DictReader(f)
        for row in reader:
            # Vocabulary CSV columns: Index, TrainVideoCount, KnowledgeGraphId,
            # Name, WikiUrl, Vertical1, Vertical2, Vertical3, WikiDescription.
            try:
                idx = int(row["Index"])
                vocab[idx] = row["Name"]
            except (KeyError, ValueError):
                continue
    return vocab


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--records", default="data/records.jsonl", type=Path)
    ap.add_argument("--embeddings", default="data/embeddings.npy", type=Path)
    ap.add_argument("--resolved", default="data/resolved.jsonl", type=Path)
    ap.add_argument("--live", default="data/live.jsonl", type=Path)
    ap.add_argument("--vocab", default="data/label_vocab.csv", type=Path)
    ap.add_argument("--out-videos", default="data/videos.jsonl", type=Path)
    ap.add_argument("--out-embeddings", default="data/embeddings_final.npy", type=Path)
    ap.add_argument("--max", type=int, default=10000)
    args = ap.parse_args()

    vocab = load_label_vocab(args.vocab)
    print(f"loaded {len(vocab)} labels")

    # yt8m_id -> (row index in embeddings.npy, labels)
    records: dict[str, tuple[int, list[int]]] = {}
    with args.records.open() as f:
        for i, line in enumerate(f):
            rec = json.loads(line)
            records[rec["yt8m_id"]] = (i, rec["labels"])
    print(f"loaded {len(records)} records")

    # yt8m_id -> youtube_id
    yt8m_to_yt: dict[str, str] = {}
    with args.resolved.open() as f:
        for line in f:
            rec = json.loads(line)
            if rec.get("youtube_id"):
                yt8m_to_yt[rec["yt8m_id"]] = rec["youtube_id"]
    print(f"{len(yt8m_to_yt)} resolved YouTube IDs")

    # youtube_id -> {title, author}
    live: dict[str, dict] = {}
    with args.live.open() as f:
        for line in f:
            rec = json.loads(line)
            live[rec["youtube_id"]] = rec
    print(f"{len(live)} live videos")

    # Reverse map: youtube_id -> yt8m_id (first one wins on dupes).
    yt_to_yt8m: dict[str, str] = {}
    for yt8m_id, youtube_id in yt8m_to_yt.items():
        yt_to_yt8m.setdefault(youtube_id, yt8m_id)

    all_embeddings = np.load(args.embeddings, mmap_mode="r")

    out_rows: list[dict] = []
    out_emb_indices: list[int] = []
    for youtube_id, meta in live.items():
        if youtube_id not in yt_to_yt8m:
            continue
        yt8m_id = yt_to_yt8m[youtube_id]
        if yt8m_id not in records:
            continue
        row_idx, label_ids = records[yt8m_id]
        tags = [vocab[lid] for lid in label_ids if lid in vocab]
        out_rows.append(
            {
                "youtube_id": youtube_id,
                "title": meta.get("title", ""),
                "author": meta.get("author", ""),
                "tags": tags,
            }
        )
        out_emb_indices.append(row_idx)
        if len(out_rows) >= args.max:
            break

    final_emb = np.asarray(all_embeddings[out_emb_indices]).astype(np.float32)

    args.out_videos.parent.mkdir(parents=True, exist_ok=True)
    with args.out_videos.open("w") as f:
        for row in out_rows:
            f.write(json.dumps(row) + "\n")
    np.save(args.out_embeddings, final_emb)

    print(f"wrote {len(out_rows)} videos to {args.out_videos}")
    print(f"wrote embeddings of shape {final_emb.shape} to {args.out_embeddings}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
