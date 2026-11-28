"""Train M8 Transformer with fused aim and awareness channels."""

import argparse
import json
import platform
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from cs2guard_demo.awareness import AWARENESS_FEATURES
from cs2guard_demo.supervised import LABEL_TO_TARGET
from cs2guard_demo.temporal import load_temporal_dataset, temporal_metrics
from cs2guard_demo.temporal_models import predict_probabilities, save_temporal_bundle, train_temporal_model

ROOT = Path(__file__).resolve().parents[1]


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=ROOT / "data" / "processed" / "awareness_dataset.npz")
    parser.add_argument("--features", type=Path, default=ROOT / "data" / "processed" / "awareness_features.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "data" / "processed" / "m8_candidate" / "transformer.pt")
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto")
    return parser.parse_args()


def main():
    args = parse_args()
    arrays, dataset_metadata = load_temporal_dataset(args.dataset)
    device = None if args.device == "auto" else args.device
    resolved_device = "cuda" if device is None and torch.cuda.is_available() else device or "cpu"
    model, history = train_temporal_model("transformer", arrays, epochs=args.epochs, device=device)
    validation_scores = predict_probabilities(model, arrays["X"][arrays["split"] == "validation"], device=device)
    test_scores = predict_probabilities(model, arrays["X"][arrays["split"] == "test"], device=device)
    features = pd.read_csv(args.features).set_index("window_id").loc[arrays["window_id"]]
    legitimate_train = features[(arrays["split"] == "train") & features["label"].eq("legitimate").to_numpy()]
    reference = {}
    for name in ("hidden_aligned_tick_ratio", "preaim_seconds"):
        if name not in legitimate_train:
            continue
        values = legitimate_train[name].dropna().astype(float)
        if not values.empty:
            reference[name] = np.quantile(values, np.linspace(0, 1, 101)).tolist()
    metadata = {
        "model_family": "temporal", "model_name": "awareness_transformer", "version": "v1",
        "architecture": "transformer", "hidden_size": 32,
        "channels": dataset_metadata["channels"], "window_size": 32, "tick_rate": 64.0,
        "normalization": dataset_metadata["normalization"], "label_mapping": LABEL_TO_TARGET,
        "decision_threshold": None, "awareness_features": AWARENESS_FEATURES,
        "awareness_reference": reference,
        "validation": temporal_metrics(arrays, validation_scores, "validation"),
        "test": temporal_metrics(arrays, test_scores, "test"),
        "history": history,
        "training_environment": {
            "device": resolved_device,
            "device_name": torch.cuda.get_device_name(0) if resolved_device == "cuda" else platform.processor(),
            "python": platform.python_version(), "platform": platform.platform(),
            "torch": torch.__version__, "rocm": torch.version.hip,
        },
    }
    save_temporal_bundle(model, metadata, args.output)
    print(json.dumps({"validation": metadata["validation"], "test": metadata["test"]}, indent=2))
    print(f"Model: {args.output}")


if __name__ == "__main__":
    main()
