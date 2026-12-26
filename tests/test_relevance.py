"""Integrity and repeatability of the offline screening fixtures."""

import csv
import os
import subprocess
import sys
import unittest
from collections import Counter

from benchmarks.relevance import LABELS, ROOT, cases, metrics


class BenchmarkTests(unittest.TestCase):
    def test_corpus(self):
        rows = cases()
        self.assertEqual(Counter(r["split"] for r in rows), {"dev": 40, "heldout": 24})
        self.assertEqual(len({r["id"] for r in rows}), len(rows))
        self.assertEqual(len({r["title"] for r in rows}), len(rows))
        dev = {r["intent"] for r in rows if r["split"] == "dev"}
        self.assertTrue(dev.isdisjoint(r["intent"] for r in rows if r["split"] == "heldout"))
        with (ROOT / "baseline.tsv").open(encoding="utf-8", newline="") as stream:
            baseline = dict(csv.reader(stream, delimiter="\t"))
        self.assertEqual(set(baseline), {r["id"] for r in rows})
        for row in rows:
            self.assertTrue(row["rationale"].strip())
            self.assertIn(row["gold"], LABELS)
            self.assertIn(baseline[row["id"]], LABELS)

    def test_metrics_count_adjacent_as_negative(self):
        rows = [{"id": i, "gold": label} for i, label in enumerate([*LABELS, "in_scope"])]
        scores = metrics(rows, ["in_scope", "in_scope", "in_scope", "adjacent"])
        self.assertEqual(scores["matrix"], [[1, 1, 0], [1, 0, 0], [1, 0, 0]])
        self.assertEqual(scores["precision"], 1 / 3)
        self.assertEqual(scores["recall"], 1 / 2)
        self.assertEqual(scores["f1"], 0.4)
        self.assertEqual(scores["correct"], 1)

    def test_reproducible_across_processes(self):
        reports = [
            subprocess.check_output(
                [sys.executable, "-m", "benchmarks.relevance"],
                cwd=ROOT.parent,
                env={**os.environ, "PYTHONHASHSEED": seed, "PAPERSPLEASE_MIN_SCOPE": threshold,
                     "OPENAI_API_KEY": "unused", "PYTHONUTF8": "1"},
                timeout=30,
            )
            for seed, threshold in [("1", "0.1"), ("99", "1")]
        ]
        self.assertEqual(reports[0], reports[1])
        self.assertIn(b"all n=64", reports[0])
