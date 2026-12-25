"""Exercise the transfer reader without loading weights."""
import json
from pathlib import Path
import tempfile
import unittest

import run_open
import transfer
import transfer_run


class Logs(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def records(self, alias):
        info = transfer_run.settings(alias)
        yes, no = info["tokens"]
        header = dict(settings=info, environment={"layers_nf4": 1})
        data = [dict(id=i, prompt_sha256=run_open.digest(text), input_ids_sha256="0" * 64,
                     yes_id=yes, no_id=no, no_logit=0.0,
                     yes_logit=1.0 if transfer.expected(c) == "yes" else -1.0)
                for i, text, c in transfer.build()]
        return [header] + data

    def save(self, records, name="records"):
        path = self.folder / name
        path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
        return path

    def test_all_models(self):
        paths = [self.save(self.records(k), k) for k in run_open.CHOICE_IDS]
        table = transfer_run.aggregate(paths[::-1])
        self.assertEqual(len(table), 4)
        for row in table:
            self.assertEqual(row["groups_must"], 16)
            self.assertEqual(row["groups_joint"], 16)
            self.assertEqual(row["right_may"], 128)
        with self.assertRaises(ValueError):
            transfer_run.aggregate(paths[:3])
        with self.assertRaises(ValueError):
            transfer_run.aggregate([paths[0]] * 4)

    def test_untrusted_or_partial(self):
        records = self.records("phi35")
        for change in (dict(yes_id=694, no_id=4874), dict(yes_logit=float("inf")),
                       dict(yes_logit=None), dict(prompt_sha256="other"), dict(error="failure")):
            with self.assertRaises(ValueError):
                transfer_run.read(self.save(records[:-1] + [dict(records[-1], **change)]))
        for rows in (records[:-1], [records[0]] + records[:0:-1]):
            with self.assertRaises(ValueError):
                transfer_run.read(self.save(rows))
        records[0]["settings"]["revision"] = "unknown"
        with self.assertRaises(ValueError):
            transfer_run.read(self.save(records))

    def test_ties_count_as_misses(self):
        rows = self.records("mistral7")
        for r in rows[1:]:
            r["yes_logit"] = 0.0
        _, answers = transfer_run.read(self.save(rows))
        counts = transfer.summary(answers)
        self.assertEqual(counts["right_must"], 0)
        self.assertEqual(counts["ties_may"], 128)
        self.assertEqual(counts["groups_joint"], 0)
