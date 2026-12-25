"""Offline checks for the scope experiment, no weights required."""
import csv
import json
import tempfile
import unittest
from pathlib import Path

import run_open
import scope_cases
import scope_run
import scope_report


class RunFiles(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)

    def fake(self, alias, order):
        header = dict(settings=scope_run.settings(alias, order), environment={"layers_nf4": 1})
        records = [header]
        yes_id, no_id = scope_run.TOKENS[alias]
        for uid, text, case in scope_cases.build(order):
            records.append(dict(id=uid, prompt_sha256=run_open.digest(text),
                                input_ids_sha256="0" * 64, yes_id=yes_id, no_id=no_id,
                                yes_logit=1.0 if scope_cases.expected(case) == "yes" else -1.0,
                                no_logit=0.0))
        return records

    def save(self, records, name="out"):
        path = self.folder / name
        path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
        return path

    def test_whole_grid(self):
        files = [self.save(self.fake(m, o), m + o) for m, o in scope_run.GRID]
        self.assertEqual(len(files), 8)
        table = scope_run.aggregate(files)
        self.assertEqual(len(table), 8)
        for row in table:
            self.assertEqual(row["switch_blocks"], 96)
            self.assertEqual(row["done_blocks"], 96)
            self.assertEqual(row["full_blocks"], 96)
            self.assertEqual(row["scope_work"], 768)
            self.assertEqual(row["name_pairs"], 96)
        with self.assertRaises(ValueError):
            scope_run.aggregate(files[1:])
        with self.assertRaises(ValueError):
            scope_run.aggregate([files[0], files[0]])

    def test_reject_corrupt_or_partial(self):
        rows = self.fake("mistral7", "reversed")
        for patch in ({"yes_id": -1}, {"id": "different"}, {"error": "failed"},
                      {"no_logit": float("inf")}, {"yes_logit": False},
                      {"prompt_sha256": "wrong"}, {"input_ids_sha256": "wrong"}):
            with self.assertRaises(ValueError):
                scope_run.read(self.save([rows[0], dict(rows[1], **patch), *rows[2:]]))
        with self.assertRaises(ValueError):
            scope_run.read(self.save(rows[:-1]))
        rows[0]["settings"]["order"] = "original"
        with self.assertRaises(ValueError):
            scope_run.read(self.save(rows))

    def test_ties_are_misses(self):
        records = self.fake("phi35", "original")
        for row in records[1:]:
            row["yes_logit"] = row["no_logit"]
        _, order, answers, _ = scope_run.read(self.save(records))
        result = scope_cases.summary(order, answers)
        self.assertEqual(result["scope_ties"], 768)
        self.assertEqual(result["baseline_ties"], 96)
        self.assertEqual(result["scope_work"], 0)
        self.assertEqual(result["switch_blocks"], 0)
        self.assertEqual(result["relevant_tied"], 192)
        self.assertEqual(result["other_tied"], 192)

    def test_saved_report(self):
        root = scope_report.ROOT
        data = root / "data" / "scope.csv"
        self.assertEqual(scope_report.render(data),
                         (root / "SCOPE_RESULTS.md").read_text(encoding="utf-8"))
        for _, _, counts in scope_report.read(data):
            with self.assertRaises(ValueError):
                scope_report.validate(dict(counts, stable_sets=25))
            with self.assertRaises(ValueError):
                scope_report.validate(dict(counts, switch_blocks_last=49))
