"""Utilities for a small, hand-labeled FinPulse evaluation set."""
import csv
from pathlib import Path

LABELS = ("Bearish", "Neutral", "Bullish")
DATASET_PATH = Path(__file__).parent / "data" / "evaluation_headlines.csv"


def load_evaluation_examples(path=DATASET_PATH):
    with open(path, encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def classification_metrics(expected, predicted, labels=LABELS):
    if len(expected) != len(predicted) or not expected:
        raise ValueError("Expected and predicted labels must be non-empty and the same length.")
    matrix = {gold: {guess: 0 for guess in labels} for gold in labels}
    for gold, guess in zip(expected, predicted):
        if gold in matrix and guess in matrix[gold]:
            matrix[gold][guess] += 1
    per_class = {}
    f1_values = []
    for label in labels:
        tp = matrix[label][label]
        fp = sum(matrix[other][label] for other in labels if other != label)
        fn = sum(matrix[label][other] for other in labels if other != label)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_class[label] = {"precision": precision, "recall": recall, "f1": f1, "support": sum(matrix[label].values())}
        f1_values.append(f1)
    accuracy = sum(matrix[label][label] for label in labels) / len(expected)
    return {"accuracy": accuracy, "macro_f1": sum(f1_values) / len(f1_values), "per_class": per_class, "confusion_matrix": matrix}
