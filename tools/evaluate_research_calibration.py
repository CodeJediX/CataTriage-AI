"""Describe confidence and abstention behavior from frozen model predictions.

This script does not tune a model or select a threshold. The historical test
set summaries are descriptive only and are not independent clinical validation.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
MODELS = {
    "multidata_grade": (ROOT / "models/cataract_grade_multidata_real/predictions_and_splits.csv", ["grade 0", "grade 1", "grade 2", "grade 3+"]),
    "slit_lamp_fusion": (ROOT / "models/clinical_fusion_catscreen_real/predictions_and_splits.csv", ["normal", "cataract", "other"]),
}
THRESHOLDS = [0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90]
ECE_BINS = 10


def evaluate(path: Path, names: list[str]) -> dict:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    available_columns = set(rows[0]) if rows else set()
    results = {}
    for split in ("validation", "val", "test"):
        selected = [row for row in rows if row["split"] == split]
        if not selected:
            continue
        y = np.asarray([int(row["target"]) for row in selected], dtype=int)
        columns = [f"p_{i}" if f"p_{i}" in available_columns else f"p_{name}" for i, name in enumerate(names)]
        p = np.asarray([[float(row[column]) for column in columns] for row in selected], dtype=float)
        pred = p.argmax(axis=1)
        confidence = p.max(axis=1)
        correct = pred == y
        per_class = {}
        for index, name in enumerate(names):
            tp = int(np.sum((pred == index) & (y == index)))
            fp = int(np.sum((pred == index) & (y != index)))
            fn = int(np.sum((pred != index) & (y == index)))
            support = int(np.sum(y == index))
            precision = tp / (tp + fp) if tp + fp else 0.0
            recall = tp / (tp + fn) if tp + fn else 0.0
            f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
            per_class[name] = {"support": support, "precision": precision, "recall": recall, "f1": f1}
        bins = []
        ece = 0.0
        for index in range(ECE_BINS):
            low, high = index / ECE_BINS, (index + 1) / ECE_BINS
            mask = (confidence >= low) & ((confidence < high) if index < ECE_BINS - 1 else (confidence <= high))
            count = int(mask.sum())
            if count:
                mean_confidence = float(confidence[mask].mean())
                accuracy = float(correct[mask].mean())
                ece += count / len(y) * abs(mean_confidence - accuracy)
                bins.append({"lower": low, "upper": high, "count": count, "mean_score": mean_confidence, "accuracy": accuracy})
            else:
                bins.append({"lower": low, "upper": high, "count": 0, "mean_score": None, "accuracy": None})
        selective = []
        for threshold in THRESHOLDS:
            keep = confidence >= threshold
            selective.append({"score_threshold": threshold, "retained": int(keep.sum()),
                              "coverage": float(keep.mean()),
                              "accuracy_when_retained": float(correct[keep].mean()) if keep.any() else None})
        results[split] = {
            "n": int(len(y)), "accuracy": float(correct.mean()),
            "macro_f1": float(np.mean([item["f1"] for item in per_class.values()])),
            "multiclass_brier_score": float(np.mean(np.sum((p - np.eye(len(names))[y]) ** 2, axis=1))),
            "top_label_ece_10_bins": float(ece), "calibration_bins": bins,
            "per_class": per_class, "selective_accuracy_by_score_threshold": selective,
        }
    return {"class_names": names, "splits": results}


def main() -> None:
    output = ROOT / "reports/model_evaluation_v2"
    output.mkdir(parents=True, exist_ok=True)
    report = {
        "title": "Descriptive confidence and abstention analysis",
        "created_from": "Frozen predictions_and_splits.csv files for the deployed v2 checkpoints.",
        "interpretation": "Score thresholds are descriptive coverage points only. They were not selected or tuned. Softmax scores are not calibrated clinical probabilities. Historical test rows were already used once for a final model comparison; they are not external validation.",
        "models": {name: evaluate(path, labels) for name, (path, labels) in MODELS.items()},
    }
    (output / "confidence_abstention_metrics.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    try:
        import matplotlib.pyplot as plt
        fig, axes = plt.subplots(2, 2, figsize=(11, 8))
        labels = {"multidata_grade": "Multi-data grading", "slit_lamp_fusion": "Slit-lamp image fusion"}
        for column, name in enumerate(MODELS):
            splits = report["models"][name]["splits"]
            axis = axes[0, column]
            target = splits.get("test", splits.get("val"))
            bins = [x for x in target["calibration_bins"] if x["count"]]
            axis.plot([x["mean_score"] for x in bins], [x["accuracy"] for x in bins], marker="o", label="Observed")
            axis.plot([0, 1], [0, 1], linestyle="--", color="#888", label="Ideal reference")
            axis.set(title=f"{labels[name]} · test n={target['n']}", xlabel="Mean top-class softmax score", ylabel="Accuracy in score bin", xlim=(0, 1), ylim=(0, 1))
            axis.grid(alpha=.2)
            axis.legend()
            axis = axes[1, column]
            points = sorted((x for x in target["selective_accuracy_by_score_threshold"] if x["coverage"] > 0), key=lambda x: x["coverage"])
            axis.plot([x["coverage"] for x in points], [x["accuracy_when_retained"] or 0 for x in points], marker="o")
            axis.set(title=f"{labels[name]} · descriptive score gate", xlabel="Fraction retained above score threshold", ylabel="Accuracy among retained", xlim=(0, 1), ylim=(0, 1))
            axis.grid(alpha=.2)
        fig.suptitle("Research-only diagnostics · thresholds not selected", fontsize=13)
        fig.tight_layout()
        fig.savefig(output / "confidence_abstention.png", dpi=160, bbox_inches="tight")
        plt.close(fig)
    except ImportError:
        pass
    print(output / "confidence_abstention_metrics.json")


if __name__ == "__main__":
    main()
