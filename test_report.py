"""Tests for the release tables. Run with python -m unittest."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import report


DATA = report.ROOT / "data"


class AggregateTests(unittest.TestCase):
    def test_frozen_report_matches(self):
        expected = (report.ROOT / "RESULTS.md").read_text(encoding="utf-8")
        self.assertEqual(report.render(DATA), expected)

    def test_perfect_switch_does_not_imply_perfect_sets(self):
        results = report.group_policy(DATA / "policy_patterns.csv")
        self.assertEqual(results["7B", "policy_first"], (216, 43, 43, 173))
        self.assertEqual(results["7B", "count_first"][2], 0)

    def test_pairs_need_to_overlap(self):
        results = report.group_policy(DATA / "policy_patterns.csv")
        # Both pair totals are positive, but the successful sets are disjoint.
        self.assertEqual(results["3B", "checklist"][:3], (143, 71, 0))

    def test_invalid_histograms_fail(self):
        original = (DATA / "policy_patterns.csv").read_text(encoding="ascii").splitlines()
        bad_value = original[1].split(",")
        bad_value[2] = "2"
        with TemporaryDirectory() as folder:
            path = Path(folder) / "invalid.csv"
            for rows in (original[:-1], original + [original[1]],
                         [original[0], ",".join(bad_value), *original[2:]]):
                with self.subTest(lines=len(rows)), self.assertRaises(ValueError):
                    path.write_text("\n".join(rows), encoding="ascii")
                    report.group_policy(path)

    def test_unexpected_scores_fail(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "counts.csv"
            for n in (-1, 73):
                path.write_text(f"model,arm,count\n3B,alone,{n}\n", encoding="ascii")
                with self.assertRaises(ValueError):
                    report.read_counts(path, "model arm count", [("3B", "alone")], (72,))


if __name__ == "__main__":
    unittest.main()
