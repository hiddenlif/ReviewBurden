"""Release documentation and provenance checks. No network, GPU or Git required."""
import csv
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent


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
