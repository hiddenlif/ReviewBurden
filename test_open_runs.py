"""Checks for optional GPU run plumbing and the released aggregate rows. No GPU needed."""
import csv
import json
import tempfile
import unittest
from pathlib import Path

import aggregate_open
import compare_open
import open_suite as suite
import run_open as runner

# Synthetic values for the settings that run_open.py records from the machine.
MACHINE = dict(python="test", packages={"torch": "test"}, gpu="test", cuda="test",
               layers_nf4=1, stops=[2], pad=2)


class Runs(unittest.TestCase):
    def test_reverse_only_sections(self):
        for uid, prompt, _ in suite.build():
            self.assertEqual(prompt, runner.stimulus(prompt, "original"))
            reversed_prompt = runner.stimulus(prompt, "reversed")
            parts = prompt.split("\n\n")
            self.assertEqual(reversed_prompt.split("\n\n"), [parts[i] for i in (0, 3, 2, 1, 4, 5)])
            self.assertNotEqual(prompt, reversed_prompt)
            self.assertNotIn(uid, reversed_prompt)

    def test_output_guard(self):
        with self.assertRaises(ValueError):
            runner.output_file(runner.ROOT / "replies")
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "records"
            self.assertEqual(runner.output_file(path), path.resolve())
            path.touch()
            with self.assertRaises(FileExistsError):
                runner.output_file(path)
            (Path(d) / ".git").mkdir()
            with self.assertRaises(ValueError):
                runner.output_file(Path(d) / "new")

    def test_provenance_checks(self):
        name, pin = runner.MODELS["qwen3"]
        info = dict(checkpoint=name, revision=pin, order="original", precision="nf4",
                    limit=runner.LIMIT, suite=suite.VERSION, **MACHINE)
        perfect = suite.reference_replies(suite.expected)
        rows = [dict(id=i, run=info, prompt_sha256=runner.digest(p), reply=perfect[i], tokens=[2])
                for i, p, _ in suite.build()]
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "records"

            def read(data):
                path.write_text("".join(json.dumps(r) + "\n" for r in data), encoding="utf-8")
                return aggregate_open.read_run(path)

            row = aggregate_open.summary(*read(rows))
            self.assertEqual(row["primary_work_quartets"], 24)
            self.assertEqual(row["full_reply"], 96)
            with self.assertRaises(ValueError):
                aggregate_open.load_grid([path])
            for bad in (rows[:-1], rows[::-1], [rows[0]] + rows[:-1],
                        [dict(rows[0], prompt_sha256="changed")] + rows[1:],
                        rows[:-1] + [dict(rows[-1], reply=None, error="RuntimeError")],
                        rows[:-1] + [dict(rows[-1], reply=None)],
                        [dict(rows[0], run=dict(info, revision="other"))] + rows[1:]):
                with self.assertRaises(ValueError):
                    read(bad)

    def test_followup_grid(self):
        self.assertEqual(aggregate_open.FOLLOWUP,
                         {(m, "nf4", o) for m in ("mistral7", "phi35")
                          for o in ("original", "reversed")})
        perfect = suite.reference_replies(suite.expected)
        with tempfile.TemporaryDirectory() as d:
            paths = []
            for alias, precision, order in sorted(aggregate_open.FOLLOWUP):
                model, revision = runner.MODELS[alias]
                info = dict(checkpoint=model, revision=revision, precision=precision,
                            order=order, limit=runner.LIMIT, suite=suite.VERSION, **MACHINE)
                path = Path(d) / (alias + order)
                paths.append(path)
                with path.open("w", encoding="utf-8") as f:
                    for i, text, _ in suite.build():
                        h = runner.digest(runner.stimulus(text, order))
                        f.write(json.dumps(dict(id=i, prompt_sha256=h, run=info, reply=perfect[i], tokens=[2])) + "\n")
            runs = aggregate_open.load_grid(paths[::-1])
            self.assertEqual([r[:3] for r in runs], sorted(aggregate_open.FOLLOWUP))
            self.assertEqual([r["yes_to_yes"] for r in compare_open.paired_rows(runs)], [24, 24])
            for bad in (paths[:-1], paths + paths, paths[:3] + paths[:1]):
                with self.assertRaises(ValueError):
                    aggregate_open.load_grid(bad)

    def test_compare(self):
        perfect = suite.reference_replies(suite.expected)
        always_no = suite.reference_replies(suite.with_work(lambda _: "no"))
        result = compare_open.compare(perfect, always_no)
        self.assertEqual(result["yes_to_no"], 24)
        self.assertEqual(result["no_to_no"], 72)
        self.assertEqual(sum(result.values()), 96)
        self.assertEqual(compare_open.compare({}, perfect)["unusable"], 96)
        one = ("qwen3", "nf4", "original", perfect)
        with self.assertRaises(ValueError):
            list(compare_open.paired_rows([one]))
        with self.assertRaises(ValueError):
            list(compare_open.paired_rows([one, one]))


