"""Offline screening benchmark. Run with python -m benchmarks.relevance."""

import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

from papersplease import Paper, screen_only
from papersplease.config import Settings

ROOT = Path(__file__).parent
LABELS = ("in_scope", "adjacent", "out_of_scope")
SPLITS = ("dev", "heldout")


def cases():
    with (ROOT / "synthetic.tsv").open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def predict(rows):
    settings = Settings(cache=False)
    predictions = {}
    for row in rows:
        paper = Paper(title=row["title"], abstract=row["abstract"], year=int(row["year"]))
        [result] = screen_only(
            row["intent"], [paper], settings=settings, use_cache=False, use_llm=False, with_access=False
        )
        predictions[row["id"]] = result.verdict.bucket
    return predictions


def metrics(rows, predictions):
    matrix = Counter((row["gold"], predictions[row["id"]]) for row in rows)
    tp = matrix["in_scope", "in_scope"]
    fp = sum(matrix[label, "in_scope"] for label in LABELS[1:])
    fn = sum(matrix["in_scope", label] for label in LABELS[1:])
    return {
        "matrix": [[matrix[gold, pred] for pred in LABELS] for gold in LABELS],
        "precision": tp / (tp + fp) if tp + fp else 0,
        "recall": tp / (tp + fn) if tp + fn else 0,
        "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0,
        "correct": sum(matrix[label, label] for label in LABELS),
    }


def offline(event, args):
    if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto"}:
        raise RuntimeError(f"Network operation in offline benchmark: {event}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=SPLITS)
    parser.add_argument("--predictions", action="store_true", help="emit case IDs and predictions only")
    args = parser.parse_args()
    sys.addaudithook(offline)
    rows = [r for r in cases() if not args.split or r["split"] == args.split]
    predictions = predict(rows)
    if args.predictions:
        for key, label in predictions.items():
            print(key, label, sep="\t")
        return
    print("Synthetic cases. Matrix rows = gold, columns = prediction. Order:", *LABELS)
    for split in [args.split] if args.split else [*SPLITS, "all"]:
        subset = [r for r in rows if split == "all" or r["split"] == split]
        scores = metrics(subset, predictions)
        print(
            f"{split} n={len(subset)} precision={scores['precision']:.3f} "
            f"recall={scores['recall']:.3f} F1={scores['f1']:.3f} "
            f"exact={scores['correct']}/{len(subset)} matrix={scores['matrix']}"
        )
    for row in rows:
        pred = predictions[row["id"]]
        if pred != row["gold"]:
            print(f"{row['id']}: {row['gold']} -> {pred} | {row['title']}")


if __name__ == "__main__":
    main()
