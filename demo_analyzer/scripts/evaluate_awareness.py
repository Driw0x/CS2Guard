"""Compare M8 awareness Transformer with frozen M7 on identical rows."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, recall_score, roc_auc_score

from cs2guard_demo.supervised import aggregate_player_scores
from cs2guard_demo.temporal import load_temporal_dataset, paired_match_bootstrap_difference
from cs2guard_demo.temporal_models import load_temporal_bundle, predict_probabilities

ROOT = Path(__file__).resolve().parents[1]


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=ROOT / "data" / "processed" / "awareness_dataset.npz")
    parser.add_argument("--m8-model", type=Path, default=ROOT / "models" / "awareness" / "transformer_v1.pt")
    parser.add_argument("--m7-model", type=Path, default=ROOT / "models" / "temporal" / "transformer_v1.pt")
    parser.add_argument("--output", type=Path, default=ROOT / "data" / "processed" / "m8_validation.json")
    parser.add_argument("--bootstrap-draws", type=int, default=1000)
    return parser.parse_args()


def _scores(model, metadata, arrays, dataset_metadata, split, m7=False):
    selected = arrays["split"] == split
    values = arrays["X"][selected]
    if m7:
        source_mean = np.asarray(dataset_metadata["normalization"]["mean"][:6])
        source_scale = np.asarray(dataset_metadata["normalization"]["scale"][:6])
        raw = values[:, :, :6] * source_scale + source_mean
        values = (raw - np.asarray(metadata["normalization"]["mean"])) / np.asarray(metadata["normalization"]["scale"])
    return predict_probabilities(model, values, device="cpu")


def _players(arrays, scores, split):
    selected = arrays["split"] == split
    frame = pd.DataFrame({
        "match_id": arrays["match_id"][selected], "player_id": arrays["player_id"][selected],
        "label": np.where(arrays["y"][selected] == 1, "suspicious", "legitimate"),
    })
    return aggregate_player_scores(frame, scores, "score").sort_values(["match_id", "player_id"]).reset_index(drop=True)


def _metrics(players):
    target = players["label"].eq("suspicious").astype(int)
    return {"roc_auc": float(roc_auc_score(target, players.score)), "pr_auc": float(average_precision_score(target, players.score))}


def main():
    args = parse_args()
    arrays, dataset_metadata = load_temporal_dataset(args.dataset)
    m8, m8_metadata = load_temporal_bundle(args.m8_model)
    m7, m7_metadata = load_temporal_bundle(args.m7_model)
    scores = {}
    players = {}
    for split in ("validation", "test"):
        scores[("m8", split)] = _scores(m8, m8_metadata, arrays, dataset_metadata, split)
        scores[("m7", split)] = _scores(m7, m7_metadata, arrays, dataset_metadata, split, m7=True)
        players[("m8", split)] = _players(arrays, scores[("m8", split)], split)
        players[("m7", split)] = _players(arrays, scores[("m7", split)], split)
    test8, test7 = players[("m8", "test")], players[("m7", "test")]
    if not test8[["match_id", "player_id", "label"]].equals(test7[["match_id", "player_id", "label"]]):
        raise ValueError("M7 and M8 player rows are not aligned")
    target = test8["label"].eq("suspicious").astype(int).to_numpy()
    differences = {
        metric: paired_match_bootstrap_difference(
            test8.match_id, target, test8.score, test7.score,
            metric=metric, iterations=args.bootstrap_draws,
        ) for metric in ("roc_auc", "pr_auc")
    }
    val7, val8 = players[("m7", "validation")], players[("m8", "validation")]
    val_target = val7.label.eq("suspicious").astype(int)
    recall = recall_score(val_target, val7.score.ge(.5))
    thresholds = np.linspace(0, 1, 1001)
    threshold = min(thresholds, key=lambda value: abs(recall_score(val_target, val8.score.ge(value)) - recall))
    test_fpr7 = float(test7.loc[test7.label.eq("legitimate"), "score"].ge(.5).mean())
    test_fpr8 = float(test8.loc[test8.label.eq("legitimate"), "score"].ge(threshold).mean())
    metrics8, metrics7 = _metrics(test8), _metrics(test7)
    gate = {
        "metric_point_tolerance": all(metrics8[name] >= metrics7[name] - .01 for name in ("roc_auc", "pr_auc")),
        "bootstrap_tolerance": all(differences[name]["ci95"][0] > -.02 for name in differences),
        "fpr_tolerance": test_fpr8 <= test_fpr7 + .02,
    }
    report = {
        "m8": metrics8, "m7": metrics7, "paired_bootstrap": differences,
        "matched_recall": {"validation_recall": recall, "m8_threshold": float(threshold), "m8_test_fpr": test_fpr8, "m7_test_fpr": test_fpr7},
        "gate": {**gate, "passed": all(gate.values())},
        "limitations": "CS2CD labels identify general cheating, not independently confirmed wallhack use.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    if not report["gate"]["passed"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