class SavedCounts(unittest.TestCase):
    prefix = "open"
    conditions = aggregate_open.PLANNED

    def table(self, name):
        name = self.prefix + "_" + name
        with (runner.ROOT / "data" / name).open(encoding="utf-8") as stream:
            return list(csv.DictReader(stream))

    def test_format_check_retains_primary_scores(self):
        def key(row):
            return (row["model"], row["precision"], row["order"])

        original = {key(r): r for r in self.table("scores.csv")}
        for r in self.table("format.csv"):
            source = original.pop(key(r))
            recovered = int(r["bare_recovered"])
            self.assertEqual(recovered + int(r["still_unusable"]), 96 - int(source["usable"]))
            for field, old, maximum in (("quartets", "primary_work_quartets", 24),
                                        ("work", "work_all", 96), ("full_reply", "full_reply", 96)):
                self.assertEqual(r["strict_" + field], source[old])
                strict = int(source[old])
                self.assertTrue(strict <= int(r["relaxed_" + field]) <= min(maximum, strict + recovered))
        self.assertFalse(original)

    def test_totals(self):
        rows = self.table("scores.csv")
        conditions = {}
        for r in rows:
            key = (r["model"], r["precision"], r["order"])
            self.assertNotIn(key, conditions)
            n = {k: int(v) for k, v in r.items() if k not in {"model", "precision", "order"}}
            self.assertTrue(all(0 <= v <= 96 for v in n.values()))
            self.assertEqual(n["usable"] + n["malformed"] + n["missing"], 96)
            for field, levels in (("finding", suite.FINDINGS), ("force", suite.FORCES)):
                split = [n[field + "_when_" + value] for value in levels]
                self.assertEqual(sum(split), n[field + "_all"])
                self.assertTrue(all(v <= 48 for v in split))
            cells = [p + "_" + s for p in suite.POLICIES for s in suite.STATUSES]
            self.assertEqual(sum(n[c + "_right"] for c in cells), n["work_all"])
            self.assertEqual(sum(n[c + "_invalid"] for c in cells), 96 - n["usable"])
            q = n["primary_work_quartets"]
            for c in cells:
                self.assertLessEqual(q, n[c + "_right"])
                self.assertLessEqual(n[c + "_right"] + n[c + "_invalid"], 24)
            self.assertLessEqual(q + n["affected_quartets"], 24)
            domains = [n[d.name + "_quartets"] for d in suite.DOMAINS]
            self.assertTrue(all(v <= 4 for v in domains))
            self.assertEqual(sum(domains), q)
            for category in ("work_all", "force_all", "finding_all"):
                self.assertLessEqual(n["full_reply"], n[category])
                self.assertLessEqual(n[category], n["usable"])
            conditions[key] = n
        self.assertEqual(set(conditions), {(runner.MODELS[m][0], p, o)
                                           for m, p, o in self.conditions})
        pairs = self.table("order.csv")
        self.assertGreater(len(pairs), 0)
        for r in pairs:
            a, b = (conditions.pop((r["model"], r["precision"], order))
                    for order in ("original", "reversed"))
            self.assertEqual(sum(int(v) for k, v in r.items() if k not in {"model", "precision"}), 96)
            self.assertTrue(96 - min(a["usable"], b["usable"]) <= int(r["unusable"])
                            <= 192 - a["usable"] - b["usable"])
        self.assertFalse(conditions)


class FollowupCounts(SavedCounts):
    prefix = "family"
    conditions = aggregate_open.FOLLOWUP

    def test_work_choices(self):
        conditions = {(runner.MODELS[m][0], p, o) for m, p, o in self.conditions}
        with (runner.ROOT / "data" / "work_choice.csv").open(encoding="utf-8") as records:
            for row in csv.DictReader(records):
                conditions.remove((row["model"], row["precision"], row["order"]))
                cells = [int(row[p + "_" + s + "_right"])
                         for p in suite.POLICIES for s in suite.STATUSES]
                self.assertEqual(sum(cells), int(row["work_all"]))
                groups = int(row["primary_work_quartets"])
                self.assertTrue(0 <= groups <= min(cells) <= max(cells) <= 24)
                self.assertGreaterEqual(groups, sum(cells) - 72)
                self.assertTrue(0 <= int(row["ties"]) <= 96 - sum(cells))
                self.assertTrue(int(row["strict_missing_right"]) <= int(row["said_yes"])
                                <= 96 - int(row["ties"]))
                names = ["narrow_missing", "narrow_supplied", "strict_supplied"]
                ties = sum(int(row[k + "_ties"]) for k in names)
                self.assertEqual(ties + int(row["strict_missing_ties"]), int(row["ties"]))
                false_yes = 72 - sum(int(row[k + "_right"]) for k in names) - ties
                self.assertEqual(false_yes + int(row["strict_missing_right"]), int(row["said_yes"]))
        self.assertFalse(conditions)

    def test_comma_counts(self):
        def key(r):
            return (r["model"], r["precision"], r["order"])

        sources = {}
        for prefix in ("open", "family"):
            with (runner.ROOT / "data" / (prefix + "_format.csv")).open(encoding="utf-8") as f:
                sources.update({key(r): r for r in csv.DictReader(f)})
        with (runner.ROOT / "data" / "comma_check.csv").open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                source = sources.pop(key(r))
                more = int(r["comma_recovered"])
                self.assertEqual(more + int(r["still_unusable"]), int(source["still_unusable"]))
                for field in ("work", "full_reply", "quartets"):
                    delta = int(r["comma_" + field]) - int(source["relaxed_" + field])
                    self.assertTrue(0 <= delta <= more)
                self.assertLessEqual(int(r["comma_quartets"]) + int(r["affected_quartets"]), 24)
        self.assertFalse(sources)
