"""Build M8 awareness windows and fused temporal dataset from raw CS2CD matches."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

from cs2guard_demo.awareness import AWARENESS_CHANNELS, awareness_features, enrich_awareness_windows
from cs2guard_demo.dataset import DatasetBuilder
from cs2guard_demo.dataset.adapters import CS2CDAdapter
from cs2guard_demo.temporal import (
    TEMPORAL_CHANNELS, build_sequence_arrays_from_csv, create_match_splits, save_temporal_dataset,
)

ROOT = Path(__file__).resolve().parents[1]
SEQUENCE_COLUMNS = ["window_id", "window_offset", "tick", "yaw", "pitch", *AWARENESS_CHANNELS]


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw", type=Path, default=ROOT / "data" / "raw" / "train_sources" / "cs2cd")
    parser.add_argument("--windows-output", type=Path, default=ROOT / "data" / "processed" / "awareness_windows.csv")
    parser.add_argument("--features-output", type=Path, default=ROOT / "data" / "processed" / "awareness_features.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "data" / "processed" / "awareness_dataset.npz")
    parser.add_argument("--limit-matches", type=int, help="Development-only maximum match count")
    parser.add_argument("--chunk-size", type=int, default=500_000)
    parser.add_argument("--workers", type=int, default=1)
    return parser.parse_args()


def _process_source(source):
    json_path, parquet_path = source
    adapter = CS2CDAdapter(json_path, parquet_path)
    ticks, events = adapter.get_ticks(), adapter.get_events()
    builder = DatasetBuilder()
    windows = builder.build_canonical_temporal_windows(ticks, events)
    windows = enrich_awareness_windows(windows, ticks, events)
    aim = builder.build_aim_features(windows)
    awareness = pd.DataFrame([
        {"window_id": window_id, **awareness_features(window)}
        for window_id, window in windows.groupby("window_id", sort=False)
    ])
    features = None
    if not aim.empty and not awareness.empty:
        features = aim.merge(awareness, on="window_id", how="inner", validate="one_to_one")
    count = windows["window_id"].nunique() if not windows.empty else 0
    sequence_windows = windows[SEQUENCE_COLUMNS] if not windows.empty else pd.DataFrame(columns=SEQUENCE_COLUMNS)
    return json_path.name, sequence_windows, features, count


def main():
    args = parse_args()
    sources = [(path, path.with_suffix(".parquet")) for path in sorted(args.raw.rglob("*.json"))]
    sources = [(json_path, parquet_path) for json_path, parquet_path in sources if parquet_path.exists()]
    if args.limit_matches:
        sources = sources[:args.limit_matches]
    if not sources:
        raise ValueError(f"No CS2CD JSON/Parquet pairs found in {args.raw}")
    if args.workers <= 0:
        raise ValueError("workers must be positive")
    args.windows_output.parent.mkdir(parents=True, exist_ok=True)
    args.windows_output.unlink(missing_ok=True)
    feature_frames = []
    executor = ProcessPoolExecutor(max_workers=args.workers) if args.workers > 1 else None
    results = executor.map(_process_source, sources) if executor else map(_process_source, sources)
    try:
        for index, (name, windows, features, count) in enumerate(results, 1):
            if features is not None:
                feature_frames.append(features)
                windows.to_csv(
                    args.windows_output, mode="a", header=not args.windows_output.exists(), index=False,
                )
            print(f"{index}/{len(sources)} {name}: {count} windows", flush=True)
    finally:
        if executor:
            executor.shutdown()
    if not feature_frames:
        raise ValueError("No awareness windows were built")
    features = pd.concat(feature_frames, ignore_index=True)
    features.to_csv(args.features_output, index=False)
    splits = create_match_splits(features)
    channels = TEMPORAL_CHANNELS + AWARENESS_CHANNELS
    arrays = build_sequence_arrays_from_csv(
        args.windows_output, features, splits=splits, channels=channels, chunk_size=args.chunk_size,
    )
    save_temporal_dataset(arrays, args.output, channels=channels)
    print(f"Sequences: {len(arrays['X'])}")
    print(f"Channels: {len(channels)}")
    print(f"Dataset: {args.output}")


if __name__ == "__main__":
    main()
