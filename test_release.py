"""Release documentation and provenance checks. No network, GPU or Git required."""
import csv
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def rows(table):
    with (ROOT / "data" / (table + ".csv")).open(encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def tables(file):
    text = (ROOT / file).read_text(encoding="utf-8")
    for part in text.split("\n\n"):
        if part.startswith("|"):
            yield [tuple(c.strip() for c in line.strip("|").split("|"))
                   for line in part.splitlines()[2:]]


def fields(record, names):
    return tuple(record[name] for name in names.split())


WORK = "narrow_missing_right narrow_supplied_right strict_missing_right strict_supplied_right"
TOTALS = "primary_work_quartets work_all finding_all force_all full_reply"


def label(row):
    return "Mistral 7B" if row["model"].startswith("mistralai/") else "Phi-3.5 Mini"


class TableChecks(unittest.TestCase):
    def test_open_report(self):
        main, cells, format_rows = tables("OPEN_RESULTS.md")
        totals, counts = [], []
        for r in rows("open_scores"):
            model = r["model"].split("-")[1]
            precision, order = r["precision"].upper(), r["order"].title()
            totals.append((model, precision, order, *fields(r, TOTALS + " malformed")))
            counts.append((model + " " + precision, order, *fields(r, WORK)))
            self.assertEqual(r["capped"], "0")
        self.assertCountEqual(main, totals)
        self.assertCountEqual(cells, counts)
        self.assertCountEqual(format_rows, [
            (r["order"].title(), *fields(r, "bare_recovered relaxed_work relaxed_full_reply relaxed_quartets"))
            for r in rows("open_format") if "-7B-" in r["model"]])

    def test_followup_report(self):
        main, cells, posthoc, choice = tables("FAMILY_RESULTS.md")
        totals, counts = [], []
        for r in rows("family_scores"):
            order = r["order"].title()
            totals.append((label(r), order, *fields(r, "usable " + TOTALS)))
            if label(r) == "Mistral 7B":
                counts.append((order, *(n + " / 24" for n in fields(r, WORK))))
                self.assertEqual(r["capped"], "0")
            else:
                self.assertEqual(r["capped"], "25" if order == "Original" else "18")
        self.assertCountEqual(main, totals)
        self.assertCountEqual(cells, counts)
        self.assertCountEqual(posthoc, [
            (r["order"].title(), *fields(r, "comma_recovered still_unusable comma_work "
                                        "comma_full_reply comma_quartets"))
            for r in rows("comma_check") if r["model"].startswith("microsoft/")])
        self.assertCountEqual(choice, [
            (label(r), r["order"].title(), *fields(r, "primary_work_quartets work_all " + WORK + " ties"))
            for r in rows("work_choice")])

    def test_transfer_results(self):
        import run_open
        import transfer

        labels = {run_open.MODELS[key][0]: name for key, name in [
            ("qwen3", "Qwen 3B"), ("qwen7", "Qwen 7B"),
            ("phi35", "Phi Mini"), ("mistral7", "Mistral 7B")]}
        records = rows("transfer")
        self.assertCountEqual([r["model"] for r in records], labels.keys())
        for row in records:
            self.assertEqual(set(row), {"model", *transfer.SIZES})
            n = {k: int(row[k]) for k in transfer.SIZES}
            for k, limit in transfer.SIZES.items():
                self.assertTrue(0 <= n[k] <= limit, k)
            for q in ("must", "may"):
                self.assertEqual(16, sum(n["pivotal_" + q + suffix] for suffix in
                                         ("", "_tied", "_reversed", "_unchanged")))
                self.assertLessEqual(n["right_" + q] + n["ties_" + q], 128)
            self.assertLessEqual(n["same_answer_to_both"] + n["right_joint"], 128)
            for measure, limit in [("groups", 16), ("pivotal", 16), ("required_control", 16),
                                   ("completed_control", 16), ("right", 128)]:
                a, b, both = [n[measure + "_" + v] for v in transfer.VIEWS]
                self.assertTrue(a + b - limit <= both <= min(a, b))
            for view in transfer.VIEWS:
                group = "groups_" + view
                self.assertEqual(n[group], n[group + "_demand"] + n[group + "_suggestion"])
                self.assertEqual(n["right_" + view],
                                 sum(v for key, v in n.items() if key.startswith("right_" + view + "_")))
                self.assertLessEqual(8 * n[group], n["right_" + view])
                self.assertGreaterEqual(n[group], n["right_" + view] - 112)
                for control in ("pivotal_", "required_control_", "completed_control_"):
                    self.assertLessEqual(n[group], n[control + view])
            self.assertEqual(n["groups_must"], sum(n["groups_must_" + t.name] for t in transfer.TOPICS))
        columns = (
            "groups_must groups_may groups_joint right_must right_may right_joint",
            "pivotal_must pivotal_must_unchanged pivotal_must_reversed pivotal_must_tied required_control_must completed_control_must",
            "pivotal_joint required_control_joint completed_control_joint same_answer_to_both",
            "force_changed_must force_changed_may ties_must ties_may",
        )
        displayed = list(tables("TRANSFER_RESULTS.md"))
        self.assertEqual(len(columns), len(displayed))
        for table, keys in zip(displayed, columns):
            self.assertCountEqual(table, [(labels[r["model"]], *fields(r, keys)) for r in records])

    def test_walkthrough_pairs(self):
        text = (ROOT / "explore.html").read_text(encoding="utf-8")
        pairs, = [r for r in rows("family_order") if r["model"].startswith("mistralai/")]
        for key, kind in zip(("no_to_no", "yes_to_yes", "no_to_yes", "yes_to_no"),
                             ("no", "yes", "up", "down")):
            self.assertIn(f"['{kind}',{pairs[key]}]", text)
        self.assertEqual(int(pairs["yes_to_no"]) + int(pairs["no_to_yes"]), 22)
        self.assertEqual(pairs["unusable"], "0")
        self.assertEqual([r["work_all"] for r in rows("family_scores")
                          if r["model"].startswith("mistralai/")], ["68", "68"])


class Documents(unittest.TestCase):
    def test_heldout_decisions(self):
        with (ROOT / "data" / "publication.csv").open(encoding="ascii") as f:
            rows = {row["model"]: row for row in csv.DictReader(f)}
        self.assertEqual(set(rows), {"3B", "7B"})
        for model, matches in (("3B", 16), ("7B", 8)):
            r = rows[model]
            self.assertEqual(int(r["required_yes"]) + int(r["optional_no"]), matches)
        self.assertEqual(int(rows["3B"]["required_yes"]) + int(rows["3B"]["optional_yes"]), 0)

    def test_table_widths(self):
        for p in ROOT.glob("*.md"):
            width = None
            for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
                if not line.startswith("|"):
                    width = None
                    continue
                cols = len(re.split(r"(?<!\\)\|", line))
                if width is not None:
                    self.assertEqual(cols, width, f"{p.name} line {n}")
                width = cols

    def test_internal_links(self):
        for doc in ROOT.glob("*.md"):
            for url in re.findall(r"\]\(([^)\n]+)\)", doc.read_text(encoding="utf-8")):
                if url.startswith("https://"):
                    continue
                name, _, anchor = url.partition("#")
                path = (ROOT / name).resolve() if name else doc
                self.assertTrue(path.is_relative_to(ROOT) and path.exists(), f"{doc.name} {url}")
                if anchor:
                    headings = re.findall(r"^#+ (.+)$", path.read_text(encoding="utf-8"), re.M)
                    self.assertIn(anchor, [re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-")
                                           for h in headings], f"{doc.name} {url}")

    def test_credit_and_terms(self):
        def read(name):
            return (ROOT / name).read_text(encoding="utf-8")

        self.assertIn("ReviewBurden contributors", read("LICENSE"))
        self.assertIn("Permission is hereby granted", read("LICENSE"))
        self.assertIn("Creative Commons Attribution 4.0 International", read("LICENSE-CC-BY-4.0"))
        self.assertIn("ReviewBurden contributors", read("CITATION.cff"))
        self.assertIn("CC BY 4.0", read("PROVENANCE.md"))
