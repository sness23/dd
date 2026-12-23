"""Parse downloaded YT-8M TFRecord shards into a clean format.

Each video record in YT-8M video-level data contains:
    id          : 4-char anonymized string (bytes)
    labels      : list of int label indices (vocabulary in label_vocab.csv)
    mean_rgb    : 1024 floats (PCA'd Inception features, mean-pooled per video)
    mean_audio  : 128 floats (PCA'd VGG-style audio features, mean-pooled)

We write:
    data/records.jsonl  — one line per video: {"yt8m_id": "...", "labels": [...]}
    data/embeddings.npy — float32 (N, 1152), row order matches records.jsonl

The embedding is mean_rgb concatenated with mean_audio. Stored separately
because JSONL of 1152-float arrays is needlessly bloated.

Usage:
    uv run scripts/02_parse_shards.py
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from tfrecord.reader import tfrecord_loader
from tqdm import tqdm


def decode_record(rec: dict) -> tuple[str, list[int], np.ndarray]:
    yt8m_id = rec["id"].tobytes().decode("utf-8") if hasattr(rec["id"], "tobytes") else bytes(rec["id"]).decode("utf-8")
    labels = list(rec["labels"].tolist()) if hasattr(rec["labels"], "tolist") else list(rec["labels"])
    rgb = np.asarray(rec["mean_rgb"], dtype=np.float32)
    audio = np.asarray(rec["mean_audio"], dtype=np.float32)
    embedding = np.concatenate([rgb, audio])
    return yt8m_id, labels, embedding


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--shards", default="data/shards", type=Path)
    ap.add_argument("--out-records", default="data/records.jsonl", type=Path)
    ap.add_argument("--out-embeddings", default="data/embeddings.npy", type=Path)
    args = ap.parse_args()

    shard_files = sorted(args.shards.glob("*.tfrecord"))
    if not shard_files:
        print(f"no shards in {args.shards}")
        return 1

    args.out_records.parent.mkdir(parents=True, exist_ok=True)

    description = {
        "id": "byte",
        "labels": "int",
        "mean_rgb": "float",
        "mean_audio": "float",
    }

    ids: list[str] = []
    embeddings: list[np.ndarray] = []
    with args.out_records.open("w") as f_records:
        for shard in shard_files:
            for rec in tqdm(
                tfrecord_loader(str(shard), index_path=None, description=description),
                desc=shard.name,
                unit="vid",
            ):
                yt8m_id, labels, emb = decode_record(rec)
                f_records.write(
                    json.dumps({"yt8m_id": yt8m_id, "labels": labels}) + "\n"
                )
                ids.append(yt8m_id)
                embeddings.append(emb)

    arr = np.stack(embeddings).astype(np.float32)
    np.save(args.out_embeddings, arr)
    print(f"wrote {len(ids)} records to {args.out_records}")
    print(f"wrote embeddings of shape {arr.shape} to {args.out_embeddings}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
