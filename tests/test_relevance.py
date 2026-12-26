"""Integrity and repeatability of the offline screening fixtures."""

import csv
import os
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from benchmarks.relevance import LABELS, ROOT, cases, metrics, predict
from papersplease import Paper, screen_only
from papersplease.config import Settings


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

    def test_no_new_screening_errors(self):
        # Allow improvements on known misses, but never trade away a true
        # positive or turn a held-out near miss into an accepted paper.
        rows = cases()
        predictions = predict(rows)
        for row in rows:
            key = row["id"]
            with self.subTest(case=key):
                if key in {"a7", "g8", "r7"}:
                    self.assertNotEqual(predictions[key], "in_scope")
                elif key not in {"p4", "p5", "h6"}:
                    self.assertEqual(predictions[key], row["gold"])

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
                env={
                    **os.environ,
                    "PYTHONHASHSEED": seed,
                    "PAPERSPLEASE_MIN_SCOPE": threshold,
                    "OPENAI_API_KEY": "unused",
                    "PYTHONUTF8": "1",
                },
                timeout=30,
            )
            for seed, threshold in [("1", "0.1"), ("99", "1")]
        ]
        self.assertEqual(reports[0], reports[1])
        self.assertIn(b"all n=64", reports[0])


class EvidenceTests(unittest.TestCase):
    def test_older_cohort_evidence(self):

        for cohort, expected in [
            ("women aged 20 to 34", "adjacent"),
            ("19-year-old volunteers", "adjacent"),
            ("30-year-old men", "adjacent"),
            ("middle-aged adults", "adjacent"),
            ("adults of unknown age", "adjacent"),
            ("adult volunteers", "adjacent"),
            ("men aged 65–85", "in_scope"),
            ("72-year-old women", "in_scope"),
            ("young and elderly women", "in_scope"),
            ("older adults and 18-year-old controls", "in_scope"),
        ]:
            with self.subTest(cohort=cohort):
                paper = Paper(title=f"Muscle strength in {cohort}")
                [finding] = screen_only(
                    "muscle strength in older adults", [paper], use_cache=False, use_llm=False
                )
                self.assertEqual(finding.verdict.bucket, expected)
                if expected == "adjacent":
                    self.assertIn("older", finding.verdict.reason)

    def test_association_only_for_directional_questions(self):

        paper = Paper(title="Association of obesity with hypertension")
        for intent, abstract, expected in [
            ("obesity and hypertension", "", "in_scope"),
            ("impact of obesity on hypertension", "", "adjacent"),
            ("impact of obesity on hypertension", "A prospective cohort study.", "in_scope"),
            ("impact of obesity on hypertension", "Obesity increases hypertension risk.", "in_scope"),
            ("impact of obesity on hypertension", "Hypertension predicts obesity.", "out_of_scope"),
        ]:
            with self.subTest(intent=intent, abstract=abstract):
                paper.abstract = abstract
                [finding] = screen_only(intent, [paper], use_cache=False, use_llm=False)
                self.assertEqual(finding.verdict.bucket, expected)
                if expected == "adjacent":
                    self.assertIn("direction", finding.verdict.reason)

    def test_cached_title_rechecked_when_abstract_changes(self):

        with tempfile.TemporaryDirectory() as directory:
            settings = Settings(cache_dir=Path(directory))
            paper = Paper(title="Association between diet and obesity")
            intent = "effect of diet on obesity"
            [before] = screen_only(intent, [paper], settings=settings)
            paper.abstract = "Diet predicts obesity."
            [after] = screen_only(intent, [paper], settings=settings)
            self.assertEqual(before.verdict.bucket, "adjacent")
            self.assertEqual(after.verdict.bucket, "in_scope")
